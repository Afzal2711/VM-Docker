"""Request and response models for the cross-circular action items endpoints."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from database.models import ActionStatus
from schemas.action_plan_api import ActionItemOut
from schemas.circular_api import ObligationOut
from schemas.finding_api import CircularBriefOut


class ActionOut(ActionItemOut):
    circular: CircularBriefOut


class ActionUpdateIn(BaseModel):
    status: ActionStatus | None = None
    owner_id: str | None = Field(None, description="Id of a responsible owner (see GET /api/owners)")
    due_date: date | None = None
    title: str | None = None
    description: str | None = None
    comment: str | None = Field(None, description="Optional note recorded in the audit trail")


class PolicyUpdateSubmissionIn(BaseModel):
    section_id: str = Field(..., min_length=1, max_length=128)
    proposed_text: str = Field(..., min_length=1)


class ActionSubmissionIn(BaseModel):
    completion_notes: str = Field(..., min_length=1, max_length=10000)
    policy_updates: list[PolicyUpdateSubmissionIn] = Field(default_factory=list)


class ActionVerificationIn(BaseModel):
    decision: Literal["approved", "changes_requested"]
    comment: str | None = Field(None, max_length=10000)


class PolicySectionContextOut(BaseModel):
    section_id: str
    title: str | None
    breadcrumb: str | None
    text: str
    page: int | None
    source_available: bool


class ActionObligationOut(ObligationOut):
    source_page: int | None = None
