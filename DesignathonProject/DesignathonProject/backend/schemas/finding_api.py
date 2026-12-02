"""Request and response models for the cross-circular findings (review queue) endpoints."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from schemas.action_plan_api import ActionItemOut
from schemas.gap_api import ObligationGapOut


class CircularBriefOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_name: str
    circular_no: str | None
    issuer: str | None
    subject: str | None
    issue_date: date | None
    effective_date: date | None
    status: str


class FindingOut(ObligationGapOut):
    circular: CircularBriefOut
    actions: list[ActionItemOut]


class FindingReviewIn(BaseModel):
    decision: Literal["approved", "rejected"] | None = Field(
        None, description="Sign-off decision; omit to only save edits to a pending finding"
    )
    comment: str | None = Field(None, description="Reviewer comment; required when rejecting")
    draft_text: str | None = Field(None, description="Officer-edited policy wording")
    action_text: str | None = Field(None, description="Officer-edited remediation action")
