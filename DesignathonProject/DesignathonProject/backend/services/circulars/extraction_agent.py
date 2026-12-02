"""Obligation extraction from a circular PDF as a LangGraph agent.

    read_layout ─► structure ─► extract ─► review ─┬─► consolidate ─► assess ─► save
                                   ▲               │
                                   └───────────────┘  re-extract when the review finds a problem

- extract: one LLM call per batch of section chunks, in parallel (services/circulars/extractor.py).
- review: the agent checks its own work before anything is saved. Batches that failed are retried once, one
  chunk at a time, because a large batch can fail where its parts succeed. Then sections that state a mandatory
  requirement ("shall", "must", ...) but produced no obligation are read again, once, as focused calls.
  Citations are still verified against the source text by the consolidator, so the extra pass cannot add an
  obligation the document does not contain.
- consolidate / assess / save: de-duplicate and verify, decide applicability to the organisation, persist.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from config import settings
from database.models import Circular, CircularStatus
from repositories import circular_repository, obligation_repository
from services.circulars.applicability import ApplicabilityMatcher
from services.circulars.chunker import Batch, Chunk, build_batches, build_chunks, chunk_index_by_ref
from services.circulars.citation import locate_citation_pages
from services.circulars.consolidator import ConsolidatedObligation, ObligationConsolidator
from services.circulars.extractor import ExtractedItem, ObligationExtractor
from services.circulars.layout import DocumentLayout, read_layout
from services.circulars.ocr import TesseractOcr, UnavailableOcr, build_ocr
from services.circulars.structurer import DocumentStructurer, StructuredDocument
from services.text_match import quote_in

logger = logging.getLogger(__name__)

EXTRACTION_PROGRESS_START = 0.22
EXTRACTION_PROGRESS_END = 0.5

# Sections of these kinds can carry duties; recitals, definitions and the preamble do not.
OBLIGATION_KINDS = {"clause", "annexure"}
MANDATORY_TERMS = (
    "shall", "must", "required to", "are required", "is required", "mandatory", "obliged to", "prohibited",
    "not permitted", "may not",
)
MIN_SECTION_CHARS = 40
MAX_RECHECK_SECTIONS = 20
OCR_PROGRESS_EVERY_PAGES = 5

Hook = Callable[..., Awaitable[None]]


@dataclass
class ExtractionHooks:
    """How the agent reports to the pipeline: stage changes, progress events, audit entries and the JSON export."""

    enter: Hook   # (circular, stage, message, progress)
    emit: Hook    # (circular, stage, message, progress)
    audit: Hook   # (circular, action, detail)
    export: Hook  # (circular)


class ExtractionState(TypedDict, total=False):
    circular: Circular
    layout: DocumentLayout
    document: StructuredDocument
    batches: list[Batch]
    clauses_by_ref: dict
    pending: list[Batch]
    items: list[ExtractedItem]
    failed: list[tuple[int, str]]
    lost_refs: list[str]
    ok_calls: int
    next_batch_index: int
    retried: bool
    rechecked: bool
    round: int
    next: str
    obligations: list[ConsolidatedObligation]


def _clean_ref(ref: str) -> str:
    return ref.strip().strip("[]").strip()


def states_requirement(text: str) -> bool:
    """True when the text uses mandatory wording, matched as whole words or phrases."""
    words = " ".join("".join(char if char.isalnum() else " " for char in text.lower()).split())
    return any(f" {term} " in f" {words} " for term in MANDATORY_TERMS)


def uncovered_sections(document: StructuredDocument, items: list[ExtractedItem], skip: set[str]) -> list[str]:
    """Refs of sections that use mandatory language but have no obligation extracted from them."""
    covered = {_clean_ref(item.obligation.clause_ref) for item in items}
    found = []
    for section in document.sections:
        if (
            section.kind not in OBLIGATION_KINDS
            or section.ref in covered
            or section.ref in skip
            or len(section.text) < MIN_SECTION_CHARS
            or not states_requirement(section.text)
        ):
            continue
        if any(quote_in(item.obligation.citation, section.text) for item in items):
            continue
        found.append(section.ref)
    return found


class ExtractionAgent:
    def __init__(
        self,
        structurer: DocumentStructurer,
        extractor: ObligationExtractor,
        consolidator: ObligationConsolidator,
        applicability: ApplicabilityMatcher,
        hooks: ExtractionHooks,
        ocr: TesseractOcr | UnavailableOcr | None = None,
    ):
        self.ocr = ocr or build_ocr(
            settings.ocr_enabled, settings.ocr_language, settings.ocr_dpi, settings.ocr_min_page_chars,
            settings.ocr_tessdata_dir, settings.ocr_tesseract_path,
        )
        self.structurer = structurer
        self.extractor = extractor
        self.consolidator = consolidator
        self.applicability = applicability
        self.hooks = hooks
        self.graph = self._build()

    def _build(self):
        graph = StateGraph(ExtractionState)
        graph.add_node("read_layout", self._read_layout)
        graph.add_node("structure", self._structure)
        graph.add_node("extract", self._extract)
        graph.add_node("review", self._review)
        graph.add_node("consolidate", self._consolidate)
        graph.add_node("assess", self._assess)
        graph.add_node("save", self._save)

        graph.add_edge(START, "read_layout")
        graph.add_edge("read_layout", "structure")
        graph.add_edge("structure", "extract")
        graph.add_edge("extract", "review")
        graph.add_conditional_edges("review", lambda state: state["next"], ["extract", "consolidate"])
        graph.add_edge("consolidate", "assess")
        graph.add_edge("assess", "save")
        graph.add_edge("save", END)
        return graph.compile()

    def mermaid(self) -> str:
        return self.graph.get_graph().draw_mermaid()

    async def run(self, circular: Circular) -> ExtractionState:
        return await self.graph.ainvoke({"circular": circular}, {"recursion_limit": 40})

    # --- nodes ---

    async def _read_layout(self, state: ExtractionState) -> dict:
        circular, hooks = state["circular"], self.hooks
        await hooks.enter(circular, CircularStatus.PARSING, "Reading the PDF layout", 0.05)
        loop = asyncio.get_running_loop()

        def report_ocr(done: int, total: int) -> None:
            """Called from the reading thread; reports the first page, every few pages and the last."""
            if done == 0:
                message = f"Scanned PDF: reading {total} page(s) with OCR, this takes a few seconds per page"
            elif done == total or done % OCR_PROGRESS_EVERY_PAGES == 0:
                message = f"OCR read {done}/{total} scanned pages"
            else:
                return
            progress = 0.05 + 0.05 * done / total
            asyncio.run_coroutine_threadsafe(hooks.emit(circular, CircularStatus.PARSING, message, round(progress, 3)), loop)

        layout = await asyncio.to_thread(read_layout, Path(circular.file_path), self.ocr, report_ocr)
        footnotes = sum(1 for line in layout.lines if line.role == "footnote")
        message = f"Read {len(layout.body_lines)} body lines and {footnotes} footnote lines from {layout.page_count} pages"
        if layout.ocr_pages:
            message += f" ({len(layout.ocr_pages)} read with OCR)"
        await hooks.emit(circular, CircularStatus.PARSING, message, 0.1)
        return {"layout": layout}

    async def _structure(self, state: ExtractionState) -> dict:
        circular, hooks, layout = state["circular"], self.hooks, state["layout"]
        await hooks.enter(circular, CircularStatus.STRUCTURING, "Identifying metadata and sections", 0.12)
        document = await self.structurer.structure(layout)
        await circular_repository.save_metadata(circular, document.metadata, layout.page_count)
        chunks = build_chunks(document.sections)
        batches = build_batches(chunks, settings.chunks_per_batch)
        clauses_by_ref = await circular_repository.replace_clauses(circular, document.sections, chunk_index_by_ref(chunks))
        message = f"Found {len(document.sections)} sections, grouped into {len(chunks)} chunks and {len(batches)} batches"
        if document.repairs:
            message += f" ({len(document.repairs)} structure repairs applied)"
        await hooks.emit(circular, CircularStatus.STRUCTURING, message, 0.2)
        return {
            "document": document, "batches": batches, "clauses_by_ref": clauses_by_ref, "pending": batches,
            "items": [], "failed": [], "lost_refs": [], "ok_calls": 0, "next_batch_index": len(batches),
            "retried": False, "rechecked": False, "round": 0,
        }

    async def _extract(self, state: ExtractionState) -> dict:
        circular, hooks, pending, round_ = state["circular"], self.hooks, state["pending"], state["round"]
        if round_ == 0:
            await hooks.enter(
                circular, CircularStatus.EXTRACTING, f"Extracting obligations from {len(pending)} batches", EXTRACTION_PROGRESS_START
            )

        async def on_batch_done(batch: Batch, done: int, found: int) -> None:
            if round_ == 0:
                progress = EXTRACTION_PROGRESS_START + (EXTRACTION_PROGRESS_END - EXTRACTION_PROGRESS_START) * done / len(pending)
                message = (
                    f"Batch {batch.index + 1} (sections {', '.join(chunk.refs[0] for chunk in batch.chunks)}) found {found} "
                    f"obligations; {done}/{len(pending)} batches done"
                )
            else:
                progress = EXTRACTION_PROGRESS_END
                message = f"Re-read sections {', '.join(batch.refs[:4])}{'…' if len(batch.refs) > 4 else ''}: found {found} obligations"
            await hooks.emit(circular, CircularStatus.EXTRACTING, message, round(progress, 3))

        result = await self.extractor.extract(state["document"], pending, on_batch_done)
        failed_indexes = {index for index, _ in result.failed_batches}
        lost = [ref for batch in pending if batch.index in failed_indexes for ref in batch.refs]
        return {
            "items": [*state["items"], *result.items],
            "failed": result.failed_batches,
            "lost_refs": [*state["lost_refs"], *lost],
            "ok_calls": state["ok_calls"] + len(pending) - len(result.failed_batches),
            "pending": [],
            "round": round_ + 1,
        }

    async def _review(self, state: ExtractionState) -> dict:
        circular, hooks, document = state["circular"], self.hooks, state["document"]
        failed = state["failed"]

        # 1. Retry failed batches once, split into single chunks.
        if failed and not state["retried"] and not state["rechecked"]:
            failed_indexes = {index for index, _ in failed}
            retry, next_index = [], state["next_batch_index"]
            for batch in state["batches"]:
                if batch.index in failed_indexes:
                    for chunk in batch.chunks:
                        retry.append(Batch(index=next_index, chunks=[chunk]))
                        next_index += 1
            await hooks.emit(
                circular, CircularStatus.EXTRACTING,
                f"Review: {len(failed)} batch(es) failed ({', '.join(str(index + 1) for index in sorted(failed_indexes))}); "
                f"retrying their sections one chunk at a time",
                EXTRACTION_PROGRESS_END,
            )
            return {"pending": retry, "next_batch_index": next_index, "retried": True, "lost_refs": [], "next": "extract"}

        # Nothing usable came back at all: fail the circular rather than saving an empty result.
        if failed and state["ok_calls"] == 0:
            raise RuntimeError(f"All extraction batches failed after a retry: {failed[0][1]}")
        if failed:
            await hooks.emit(
                circular, CircularStatus.EXTRACTING,
                f"{len(failed)} chunk(s) could not be extracted: {', '.join(state['lost_refs'][:6])}", EXTRACTION_PROGRESS_END,
            )

        # 2. Re-read sections with mandatory language but no obligation, once.
        if not state["rechecked"] and state["ok_calls"] > 0:
            missing = uncovered_sections(document, state["items"], set(state["lost_refs"]))[:MAX_RECHECK_SECTIONS]
            if missing:
                chunk_of = chunk_index_by_ref(build_chunks(document.sections))
                grouped: dict[int, list[str]] = {}
                for ref in missing:
                    grouped.setdefault(chunk_of.get(ref, -1), []).append(ref)
                chunks = [Chunk(index=index, refs=refs) for index, refs in grouped.items()]
                next_index = state["next_batch_index"]
                recheck = []
                for chunk in chunks:
                    recheck.append(Batch(index=next_index, chunks=[chunk]))
                    next_index += 1
                await hooks.emit(
                    circular, CircularStatus.EXTRACTING,
                    f"Review: {len(missing)} section(s) state mandatory requirements but yielded no obligation "
                    f"({', '.join(missing[:6])}{'…' if len(missing) > 6 else ''}); reading them again",
                    EXTRACTION_PROGRESS_END,
                )
                return {"pending": recheck, "next_batch_index": next_index, "rechecked": True, "failed": [], "next": "extract"}

        return {"next": "consolidate"}

    async def _consolidate(self, state: ExtractionState) -> dict:
        circular, items = state["circular"], state["items"]
        await self.hooks.enter(
            circular, CircularStatus.CONSOLIDATING, f"Consolidating {len(items)} extracted obligations", 0.52
        )
        obligations = await self.consolidator.consolidate(circular.id, state["document"], items)
        locate_citation_pages(obligations, state["document"], state["layout"])
        return {"obligations": obligations}

    async def _assess(self, state: ExtractionState) -> dict:
        await self.applicability.assess(state["obligations"])
        return {}

    async def _save(self, state: ExtractionState) -> dict:
        circular, hooks, obligations = state["circular"], self.hooks, state["obligations"]
        await obligation_repository.replace_for_circular(circular, obligations, state["clauses_by_ref"])
        verified = sum(1 for item in obligations if item.quote_verified)
        applicable = sum(1 for item in obligations if item.applicable)
        await circular_repository.set_status(circular, CircularStatus.EXTRACTED)
        await hooks.export(circular)
        message = f"{len(obligations)} obligations saved ({verified} citations verified, {applicable} applicable to the organisation)"
        await hooks.audit(circular, "Extracted obligations", message)
        await hooks.emit(circular, CircularStatus.EXTRACTED, message, 0.6)
        return {}
