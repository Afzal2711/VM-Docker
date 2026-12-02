from fastapi import APIRouter, Depends, HTTPException, status

from database.models import Circular, UserAccount, UserRole
from routers.auth_dependencies import current_user, require_roles
from routers.dependencies import get_circular_or_404, get_circular_service_dep
from schemas.action_plan_api import ActionPlanOut
from schemas.circular_api import CircularOut, SubmitCircularOut
from services.action_plans.report import action_plan_out
from services.circulars.circular_service import CircularBusyError, CircularService, NothingToAnalyseError

router = APIRouter(prefix="/api/circulars", tags=["action plans"], dependencies=[Depends(current_user)])


@router.get("/{circular_id}/action-plan", response_model=ActionPlanOut)
async def get_action_plan(circular: Circular = Depends(get_circular_or_404)):
    plan = await action_plan_out(circular.id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Circular {circular.id} has no action plan yet")
    return plan


@router.post("/{circular_id}/action-plan", response_model=SubmitCircularOut, status_code=status.HTTP_202_ACCEPTED)
async def redraft_action_plan(
    _: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
    circular: Circular = Depends(get_circular_or_404),
    service: CircularService = Depends(get_circular_service_dep),
):
    try:
        await service.draft_action_plan(circular)
    except (CircularBusyError, NothingToAnalyseError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return SubmitCircularOut(
        circular=CircularOut.model_validate(circular), duplicate=False, websocket=f"/ws/circulars/{circular.id}"
    )
