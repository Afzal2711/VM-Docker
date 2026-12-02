"""Response models for the circular REST and WebSocket endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class _ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CircularOut(_ORMModel):
    id: int
    source_hash: str
    file_name: str
    page_count: int | None
    circular_no: str | None
    issuer: str | None
    subject: str | None
    issue_date: date | None
    effective_date: date | None
    metadata: dict | None
    plain_summary: dict | None
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime
    obligation_count: int = 0
    open_gap_count: int = 0


class SubmitCircularOut(BaseModel):
    circular: CircularOut
    duplicate: bool
    websocket: str


class ClauseOut(_ORMModel):
    id: int
    ref: str
    parent_ref: str | None
    title: str | None
    kind: str
    depth: int
    position: int
    text: str
    page_start: int
    page_end: int
    footnotes: list[str]
    chunk_index: int | None


class ClauseDetailOut(BaseModel):
    """Where in the circular an obligation's citation is printed."""

    ref: str
    label: str
    kind: str
    title: str | None
    path: list[str]
    page_start: int
    page_end: int
    page: int | None
    locator: str


class ObligationOut(_ORMModel):
    id: int
    code: str
    clause_ref: str
    clause_detail: ClauseDetailOut | None = None
    citation: str
    citation_page: int | None = None
    text: str
    obligated_entity: str
    entity_aliases: list[str]
    obligation_type: str
    topic: str
    timeframes: list[dict]
    conditions: str | None
    referenced_clauses: list[str]
    related_obligations: list[str]
    external_references: list[str]
    confidence: str
    quote_verified: bool
    applicable: bool | None
    applicability_evidence: dict | None
    review_status: str


class EventOut(_ORMModel):
    id: int
    stage: str
    message: str
    progress: float | None
    created_at: datetime
