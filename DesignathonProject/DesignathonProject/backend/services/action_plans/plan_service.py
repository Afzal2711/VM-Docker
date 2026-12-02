"""Action-planning stage: draft, validate, schedule and store the action plan for a circular's open gaps."""

from collections.abc import Awaitable, Callable
from datetime import date

from config import settings
from database.models import Circular, CircularStatus
from repositories import action_plan_repository, gap_repository, owner_repository
from services.action_plans.planner import ActionPlanner, DraftedPlan
from services.gap_analysis.gap_service import circular_summary
from utils.llm import GeminiLLM

Emit = Callable[[Circular, CircularStatus, str, float | None], Awaitable[None]]


class ActionPlanService:
    def __init__(self, llm: GeminiLLM):
        self.llm = llm
        self.planner = ActionPlanner(llm, settings.action_due_buffer_days)

    async def run(self, circular: Circular, emit: Emit, progress: float) -> DraftedPlan:
        gaps = await gap_repository.list_for_circular(circular.id)
        await emit(circular, CircularStatus.PLANNING, "Drafting actions for the open gaps", progress)
        owners = await owner_repository.list_owners()
        drafted = await self.planner.draft(circular, circular_summary(circular), gaps, date.today(), owners)
        await action_plan_repository.replace_for_circular(circular, drafted, self.llm.model)
        return drafted
