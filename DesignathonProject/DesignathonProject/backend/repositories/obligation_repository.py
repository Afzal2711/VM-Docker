"""Persistence for extracted obligations."""

from tortoise.transactions import in_transaction

from database.models import Circular, CircularClause, GapAssessment, Obligation, ObligationMatch
from services.circulars.citation import build_clause_detail
from services.circulars.consolidator import ConsolidatedObligation


async def replace_for_circular(
    circular: Circular,
    obligations: list[ConsolidatedObligation],
    clauses_by_ref: dict[str, CircularClause],
) -> int:
    async with in_transaction():
        obligation_ids = await Obligation.filter(circular_id=circular.id).values_list("id", flat=True)
        await GapAssessment.filter(obligation_id__in=obligation_ids).delete()
        await ObligationMatch.filter(obligation_id__in=obligation_ids).delete()
        await Obligation.filter(circular_id=circular.id).delete()
        await Obligation.bulk_create([
            Obligation(
                circular=circular,
                clause=clauses_by_ref.get(item.clause_ref),
                code=item.code,
                clause_ref=item.clause_ref,
                position=item.position,
                citation=item.citation,
                text=item.text,
                obligated_entity=item.obligated_entity,
                entity_aliases=item.entity_aliases,
                obligation_type=item.obligation_type,
                topic=item.topic,
                timeframes=item.timeframes,
                conditions=item.conditions,
                referenced_clauses=item.referenced_clauses,
                related_obligations=item.related_obligations,
                external_references=item.external_references,
                confidence=item.confidence,
                quote_verified=item.quote_verified,
                citation_page=item.citation_page,
                applicable=item.applicable,
                applicability_evidence=item.applicability_evidence,
            )
            for item in obligations
        ])
    return len(obligations)


async def attach_clause_details(obligations: list[Obligation]) -> list[Obligation]:
    """Sets `clause_detail` (the exact clause, heading path and page) on each obligation, for the API to serve."""
    clauses_by_circular: dict[int, dict[str, CircularClause]] = {}
    for circular_id in {obligation.circular_id for obligation in obligations}:
        clauses_by_circular[circular_id] = {
            clause.ref: clause for clause in await CircularClause.filter(circular_id=circular_id)
        }
    for obligation in obligations:
        obligation.clause_detail = build_clause_detail(obligation, clauses_by_circular[obligation.circular_id])
    return obligations


async def list_for_circular(circular_id: int, applicable: bool | None = None) -> list[Obligation]:
    query = Obligation.filter(circular_id=circular_id)
    if applicable is not None:
        query = query.filter(applicable=applicable)
    return await attach_clause_details(await query)
