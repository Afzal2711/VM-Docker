"""Chooses the accountable owner for actions that have none, so no action is left unassigned.

One LLM call picks an owner from the directory for every action at once. A choice is kept only when its id is in
the directory. Actions the LLM leaves out, or gives an unknown id, fall back in order to: the first linked owner
(owners of the controls, systems and policies the action touches), then the compliance officer, then the first
owner in the directory.
"""

import logging
from dataclasses import dataclass

from prompts.owner_assignment import SYSTEM_INSTRUCTION, build_owner_assignment_prompt
from schemas.action_plan import OwnerChoiceList
from utils.llm import GeminiLLM, LLMError

logger = logging.getLogger(__name__)

COMPLIANCE_ROLE = "compliance officer"


@dataclass
class OwnerTask:
    key: str
    title: str
    description: str
    linked_owner_ids: list[str]


@dataclass
class OwnerAssignment:
    owner_id: str
    note: str


def render_directory(owners: dict[str, dict]) -> str:
    return "\n".join(
        f"- {owner_id}: {owner.get('name')}, {owner.get('role')}, {owner.get('department')}"
        + (f"; owns {', '.join(owner['owns'])}" if owner.get("owns") else "")
        for owner_id, owner in sorted(owners.items())
    )


def default_owner(linked_owner_ids: list[str], owners: dict[str, dict]) -> str | None:
    linked = next((owner_id for owner_id in linked_owner_ids if owner_id in owners), None)
    if linked:
        return linked
    officer = next((owner_id for owner_id, owner in sorted(owners.items())
                    if COMPLIANCE_ROLE in (owner.get("role") or "").lower()), None)
    return officer or next(iter(sorted(owners)), None)


class OwnerAssigner:
    def __init__(self, llm: GeminiLLM):
        self.llm = llm

    async def assign(self, tasks: list[OwnerTask], owners: dict[str, dict]) -> dict[str, OwnerAssignment]:
        if not tasks or not owners:
            return {}
        chosen: dict[str, tuple[str, str]] = {}
        if self.llm.available:
            rendered = [
                f"ACTION {task.key}: {task.title}\n{task.description}"
                + (f"\nLinked owners: {', '.join(task.linked_owner_ids)}" if task.linked_owner_ids else "")
                for task in tasks
            ]
            try:
                result = await self.llm.generate_json(
                    build_owner_assignment_prompt(render_directory(owners), rendered), OwnerChoiceList, SYSTEM_INSTRUCTION,
                )
                for choice in result.choices:
                    if choice.owner_id.strip() in owners:
                        chosen.setdefault(choice.action_key.strip(), (choice.owner_id.strip(), choice.reason))
            except LLMError as error:
                logger.warning("Owner assignment call failed, using linked owners: %s", error)

        assignments: dict[str, OwnerAssignment] = {}
        for task in tasks:
            if task.key in chosen:
                owner_id, reason = chosen[task.key]
                assignments[task.key] = OwnerAssignment(owner_id, f"Owner chosen by the owner-assignment agent: {reason}")
                continue
            owner_id = default_owner(task.linked_owner_ids, owners)
            if owner_id:
                assignments[task.key] = OwnerAssignment(owner_id, f"Owner {owner_id} assigned from the linked evidence and roles")
        return assignments
