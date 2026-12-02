"""Asks the LLM for a coverage verdict per obligation, in parallel batches, and validates every verdict
against the evidence snapshot it was given.

Validation:
- ids outside the obligation's retrieved evidence are dropped;
- every evidence item must name a retrieved node and one of its properties, and its value must match that
  property (verbatim or nearly verbatim quote for text, exact value for fields such as status or dates);
- a `covered` verdict without any verified supporting evidence is downgraded to `partially_covered`.

The numeric confidence score scales the LLM's confidence label by the share of its evidence that could be
verified, so a confident verdict built on unverifiable quotes scores lower than one whose quotes all check out.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from database.models import Obligation
from prompts.gap_assessment import SYSTEM_INSTRUCTION, build_assessment_prompt, render_obligation
from schemas.gap_analysis import GapVerdict, GapVerdictList
from services.gap_analysis.retriever import ObligationEvidence
from services.text_match import normalise, quote_in
from utils.llm import GeminiLLM

logger = logging.getLogger(__name__)

MIN_QUOTE_WORDS = 3
CONFIDENCE_BASE = {"high": 0.9, "medium": 0.7, "low": 0.5}
UNVERIFIED_WEIGHT = 0.7


@dataclass
class AssessmentInput:
    obligation: Obligation
    evidence: ObligationEvidence
    context: str
    context_hash: str


@dataclass
class AssessmentOutcome:
    input: AssessmentInput
    coverage: str
    severity: str
    rationale: str
    plain_summary: str
    evidence: list[dict]
    missing_requirements: list[str]
    section_ids: list[str]
    control_ids: list[str]
    system_ids: list[str]
    owner_ids: list[str]
    recommended_actions: list[str]
    confidence: str
    confidence_score: float
    validation_notes: list[str] = field(default_factory=list)


@dataclass
class AssessmentResult:
    outcomes: list[AssessmentOutcome]
    failed: list[tuple[str, str]]


BatchCallback = Callable[[int, int, int, list[AssessmentOutcome]], Awaitable[None]]


def _value_matches(claimed: str, actual) -> bool:
    if actual is None:
        return False
    if isinstance(actual, list):
        return any(_value_matches(claimed, item) for item in actual) or _value_matches(
            claimed, ", ".join(str(item) for item in actual)
        )
    if isinstance(actual, str):
        if normalise(claimed) == normalise(actual):
            return True
        return len(claimed.split()) >= MIN_QUOTE_WORDS and quote_in(claimed, actual)
    return normalise(claimed) == normalise(str(actual))


def _keep_known(ids: list[str], known: set[str], kind: str, notes: list[str]) -> list[str]:
    kept, dropped = [], []
    for node_id in dict.fromkeys(node_id.strip() for node_id in ids):
        (kept if node_id in known else dropped).append(node_id)
    if dropped:
        notes.append(f"Dropped {kind} ids not in the retrieved evidence: {', '.join(dropped)}")
    return kept


def _evidence_owners(evidence: ObligationEvidence, cited_ids: list[str]) -> list[str]:
    """Owners linked by OWNED_BY to the cited nodes, or to any retrieved node when nothing cited has one."""
    owners = evidence.ids("Owner")
    edges = [edge for node in evidence.nodes for edge in node.relationships
             if edge["type"] == "OWNED_BY" and edge["to"] in owners]
    cited = [edge["to"] for node_id in cited_ids for edge in edges if edge["from"] == node_id]
    return list(dict.fromkeys(cited or [edge["to"] for edge in edges]))[:2]


def confidence_score(label: str, checked: list[dict]) -> float:
    base = CONFIDENCE_BASE.get(label, CONFIDENCE_BASE["low"])
    verified_share = sum(1 for entry in checked if entry["verified"]) / len(checked) if checked else 0.0
    return round(base * (UNVERIFIED_WEIGHT + (1 - UNVERIFIED_WEIGHT) * verified_share), 2)


def validate(verdict: GapVerdict, item: AssessmentInput) -> AssessmentOutcome:
    notes: list[str] = []
    evidence = item.evidence
    checked: list[dict] = []
    for claim in verdict.evidence:
        node = evidence.get(claim.node_label, claim.node_id.strip())
        if node is None:
            verified, reason = False, "node not in the retrieved evidence"
        elif claim.property not in node.snapshot:
            verified, reason = False, f"property {claim.property} not on the node"
        elif not _value_matches(claim.value, node.snapshot[claim.property]):
            verified, reason = False, f"value does not match {claim.property}"
        else:
            verified, reason = True, None
        checked.append({**claim.model_dump(), "verified": verified, **({"reason": reason} if reason else {})})
    unverified = sum(1 for entry in checked if not entry["verified"])
    if unverified:
        notes.append(f"{unverified} of {len(checked)} evidence item(s) could not be verified against the snapshot")

    coverage = verdict.coverage
    if coverage == "covered" and not any(entry["verified"] and entry["stance"] == "supports" for entry in checked):
        coverage = "partially_covered"
        notes.append("Downgraded from covered: no verified supporting evidence")

    severity = verdict.severity
    if coverage == "covered":
        severity = "low"
    elif severity == "low":
        severity = "medium"
        notes.append("Raised severity from low to medium: the obligation is not fully covered")

    section_ids = _keep_known(verdict.supporting_section_ids, evidence.ids("PolicySection"), "section", notes)
    control_ids = _keep_known(verdict.supporting_control_ids, evidence.ids("Control"), "control", notes)
    system_ids = _keep_known(verdict.affected_system_ids, evidence.ids("System"), "system", notes)
    if coverage == "covered":
        owner_ids = []
        if verdict.owner_ids:
            notes.append("Ignored owner ids because the obligation is already covered")
    else:
        owner_ids = _keep_known(verdict.owner_ids, evidence.ids("Owner"), "owner", notes)
        if not owner_ids:
            owner_ids = _evidence_owners(evidence, control_ids + system_ids + section_ids)
            if owner_ids:
                notes.append("Owners taken from the cited evidence: " + ", ".join(owner_ids))

    return AssessmentOutcome(
        input=item,
        coverage=coverage,
        severity=severity,
        rationale=verdict.rationale,
        plain_summary=verdict.plain_summary,
        evidence=checked,
        missing_requirements=verdict.missing_requirements,
        section_ids=section_ids,
        control_ids=control_ids,
        system_ids=system_ids,
        owner_ids=owner_ids,
        recommended_actions=verdict.recommended_actions,
        confidence=verdict.confidence,
        confidence_score=confidence_score(verdict.confidence, checked),
        validation_notes=notes,
    )


class GapAssessor:
    def __init__(self, llm: GeminiLLM, batch_size: int, concurrency: int):
        self.llm = llm
        self.batch_size = batch_size
        self.concurrency = concurrency

    async def _ask(self, circular_summary: str, items: list[AssessmentInput]) -> dict[str, GapVerdict]:
        prompt = build_assessment_prompt(circular_summary, [
            (
                render_obligation(
                    item.obligation.code, item.obligation.clause_ref, item.obligation.text, item.obligation.citation,
                    item.obligation.obligated_entity, item.obligation.timeframes, item.obligation.conditions,
                    item.obligation.applicable,
                ),
                item.context,
            )
            for item in items
        ])
        result = await self.llm.generate_json(prompt, GapVerdictList, SYSTEM_INSTRUCTION)
        verdicts: dict[str, GapVerdict] = {}
        for verdict in result.verdicts:
            verdicts.setdefault(verdict.obligation_code.strip(), verdict)
        return verdicts

    async def assess(
        self,
        circular_summary: str,
        items: list[AssessmentInput],
        on_batch_done: BatchCallback | None = None,
    ) -> AssessmentResult:
        batches = [items[start:start + self.batch_size] for start in range(0, len(items), self.batch_size)]
        semaphore = asyncio.Semaphore(self.concurrency)
        completed = 0

        async def ask(batch: list[AssessmentInput]) -> tuple[dict[str, GapVerdict], str | None]:
            async with semaphore:
                try:
                    return await self._ask(circular_summary, batch), None
                except Exception as error:
                    logger.warning("Gap assessment call for %s failed: %s", [i.obligation.code for i in batch], error)
                    return {}, str(error)

        async def run(index: int, batch: list[AssessmentInput]) -> tuple[list[AssessmentOutcome], list[tuple[str, str]]]:
            nonlocal completed
            verdicts, error = await ask(batch)
            failed: list[tuple[str, str]] = []
            for item in batch:
                code = item.obligation.code
                if code not in verdicts and len(batch) > 1:
                    retry, error = await ask([item])
                    verdicts.update(retry)
                if code not in verdicts:
                    failed.append((code, error or "No verdict returned"))
            outcomes = [validate(verdicts[item.obligation.code], item) for item in batch if item.obligation.code in verdicts]
            completed += 1
            if on_batch_done:
                await on_batch_done(index, completed, len(batches), outcomes)
            return outcomes, failed

        results = await asyncio.gather(*(run(index, batch) for index, batch in enumerate(batches)))
        return AssessmentResult(
            outcomes=[outcome for outcomes, _ in results for outcome in outcomes],
            failed=[failure for _, failures in results for failure in failures],
        )
