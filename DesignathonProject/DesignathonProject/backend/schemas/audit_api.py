"""Request and response models for the audit trail endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: str
    action: str
    target: str
    detail: str | None
    circular_id: int | None
    created_at: datetime


class AuditEventIn(BaseModel):
    """An entry recorded by the interface. The actor is taken from the session, never from the request."""

    action: str = Field(min_length=1, max_length=120)
    target: str = Field(min_length=1, max_length=300)
    detail: str | None = Field(None, max_length=2000)
    circular_id: int | None = None
