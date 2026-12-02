"""Schemas for the policy Q&A assistant: the LLM's structured answer and the API request and response."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PolicyVerdict = Literal["allowed", "not_allowed", "conditional", "unclear"]
# `general` is a conversational reply (a greeting, what Aegis can do, an off-topic refusal): no policy claim, so no
# citations.
Verdict = Literal["allowed", "not_allowed", "conditional", "unclear", "general"]
Intent = Literal["greeting", "domain_general", "policy", "off_topic"]


class AssistantRoute(BaseModel):
    """The assistant's first decision: what kind of message this is, which decides what it does next."""

    intent: Intent = Field(description="greeting, domain_general, policy or off_topic")


class ConversationReply(BaseModel):
    answer: str = Field(description="A short, friendly reply of one to four sentences")


class QueryRewrite(BaseModel):
    search_query: str = Field(description="A new search phrase for the approved policies, worded differently")


class AnswerCitation(BaseModel):
    node_id: str = Field(description="id of the context node the quote is taken from, exactly as shown")
    quote: str = Field(description="Verbatim quote of at most about 40 words copied from one property of that node")


class AssistantAnswer(BaseModel):
    answer: str = Field(description="Plain-language answer of 2-5 sentences, based only on the company context")
    verdict: PolicyVerdict
    citations: list[AnswerCitation] = Field(description="The context passages the answer relies on")
    follow_up: str | None = Field(
        description="The owner to contact about this answer: the owner linked to a cited policy, control or system, "
        "as 'Name (Role), owner of the <name>'; null when nothing cited has a linked owner"
    )


class WorkspaceAssistantAnswer(BaseModel):
    answer: str = Field(
        description="A concise, plain-language answer based only on the supplied live workspace records",
    )


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class CitationOut(BaseModel):
    node_id: str
    node_label: str
    title: str | None
    quote: str


class SourceOut(BaseModel):
    label: str
    id: str
    title: str | None
    score: float | None
    method: str


class AskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    verdict: Verdict
    grounded: bool
    citations: list[CitationOut]
    sources: list[SourceOut]
    follow_up: str | None
    validation_notes: list[str]
    asked_by: str | None
    created_at: datetime
