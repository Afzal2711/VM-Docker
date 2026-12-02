"""Structured-output schema for the plain-language summary of a regulatory change."""

from pydantic import BaseModel, Field


class ChangeSummary(BaseModel):
    headline: str = Field(description="One sentence, at most 20 words, saying what changed")
    summary: str = Field(description="3-5 plain-language sentences on what the document requires and why it matters")
    key_changes: list[str] = Field(description="3-6 short bullet points, each one concrete requirement or change")
    who_is_affected: str = Field(description="The kinds of regulated entities and teams the document applies to")
    key_dates: list[str] = Field(description="Dates and deadlines from the document, each with what is due")
    impact_on_us: str = Field(
        description="2-3 sentences on what the gap analysis means for the organisation: what is already covered "
        "and what must change"
    )
