"""Section-based chunking, batching, and the text renderings used in extraction prompts.

A chunk is a top-level section together with all of its descendants, in document order.
A batch is a fixed number of consecutive chunks; each batch is one extraction call.
"""

from collections import defaultdict
from dataclasses import dataclass

from services.circulars.structurer import Section

NON_EXTRACTABLE_KINDS = {"signature"}


@dataclass
class Chunk:
    index: int
    refs: list[str]


@dataclass
class Batch:
    index: int
    chunks: list[Chunk]

    @property
    def refs(self) -> list[str]:
        return [ref for chunk in self.chunks for ref in chunk.refs]


def render_section(section: Section) -> str:
    heading = f"[[{section.ref}]]" + (f" {section.title}" if section.title else "")
    parts = [heading, section.text]
    if section.footnotes:
        parts.append("Footnotes: " + " | ".join(section.footnotes))
    return "\n".join(parts)


def render_document(sections: list[Section]) -> str:
    return "\n\n".join(render_section(section) for section in sections)


def render_outline(sections: list[Section]) -> str:
    return "\n".join(
        f"{'  ' * (section.depth - 1)}{section.ref}" + (f" - {section.title}" if section.title else "")
        for section in sections
    )


def build_chunks(sections: list[Section]) -> list[Chunk]:
    by_ref = {section.ref: section for section in sections}
    children: dict[str | None, list[str]] = defaultdict(list)
    for section in sections:
        parent = section.parent_ref if section.parent_ref in by_ref else None
        children[parent].append(section.ref)

    def subtree(ref: str) -> list[str]:
        refs = [ref]
        for child in children[ref]:
            refs += subtree(child)
        return refs

    chunks: list[Chunk] = []
    for root in children[None]:
        refs = [ref for ref in subtree(root) if by_ref[ref].kind not in NON_EXTRACTABLE_KINDS]
        if refs:
            chunks.append(Chunk(index=len(chunks), refs=refs))
    return chunks


def build_batches(chunks: list[Chunk], chunks_per_batch: int) -> list[Batch]:
    return [
        Batch(index=index, chunks=chunks[start:start + chunks_per_batch])
        for index, start in enumerate(range(0, len(chunks), chunks_per_batch))
    ]


def chunk_index_by_ref(chunks: list[Chunk]) -> dict[str, int]:
    return {ref: chunk.index for chunk in chunks for ref in chunk.refs}
