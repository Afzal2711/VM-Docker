"""Parallel obligation extraction, one LLM call per batch of section chunks.

Every call carries the full document as read-only context plus the outline, so obligations stay
coherent across batches: a target section may reference a clause that lives in any other batch.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from prompts.obligation_extraction import SYSTEM_INSTRUCTION, build_extraction_prompt
from schemas.circular_extraction import ExtractedObligation, ObligationList
from services.circulars.chunker import Batch, render_document, render_outline, render_section
from services.circulars.structurer import StructuredDocument
from utils.llm import GeminiLLM

logger = logging.getLogger(__name__)

BatchCallback = Callable[[Batch, int, int], Awaitable[None]]


@dataclass
class ExtractedItem:
    batch_index: int
    order: int
    obligation: ExtractedObligation


@dataclass
class ExtractionResult:
    items: list[ExtractedItem]
    failed_batches: list[tuple[int, str]]


class ObligationExtractor:
    def __init__(self, llm: GeminiLLM, concurrency: int):
        self.llm = llm
        self.concurrency = concurrency

    async def extract(
        self,
        document: StructuredDocument,
        batches: list[Batch],
        on_batch_done: BatchCallback | None = None,
    ) -> ExtractionResult:
        by_ref = document.by_ref()
        metadata_json = document.metadata.model_dump_json(indent=2)
        outline = render_outline(document.sections)
        full_document = render_document(document.sections)
        semaphore = asyncio.Semaphore(self.concurrency)
        completed = 0

        async def run(batch: Batch) -> list[ExtractedItem]:
            nonlocal completed
            prompt = build_extraction_prompt(
                metadata_json,
                outline,
                full_document,
                batch.refs,
                "\n\n".join(render_section(by_ref[ref]) for ref in batch.refs),
            )
            async with semaphore:
                result = await self.llm.generate_json(prompt, ObligationList, SYSTEM_INSTRUCTION)
            completed += 1
            if on_batch_done:
                await on_batch_done(batch, completed, len(result.obligations))
            return [
                ExtractedItem(batch_index=batch.index, order=order, obligation=obligation)
                for order, obligation in enumerate(result.obligations)
            ]

        outcomes = await asyncio.gather(*(run(batch) for batch in batches), return_exceptions=True)

        items: list[ExtractedItem] = []
        failed: list[tuple[int, str]] = []
        for batch, outcome in zip(batches, outcomes):
            if isinstance(outcome, BaseException):
                logger.warning("Extraction of batch %s failed: %s", batch.index, outcome)
                failed.append((batch.index, str(outcome)))
            else:
                items += outcome
        return ExtractionResult(items=items, failed_batches=failed)
