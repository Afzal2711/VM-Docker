"""Builds the action-plan view shared by the API and the JSON export."""

from repositories import action_plan_repository
from schemas.action_plan_api import ActionItemOut, ActionPlanOut


async def action_plan_out(circular_id: int) -> ActionPlanOut | None:
    plan, items = await action_plan_repository.get_for_circular(circular_id)
    if plan is None:
        return None
    return ActionPlanOut(
        summary=plan.summary,
        open_gap_codes=plan.open_gap_codes,
        model=plan.model,
        validation_notes=plan.validation_notes,
        review_status=plan.review_status,
        generated_at=plan.generated_at,
        items=[ActionItemOut.model_validate(item) for item in items],
    )
