"""Structured-output schemas exchanged with the LLM during gap analysis."""

from typing import Literal

from pydantic import BaseModel, Field

from schemas.circular_extraction import Confidence

CoverageLevel = Literal["covered", "partially_covered", "not_covered"]
EvidenceStance = Literal["supports", "partially_supports", "contradicts"]
EvidenceLabel = Literal["Policy", "PolicySection", "Control", "System", "Owner"]
Severity = Literal["critical", "high", "medium", "low"]


class EvidenceItem(BaseModel):
    node_label: EvidenceLabel
    node_id: str = Field(description="id of the evidence node, exactly as shown in the evidence block")
    property: str = Field(description="Property the value is copied from, e.g. text, status, last_tested, frequency")
    value: str = Field(description="Verbatim quote or value copied from that property of that node")
    requirement: str = Field(description="The part of the obligation this evidence supports or contradicts")
    stance: EvidenceStance


class GapVerdict(BaseModel):
    obligation_code: str = Field(description="Code of the obligation being assessed, e.g. OBL-0002-014")
    coverage: CoverageLevel
    severity: Severity = Field(description="Risk of leaving this gap open; low when the obligation is covered")
    rationale: str = Field(description="2-4 sentences explaining the verdict in terms of the evidence")
    plain_summary: str = Field(
        description="1-2 plain-language sentences for a non-specialist: what the regulation requires and what the "
        "company has to change, or that it is already covered"
    )
    evidence: list[EvidenceItem]
    missing_requirements: list[str] = Field(description="Parts of the obligation that the company evidence does not meet")
    supporting_section_ids: list[str] = Field(description="PolicySection ids that address the obligation")
    supporting_control_ids: list[str] = Field(description="Control ids that enforce the obligation")
    affected_system_ids: list[str] = Field(description="System ids that would need to change or that implement it")
    owner_ids: list[str] = Field(
        description="Owner ids accountable for closing a partial or uncovered gap; empty when coverage is complete"
    )
    recommended_actions: list[str] = Field(description="Concrete actions to close each gap; empty when covered")
    confidence: Confidence


class GapVerdictList(BaseModel):
    verdicts: list[GapVerdict]
