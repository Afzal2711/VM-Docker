"""Persistence for the questions put to the policy assistant and the answers given."""

from database.models import AssistantExchange


async def add(**values) -> AssistantExchange:
    return await AssistantExchange.create(**values)


async def list_recent(limit: int, asked_by: str | None = None) -> list[AssistantExchange]:
    query = AssistantExchange.all()
    if asked_by:
        query = query.filter(asked_by=asked_by)
    return await query.limit(limit)
