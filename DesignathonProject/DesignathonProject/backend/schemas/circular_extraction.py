"""Structured-output schemas exchanged with the LLM during circular ingestion."""

from typing import Literal

from pydantic import BaseModel, Field

SectionKind = Literal["preamble", "clause", "recital", "definition", "annexure", "closing", "signature"]
ObligationType = Literal["action", "prohibition", "reporting", "record_keeping", "disclosure", "permission"]
TimeframeKind = Literal["deadline", "retention", "frequency", "validity"]
TimeUnit = Literal["hours", "days", "working_days", "weeks", "months", "years"]
Confidence = Literal["high", "medium", "low"]


class CircularMetadata(BaseModel):
    circular_no: str | None = Field(description="Reference number printed on the document, if any")
    issuer: str = Field(description="Issuing regulator or authority")
    issue_date: str | None = Field(description="Date of issue as YYYY-MM-DD")
    subject: str = Field(description="Subject or title of the document")
    addressees: list[str] = Field(description="Entities the document is addressed to")
    effective_date: str | None = Field(description="Date the provisions take effect as YYYY-MM-DD, if stated")
    amends: list[str] = Field(description="Earlier circulars, regulations or directions this document amends or supersedes")


class SectionSpan(BaseModel):
    ref: str = Field(description="Unique section label as printed, qualified with the parent label when the printed label repeats")
    parent_ref: str | None = Field(description="ref of the enclosing section, or null for top-level sections")
    title: str | None = Field(description="Printed heading, or a 3-8 word descriptive title")
    kind: SectionKind
    start_line: int = Field(description="First body line number of this section's own text")
    end_line: int = Field(description="Last body line number of this section's own text, before its first child")
    footnote_lines: list[int] = Field(description="Footnote line numbers whose markers appear in this section")


class DocumentStructure(BaseModel):
    metadata: CircularMetadata
    sections: list[SectionSpan]


class Timeframe(BaseModel):
    kind: TimeframeKind
    value: int | None
    unit: TimeUnit | None
    trigger: str | None = Field(description="Event the period is counted from, e.g. 'from noticing the incident'")


class ExtractedObligation(BaseModel):
    clause_ref: str = Field(description="The [[ref]] of the target section the citation is taken from")
    citation: str = Field(description="Verbatim, contiguous quote from that section supporting the obligation")
    obligation: str = Field(description="Self-contained statement of the duty with all references resolved")
    obligated_entity: str = Field(description="Entity that must comply, as named in the document")
    entity_aliases: list[str] = Field(
        description="Alternative names and the concrete regulated entity categories the obligated entity covers"
    )
    obligation_type: ObligationType
    topic: str = Field(description="Short topic label, 2-5 words")
    timeframes: list[Timeframe]
    conditions: str | None = Field(description="Conditions or exceptions that limit when the obligation applies")
    referenced_clauses: list[str] = Field(description="refs from the outline that this obligation depends on")
    external_references: list[str] = Field(description="Other laws, regulations or circulars the obligation refers to")
    confidence: Confidence


class ObligationList(BaseModel):
    obligations: list[ExtractedObligation]


class OrganizationAliases(BaseModel):
    aliases: list[str] = Field(description="Specific regulated-entity categories and legal forms of the organisation")
