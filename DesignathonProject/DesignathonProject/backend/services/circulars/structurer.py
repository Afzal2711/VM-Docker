"""Turns document layout into metadata and a section tree using one structured LLM call.

The LLM only returns line ranges; section text is rebuilt from the original lines so citations
stay verbatim. The ranges are validated in Python; on failure the LLM gets one retry with the
errors, and any remaining problems are repaired deterministically.
"""

import logging
from dataclasses import dataclass, field

from prompts.circular_structure import SYSTEM_INSTRUCTION, build_structure_prompt
from schemas.circular_extraction import CircularMetadata, DocumentStructure, SectionSpan
from services.circulars.layout import DocumentLayout, LayoutLine
from utils.llm import GeminiLLM

logger = logging.getLogger(__name__)

MAX_REPORTED_ERRORS = 15


@dataclass
class Section:
    ref: str
    parent_ref: str | None
    title: str | None
    kind: str
    depth: int
    position: int
    text: str
    page_start: int
    page_end: int
    footnotes: list[str] = field(default_factory=list)


@dataclass
class StructuredDocument:
    metadata: CircularMetadata
    sections: list[Section]
    repairs: list[str] = field(default_factory=list)

    def by_ref(self) -> dict[str, Section]:
        return {section.ref: section for section in self.sections}


def _render_lines(layout: DocumentLayout) -> str:
    rendered = []
    for line in layout.content_lines:
        hints = (" [footnote]" if line.role == "footnote" else "") + (" [bold]" if line.bold else "")
        rendered.append(f"L{line.id:04d}{hints}| {line.text}")
    return "\n".join(rendered)


def join_lines(lines: list[LayoutLine]) -> str:
    text = ""
    for line in lines:
        if not text:
            text = line.text
        elif text.endswith("-") and line.text[:1].islower():
            text += line.text
        else:
            text += " " + line.text
    return text


def _compress(ids: list[int]) -> str:
    ranges: list[str] = []
    start = previous = ids[0]
    for value in ids[1:] + [None]:
        if value is not None and value == previous + 1:
            previous = value
            continue
        ranges.append(f"L{start:04d}" if start == previous else f"L{start:04d}-L{previous:04d}")
        if value is not None:
            start = previous = value
    return ", ".join(ranges)


def _validate(spans: list[SectionSpan], layout: DocumentLayout) -> list[str]:
    errors: list[str] = []
    refs = [span.ref for span in spans]
    duplicates = sorted({ref for ref in refs if refs.count(ref) > 1})
    if duplicates:
        errors.append(f"Duplicate refs: {', '.join(duplicates)}")

    known = set(refs)
    for span in spans:
        if span.parent_ref is not None and (span.parent_ref not in known or span.parent_ref == span.ref):
            errors.append(f"Section {span.ref} has unknown parent_ref {span.parent_ref}")
        if span.start_line > span.end_line:
            errors.append(f"Section {span.ref} has start_line after end_line")

    owner: dict[int, str] = {}
    for span in spans:
        for line in layout.body_lines:
            if span.start_line <= line.id <= span.end_line:
                if line.id in owner:
                    errors.append(f"Line L{line.id:04d} is in both {owner[line.id]} and {span.ref}")
                else:
                    owner[line.id] = span.ref

    missing = [line.id for line in layout.body_lines if line.id not in owner]
    if missing:
        errors.append(f"Lines not assigned to any section: {_compress(missing)}")
    return errors[:MAX_REPORTED_ERRORS]


def _repair(spans: list[SectionSpan], layout: DocumentLayout) -> tuple[list[SectionSpan], list[str]]:
    repairs: list[str] = []
    seen: dict[str, int] = {}
    for span in spans:
        if span.ref in seen:
            seen[span.ref] += 1
            new_ref = f"{span.ref}#{seen[span.ref]}"
            repairs.append(f"Renamed duplicate ref {span.ref} to {new_ref}")
            span.ref = new_ref
        else:
            seen[span.ref] = 1
        if span.start_line > span.end_line:
            span.start_line, span.end_line = span.end_line, span.start_line

    known = {span.ref for span in spans}
    for span in spans:
        if span.parent_ref is not None and (span.parent_ref not in known or span.parent_ref == span.ref):
            repairs.append(f"Cleared unknown parent_ref {span.parent_ref} of {span.ref}")
            span.parent_ref = None

    ordered = sorted(spans, key=lambda span: span.start_line)
    for previous, current in zip(ordered, ordered[1:]):
        if current.start_line <= previous.end_line:
            repairs.append(f"Trimmed overlap between {previous.ref} and {current.ref}")
            previous.end_line = current.start_line - 1
    if ordered:
        first_body = layout.body_lines[0].id
        if ordered[0].start_line > first_body:
            repairs.append(f"Extended {ordered[0].ref} to the first line")
            ordered[0].start_line = first_body
        for current, following in zip(ordered, ordered[1:]):
            if following.start_line > current.end_line + 1:
                current.end_line = following.start_line - 1
        ordered[-1].end_line = max(ordered[-1].end_line, layout.body_lines[-1].id)
    return ordered, repairs


def _depth(ref: str, parents: dict[str, str | None]) -> int:
    depth, current, visited = 1, parents.get(ref), {ref}
    while current is not None and current not in visited:
        visited.add(current)
        depth += 1
        current = parents.get(current)
    return depth


def _build_sections(spans: list[SectionSpan], layout: DocumentLayout) -> list[Section]:
    lines_by_id = {line.id: line for line in layout.lines}
    footnote_ids = {line.id for line in layout.lines if line.role == "footnote"}
    parents = {span.ref: span.parent_ref for span in spans}

    sections: list[Section] = []
    for position, span in enumerate(sorted(spans, key=lambda span: span.start_line)):
        own = [line for line in layout.body_lines if span.start_line <= line.id <= span.end_line]
        pages = [line.page for line in own] or [1]

        footnotes: list[str] = []
        block: list[LayoutLine] = []
        for line_id in sorted(set(span.footnote_lines) & footnote_ids):
            line = lines_by_id[line_id]
            if block and line_id != block[-1].id + 1:
                footnotes.append(join_lines(block))
                block = []
            block.append(line)
        if block:
            footnotes.append(join_lines(block))

        sections.append(Section(
            ref=span.ref,
            parent_ref=span.parent_ref,
            title=span.title,
            kind=span.kind,
            depth=_depth(span.ref, parents),
            position=position,
            text=join_lines(own),
            page_start=min(pages),
            page_end=max(pages),
            footnotes=footnotes,
        ))
    return sections


class DocumentStructurer:
    def __init__(self, llm: GeminiLLM):
        self.llm = llm

    async def _ask(self, numbered_lines: str, errors: list[str] | None = None) -> DocumentStructure:
        return await self.llm.generate_json(build_structure_prompt(numbered_lines, errors), DocumentStructure, SYSTEM_INSTRUCTION)

    async def structure(self, layout: DocumentLayout) -> StructuredDocument:
        numbered_lines = _render_lines(layout)
        result = await self._ask(numbered_lines)
        errors = _validate(result.sections, layout)
        if errors:
            logger.info("Structure had %s problem(s); retrying once", len(errors))
            result = await self._ask(numbered_lines, errors)

        repairs: list[str] = []
        spans = result.sections
        if _validate(spans, layout):
            spans, repairs = _repair(spans, layout)
        if not spans:
            raise ValueError("The LLM returned no sections for this document")

        return StructuredDocument(metadata=result.metadata, sections=_build_sections(spans, layout), repairs=repairs)
