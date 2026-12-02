"""Assigns an owner to open actions stored without one (drafted before every action had to be assigned)."""

import logging

from database.models import ActionItem, ActionPlan, ActionStatus
from repositories import audit_repository, gap_repository, owner_repository
from services.action_plans.owner_assigner import OwnerAssigner, OwnerTask
from services.action_plans.planner import assignable_owners, linked_owners, owned_by_index, owner_snapshot
from utils.llm import GeminiLLM

logger = logging.getLogger(__name__)

ACTOR = "Aegis AI"


async def assign_unowned_actions(llm: GeminiLLM) -> int:
    items = await ActionItem.filter(owner_id__isnull=True, status__not_in=[ActionStatus.DONE, ActionStatus.CANCELLED])
    directory = await owner_repository.list_owners()
    if not items or not directory:
        return 0
    circular_by_plan = dict(await ActionPlan.filter(id__in={item.plan_id for item in items}).values_list("id", "circular_id"))

    assigned = 0
    for circular_id in set(circular_by_plan.values()):
        group = [item for item in items if circular_by_plan[item.plan_id] == circular_id]
        gaps = {gap.obligation.code: gap for gap in await gap_repository.list_for_circular(circular_id) if gap.assessment}
        owners = assignable_owners(list(gaps.values()), directory)
        owned_by = owned_by_index(list(gaps.values()))
        tasks = [
            OwnerTask(item.code, item.title, item.description, linked_owners(
                [gaps[code] for code in item.obligation_codes if code in gaps],
                item.section_ids + item.control_ids + item.system_ids, owned_by,
            ))
            for item in group
        ]
        choices = await OwnerAssigner(llm).assign(tasks, owners)
        for item in group:
            assignment = choices.get(item.code)
            if assignment is None:
                continue
            item.owner_id, item.owner = assignment.owner_id, owner_snapshot(owners, assignment.owner_id)
            item.validation_notes = [*(item.validation_notes or []), assignment.note]
            await item.save(update_fields=["owner_id", "owner", "validation_notes", "updated_at"])
            await audit_repository.add(
                ACTOR, "Assigned action owner", f"{item.code} · {item.title}", item.owner["name"], circular_id,
            )
            assigned += 1
    if assigned:
        logger.info("Assigned owners to %s action(s) that had none", assigned)
    return assigned
