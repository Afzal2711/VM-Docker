"""Structured-output schemas exchanged with the LLM when drafting an action plan."""

from typing import Literal

from pydantic import BaseModel, Field

ActionType = Literal["policy_update", "control_design", "control_testing", "system_change", "process_change", "training", "reporting"]
Priority = Literal["critical", "high", "medium", "low"]


class PolicyUpdateDraft(BaseModel):
    section_id: str = Field(description="Id of the PolicySection being amended, from the linked evidence")
    proposed_text: str = Field(
        description="The complete revised text of that section: the current text with the changes needed to meet the "
        "missing requirements, keeping unaffected wording unchanged"
    )
    change_note: str = Field(description="One sentence saying what was changed and why")


class ActionItemDraft(BaseModel):
    title: str = Field(description="Imperative title, at most 12 words")
    description: str = Field(description="What exactly must change and where, 2-4 sentences, keeping the regulatory numbers")
    action_type: ActionType
    priority: Priority
    owner_id: str = Field(description="Owner id from the owner directory who is accountable for this action")
    obligation_codes: list[str] = Field(description="Codes of the open gaps this action closes")
    section_ids: list[str] = Field(description="PolicySection ids to amend or that this action relies on")
    control_ids: list[str] = Field(description="Control ids to add, redesign or test")
    system_ids: list[str] = Field(description="System ids that must change")
    acceptance_criteria: list[str] = Field(description="Verifiable conditions that show the action is complete")
    policy_updates: list[PolicyUpdateDraft] = Field(
        description="Drafted amendments, one per policy section this action changes; empty when no policy text changes"
    )
    compliance_deadline: str | None = Field(
        description="YYYY-MM-DD only when the circular explicitly states a date or period by which entities must comply "
        "with these obligations; otherwise null"
    )


class ActionPlanDraft(BaseModel):
    summary: str = Field(description="3-5 sentence overview of the open gaps and how the plan closes them")
    items: list[ActionItemDraft]


class OwnerChoice(BaseModel):
    action_key: str = Field(description="The key of the action, exactly as given")
    owner_id: str = Field(description="Owner id from the owner directory")
    reason: str = Field(description="One sentence on why this owner is accountable")


class OwnerChoiceList(BaseModel):
    choices: list[OwnerChoice]
