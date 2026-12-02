"""Writes the plain-language change summary of a circular from its obligations and gap-analysis results."""

from database.models import Circular, Coverage
from prompts.change_summary import SYSTEM_INSTRUCTION, build_change_summary_prompt
from repositories import circular_repository, gap_repository
from schemas.change_summary import ChangeSummary
from services.gap_analysis.gap_service import circular_summary
from utils.llm import GeminiLLM


def _document(circular: Circular) -> str:
    lines = [circular_summary(circular)]
    metadata = circular.metadata or {}
    if metadata.get("addressees"):
        lines.append("Addressed to: " + "; ".join(metadata["addressees"]))
    if metadata.get("amends"):
        lines.append("Amends or supersedes: " + "; ".join(metadata["amends"]))
    return "\n".join(lines)


def _gap_lines(gaps: list[gap_repository.ObligationGap], counts: dict[str, int]) -> list[str]:
    lines = [
        f"{counts['assessed']} obligations assessed: {counts['covered']} covered, "
        f"{counts['partially_covered']} partially covered, {counts['not_covered']} not covered"
    ]
    for gap in gaps:
        assessment = gap.assessment
        if assessment is None or assessment.coverage == Coverage.COVERED or gap.obligation.applicable is False:
            continue
        summary = assessment.plain_summary or assessment.rationale
        lines.append(f"- {assessment.coverage.value} ({assessment.severity or 'unrated'}) {gap.obligation.topic}: {summary}")
    return lines


class ChangeSummariser:
    def __init__(self, llm: GeminiLLM):
        self.llm = llm

    async def summarise(self, circular: Circular) -> ChangeSummary:
        gaps = await gap_repository.list_for_circular(circular.id)
        obligations = [f"- {gap.obligation.topic}: {gap.obligation.text}" for gap in gaps]
        prompt = build_change_summary_prompt(
            _document(circular), obligations, _gap_lines(gaps, await gap_repository.summary(circular.id))
        )
        summary = await self.llm.generate_json(prompt, ChangeSummary, SYSTEM_INSTRUCTION)
        await circular_repository.save_plain_summary(circular, summary.model_dump())
        return summary
