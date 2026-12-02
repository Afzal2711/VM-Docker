"""Persistence for gap-analysis evidence matches and verdicts."""

from dataclasses import dataclass
from datetime import datetime, timezone

from tortoise.expressions import Q
from tortoise.transactions import in_transaction

from database.models import Coverage, GapAssessment, Obligation, ObligationMatch, ReviewStatus
from repositories import obligation_repository
from services.gap_analysis.assessor import AssessmentInput, AssessmentOutcome


@dataclass
class ObligationGap:
    obligation: Obligation
    assessment: GapAssessment | None
    matches: list[ObligationMatch]


async def _obligation_ids(circular_id: int) -> list[int]:
    return await Obligation.filter(circular_id=circular_id).values_list("id", flat=True)


async def replace_for_circular(
    circular_id: int,
    inputs: list[AssessmentInput],
    outcomes: list[AssessmentOutcome],
    model: str,
) -> None:
    assessed_at = datetime.now(timezone.utc)
    async with in_transaction():
        obligation_ids = await _obligation_ids(circular_id)
        await GapAssessment.filter(obligation_id__in=obligation_ids).delete()
        await ObligationMatch.filter(obligation_id__in=obligation_ids).delete()
        await ObligationMatch.bulk_create([
            ObligationMatch(
                obligation=item.obligation,
                node_label=node.label,
                node_id=node.id,
                title=node.title,
                score=node.score,
                method=node.method,
                rank=node.rank,
                via=node.via,
                snapshot=node.snapshot,
                relationships=node.relationships,
            )
            for item in inputs
            for node in item.evidence.nodes
        ])
        await GapAssessment.bulk_create([
            GapAssessment(
                obligation=outcome.input.obligation,
                coverage=Coverage(outcome.coverage),
                severity=outcome.severity,
                rationale=outcome.rationale,
                plain_summary=outcome.plain_summary,
                evidence=outcome.evidence,
                missing_requirements=outcome.missing_requirements,
                section_ids=outcome.section_ids,
                control_ids=outcome.control_ids,
                system_ids=outcome.system_ids,
                owner_ids=outcome.owner_ids,
                recommended_actions=outcome.recommended_actions,
                confidence=outcome.confidence,
                confidence_score=outcome.confidence_score,
                validation_notes=outcome.validation_notes,
                context_snapshot=outcome.input.context,
                context_hash=outcome.input.context_hash,
                model=model,
                assessed_at=assessed_at,
            )
            for outcome in outcomes
        ])


async def list_for_circular(circular_id: int, coverage: Coverage | None = None) -> list[ObligationGap]:
    obligations = await obligation_repository.attach_clause_details(await Obligation.filter(circular_id=circular_id))
    ids = [obligation.id for obligation in obligations]
    assessments = {a.obligation_id: a for a in await GapAssessment.filter(obligation_id__in=ids)}
    matches: dict[int, list[ObligationMatch]] = {}
    for match in await ObligationMatch.filter(obligation_id__in=ids):
        matches.setdefault(match.obligation_id, []).append(match)

    gaps = [ObligationGap(o, assessments.get(o.id), matches.get(o.id, [])) for o in obligations]
    if coverage is not None:
        gaps = [gap for gap in gaps if gap.assessment and gap.assessment.coverage == coverage]
    return gaps


async def _gaps_for(obligations: list[Obligation]) -> list[ObligationGap]:
    await obligation_repository.attach_clause_details(obligations)
    ids = [obligation.id for obligation in obligations]
    assessments = {a.obligation_id: a for a in await GapAssessment.filter(obligation_id__in=ids)}
    matches: dict[int, list[ObligationMatch]] = {}
    for match in await ObligationMatch.filter(obligation_id__in=ids):
        matches.setdefault(match.obligation_id, []).append(match)
    return [ObligationGap(o, assessments[o.id], matches.get(o.id, [])) for o in obligations if o.id in assessments]


async def list_assessed(review_status: ReviewStatus | None = None) -> list[ObligationGap]:
    """Assessed obligations across all circulars, except those known not to apply to the organisation."""
    assessments = GapAssessment.all()
    if review_status is not None:
        assessments = assessments.filter(review_status=review_status)
    obligation_ids = await assessments.values_list("obligation_id", flat=True)
    obligations = await Obligation.filter(
        Q(applicable=True) | Q(applicable__isnull=True), id__in=obligation_ids
    ).order_by("circular_id", "position")
    return await _gaps_for(obligations)


async def get_assessed(obligation_id: int) -> ObligationGap | None:
    obligation = await Obligation.get_or_none(id=obligation_id)
    if obligation is None:
        return None
    gaps = await _gaps_for([obligation])
    return gaps[0] if gaps else None


async def assessments_by_code(codes: list[str]) -> dict[str, GapAssessment]:
    obligations = await Obligation.filter(code__in=codes).values_list("id", "code")
    code_by_id = dict(obligations)
    return {code_by_id[a.obligation_id]: a for a in await GapAssessment.filter(obligation_id__in=list(code_by_id))}


async def counts_by_circular() -> dict[int, dict[str, int]]:
    """Obligation count and open-gap count (not covered, applicable or unknown) per circular."""
    counts: dict[int, dict[str, int]] = {}
    obligations = await Obligation.all().values_list("id", "circular_id", "applicable")
    for _, circular_id, _ in obligations:
        counts.setdefault(circular_id, {"obligations": 0, "open_gaps": 0})["obligations"] += 1
    by_id = {obligation_id: (circular_id, applicable) for obligation_id, circular_id, applicable in obligations}
    for obligation_id, coverage in await GapAssessment.all().values_list("obligation_id", "coverage"):
        circular_id, applicable = by_id[obligation_id]
        if coverage != Coverage.COVERED and applicable is not False:
            counts[circular_id]["open_gaps"] += 1
    return counts


async def summary(circular_id: int) -> dict[str, int]:
    obligations = await Obligation.filter(circular_id=circular_id)
    ids = [obligation.id for obligation in obligations]
    counts = {coverage.value: 0 for coverage in Coverage}
    for assessment in await GapAssessment.filter(obligation_id__in=ids):
        counts[assessment.coverage.value] += 1
    return {
        "obligations": len(obligations),
        "applicable": sum(1 for obligation in obligations if obligation.applicable),
        "assessed": sum(counts.values()),
        **counts,
    }
