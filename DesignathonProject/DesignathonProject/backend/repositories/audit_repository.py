"""Persistence for the compliance audit trail."""

from database.models import AuditEvent

SYSTEM_ACTOR = "Aegis AI"


async def add(actor: str, action: str, target: str, detail: str | None = None, circular_id: int | None = None) -> AuditEvent:
    return await AuditEvent.create(actor=actor, action=action, target=target, detail=detail, circular_id=circular_id)


async def list_recent(limit: int, circular_id: int | None = None) -> list[AuditEvent]:
    query = AuditEvent.all()
    if circular_id is not None:
        query = query.filter(circular_id=circular_id)
    return await query.limit(limit)
