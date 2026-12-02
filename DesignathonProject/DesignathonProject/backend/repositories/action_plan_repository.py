"""Persistence for circular action plans and their items."""

from datetime import datetime, timezone

from tortoise.transactions import in_transaction

from database.models import ActionItem, ActionPlan, Circular
from services.action_plans.planner import DraftedPlan


async def replace_for_circular(circular: Circular, drafted: DraftedPlan, model: str) -> ActionPlan:
    async with in_transaction():
        plan_ids = await ActionPlan.filter(circular_id=circular.id).values_list("id", flat=True)
        await ActionItem.filter(plan_id__in=plan_ids).delete()
        await ActionPlan.filter(circular_id=circular.id).delete()
        plan = await ActionPlan.create(
            circular=circular,
            summary=drafted.summary,
            open_gap_codes=drafted.open_gap_codes,
            model=model,
            validation_notes=drafted.validation_notes,
            generated_at=datetime.now(timezone.utc),
        )
        await ActionItem.bulk_create([
            ActionItem(
                plan=plan,
                code=f"ACT-{circular.id:04d}-{position:03d}",
                position=position,
                title=item.title,
                description=item.description,
                action_type=item.action_type,
                priority=item.priority,
                owner_id=item.owner_id,
                owner=item.owner,
                obligation_codes=item.obligation_codes,
                section_ids=item.section_ids,
                control_ids=item.control_ids,
                system_ids=item.system_ids,
                acceptance_criteria=item.acceptance_criteria,
                policy_updates=item.policy_updates,
                compliance_deadline=item.compliance_deadline,
                due_date=item.due_date,
                due_date_basis=item.due_date_basis,
                source=item.source,
                validation_notes=item.validation_notes,
            )
            for position, item in enumerate(drafted.items, start=1)
        ])
    return plan


async def items_by_circular(circular_ids: list[int] | None = None) -> dict[int, list[ActionItem]]:
    plans = ActionPlan.all() if circular_ids is None else ActionPlan.filter(circular_id__in=circular_ids)
    circular_by_plan = dict(await plans.values_list("id", "circular_id"))
    items: dict[int, list[ActionItem]] = {}
    for item in await ActionItem.filter(plan_id__in=list(circular_by_plan)).order_by("plan_id", "position"):
        items.setdefault(circular_by_plan[item.plan_id], []).append(item)
    return items


async def get_item(code: str) -> tuple[ActionItem, int] | None:
    """The item with its circular id."""
    item = await ActionItem.get_or_none(code=code)
    if item is None:
        return None
    plan = await ActionPlan.get(id=item.plan_id)
    return item, plan.circular_id


async def get_for_circular(circular_id: int) -> tuple[ActionPlan | None, list[ActionItem]]:
    plan = await ActionPlan.get_or_none(circular_id=circular_id)
    if plan is None:
        return None, []
    return plan, await ActionItem.filter(plan_id=plan.id)
