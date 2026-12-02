from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from database.models import Circular, Coverage, UserAccount, UserRole
from repositories import gap_repository
from routers.auth_dependencies import current_user, require_roles
from routers.dependencies import get_circular_or_404, get_circular_service_dep
from schemas.circular_api import CircularOut, SubmitCircularOut
from schemas.gap_api import GapSummaryOut, ObligationGapOut
from services.circulars.circular_service import CircularBusyError, CircularService, NothingToAnalyseError
from services.circulars.exporter import export_circular, export_path
from services.gap_analysis.report import obligation_gaps

router = APIRouter(prefix="/api/circulars", tags=["gap analysis"], dependencies=[Depends(current_user)])


@router.get("/{circular_id}/gaps", response_model=list[ObligationGapOut])
async def list_gaps(
    circular: Circular = Depends(get_circular_or_404),
    coverage: Coverage | None = Query(None, description="Only obligations with this verdict"),
):
    return await obligation_gaps(circular.id, coverage)


@router.get("/{circular_id}/gaps/summary", response_model=GapSummaryOut)
async def gap_summary(circular: Circular = Depends(get_circular_or_404)):
    return await gap_repository.summary(circular.id)


@router.post("/{circular_id}/gap-analysis", response_model=SubmitCircularOut, status_code=status.HTTP_202_ACCEPTED)
async def rerun_gap_analysis(
    _: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
    circular: Circular = Depends(get_circular_or_404),
    service: CircularService = Depends(get_circular_service_dep),
):
    try:
        await service.analyse_gaps(circular)
    except (CircularBusyError, NothingToAnalyseError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return SubmitCircularOut(
        circular=CircularOut.model_validate(circular), duplicate=False, websocket=f"/ws/circulars/{circular.id}"
    )


@router.get("/{circular_id}/export")
async def download_export(circular: Circular = Depends(get_circular_or_404)):
    path = await export_path(circular)
    if not path.exists():
        path = await export_circular(circular.id)
    return FileResponse(path, media_type="application/json", filename=path.name)
