"""Gap-analysis stage: retrieve company evidence for every obligation, judge coverage, store the results."""

import logging
from collections.abc import Awaitable, Callable

from config import settings
from database.models import Circular, CircularStatus
from repositories import gap_repository, obligation_repository
from services.gap_analysis.assessor import AssessmentInput, AssessmentOutcome, GapAssessor
from services.gap_analysis.context import context_hash, render_evidence
from services.gap_analysis.retriever import EvidenceQuery, EvidenceRetriever
from utils.embedding_model import EmbeddingModel
from utils.llm import GeminiLLM

logger = logging.getLogger(__name__)

Emit = Callable[[Circular, CircularStatus, str, float | None], Awaitable[None]]

RETRIEVAL_PROGRESS = 0.66
ASSESSMENT_PROGRESS_END = 0.88


def circular_summary(circular: Circular) -> str:
    parts = [
        f"Issuer: {circular.issuer or 'unknown'}",
        f"Reference: {circular.circular_no or 'none'}",
        f"Subject: {circular.subject or 'unknown'}",
        f"Issued: {circular.issue_date or 'unknown'}",
        f"Effective: {circular.effective_date or 'not stated'}",
    ]
    return "\n".join(parts)


def _describe(outcomes: list[AssessmentOutcome]) -> str:
    counts: dict[str, int] = {}
    for outcome in outcomes:
        counts[outcome.coverage] = counts.get(outcome.coverage, 0) + 1
    return ", ".join(f"{count} {coverage.replace('_', ' ')}" for coverage, count in sorted(counts.items())) or "no verdicts"


class GapAnalyser:
    def __init__(self, llm: GeminiLLM, embedder: EmbeddingModel):
        self.llm = llm
        self.retriever = EvidenceRetriever(embedder, settings.extraction_concurrency)
        self.assessor = GapAssessor(llm, settings.obligations_per_batch, settings.extraction_concurrency)

    async def run(self, circular: Circular, emit: Emit) -> dict[str, int]:
        obligations = await obligation_repository.list_for_circular(circular.id)
        if not obligations:
            await gap_repository.replace_for_circular(circular.id, [], [], self.llm.model)
            await emit(circular, CircularStatus.ANALYSING, "No obligations to analyse", ASSESSMENT_PROGRESS_END)
            return await gap_repository.summary(circular.id)

        evidence = await self.retriever.retrieve_many([EvidenceQuery(o.text, o.topic) for o in obligations])
        inputs = []
        for obligation, found in zip(obligations, evidence):
            context = render_evidence(found.nodes)
            inputs.append(AssessmentInput(obligation, found, context, context_hash(context)))
        node_counts = {label: len({n.id for item in evidence for n in item.nodes if n.label == label})
                       for label in ("PolicySection", "Control", "System", "Owner")}
        await emit(
            circular, CircularStatus.ANALYSING,
            f"Retrieved evidence for {len(obligations)} obligations: {node_counts['PolicySection']} policy sections, "
            f"{node_counts['Control']} controls, {node_counts['System']} systems, {node_counts['Owner']} owners",
            RETRIEVAL_PROGRESS,
        )

        async def on_batch_done(index: int, done: int, total: int, outcomes: list[AssessmentOutcome]) -> None:
            progress = RETRIEVAL_PROGRESS + (ASSESSMENT_PROGRESS_END - RETRIEVAL_PROGRESS) * done / total
            codes = [outcome.input.obligation.code for outcome in outcomes]
            label = f"{codes[0]} to {codes[-1]}" if codes else "no verdicts"
            await emit(
                circular, CircularStatus.ANALYSING,
                f"Batch {index + 1} ({label}): {_describe(outcomes)}; {done}/{total} batches done",
                round(progress, 3),
            )

        result = await self.assessor.assess(circular_summary(circular), inputs, on_batch_done)
        if not result.outcomes:
            raise RuntimeError(f"Gap assessment produced no verdicts: {result.failed[0][1] if result.failed else 'unknown error'}")
        await gap_repository.replace_for_circular(circular.id, inputs, result.outcomes, self.llm.model)
        if result.failed:
            await emit(
                circular, CircularStatus.ANALYSING,
                f"{len(result.failed)} obligation(s) got no verdict: {', '.join(code for code, _ in result.failed)}",
                ASSESSMENT_PROGRESS_END,
            )
        return await gap_repository.summary(circular.id)
