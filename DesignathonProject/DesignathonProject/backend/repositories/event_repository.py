"""Persistence for pipeline progress events."""

from database.models import ProcessingEvent


async def add(circular_id: int, stage: str, message: str, progress: float | None) -> ProcessingEvent:
    return await ProcessingEvent.create(circular_id=circular_id, stage=stage, message=message, progress=progress)


async def list_for_circular(circular_id: int, after_id: int = 0) -> list[ProcessingEvent]:
    return await ProcessingEvent.filter(circular_id=circular_id, id__gt=after_id)
