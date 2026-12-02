"""Persistence for circulars and their clauses."""

from datetime import date

from tortoise.transactions import in_transaction

from database.models import (
    IN_PROGRESS_STATUSES,
    ActionItem,
    ActionPlan,
    Circular,
    CircularClause,
    CircularStatus,
    GapAssessment,
    Obligation,
    ObligationMatch,
    ProcessingEvent,
)
from schemas.circular_extraction import CircularMetadata
from services.circulars.structurer import Section


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


async def get(circular_id: int) -> Circular | None:
    return await Circular.get_or_none(id=circular_id)


async def get_by_hash(source_hash: str) -> Circular | None:
    return await Circular.get_or_none(source_hash=source_hash)


async def list_all() -> list[Circular]:
    return await Circular.all()


async def create(source_hash: str, file_name: str, file_path: str) -> Circular:
    return await Circular.create(source_hash=source_hash, file_name=file_name, file_path=file_path)


async def set_status(circular: Circular, status: CircularStatus, error: str | None = None) -> None:
    circular.status = status
    circular.error = error
    await circular.save(update_fields=["status", "error", "updated_at"])


async def save_metadata(circular: Circular, metadata: CircularMetadata, page_count: int) -> None:
    circular.page_count = page_count
    circular.circular_no = metadata.circular_no
    circular.issuer = metadata.issuer
    circular.subject = metadata.subject
    circular.issue_date = _parse_date(metadata.issue_date)
    circular.effective_date = _parse_date(metadata.effective_date)
    circular.metadata = metadata.model_dump()
    await circular.save()


async def save_plain_summary(circular: Circular, summary: dict) -> None:
    circular.plain_summary = summary
    await circular.save(update_fields=["plain_summary", "updated_at"])


async def reset_results(circular: Circular) -> None:
    async with in_transaction():
        plan_ids = await ActionPlan.filter(circular_id=circular.id).values_list("id", flat=True)
        await ActionItem.filter(plan_id__in=plan_ids).delete()
        await ActionPlan.filter(circular_id=circular.id).delete()
        obligation_ids = await Obligation.filter(circular_id=circular.id).values_list("id", flat=True)
        await GapAssessment.filter(obligation_id__in=obligation_ids).delete()
        await ObligationMatch.filter(obligation_id__in=obligation_ids).delete()
        await Obligation.filter(circular_id=circular.id).delete()
        await CircularClause.filter(circular_id=circular.id).delete()
        await ProcessingEvent.filter(circular_id=circular.id).delete()
    circular.page_count = None
    circular.metadata = None
    circular.plain_summary = None
    circular.status = CircularStatus.QUEUED
    circular.error = None
    await circular.save()


async def replace_clauses(
    circular: Circular,
    sections: list[Section],
    chunk_index_by_ref: dict[str, int],
) -> dict[str, CircularClause]:
    async with in_transaction():
        await CircularClause.filter(circular_id=circular.id).delete()
        await CircularClause.bulk_create([
            CircularClause(
                circular=circular,
                ref=section.ref,
                parent_ref=section.parent_ref,
                title=section.title,
                kind=section.kind,
                depth=section.depth,
                position=section.position,
                text=section.text,
                page_start=section.page_start,
                page_end=section.page_end,
                footnotes=section.footnotes,
                chunk_index=chunk_index_by_ref.get(section.ref),
            )
            for section in sections
        ])
    return {clause.ref: clause for clause in await CircularClause.filter(circular_id=circular.id)}


async def list_clauses(circular_id: int) -> list[CircularClause]:
    return await CircularClause.filter(circular_id=circular_id)


async def mark_interrupted() -> int:
    return await Circular.filter(status__in=list(IN_PROGRESS_STATUSES)).update(
        status=CircularStatus.FAILED, error="Processing was interrupted by a server restart"
    )
