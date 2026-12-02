import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse

from config import settings
from database.models import Circular, UserAccount, UserRole
from repositories import circular_repository, event_repository, obligation_repository
from routers.auth_dependencies import current_user, require_roles
from routers.dependencies import get_circular_or_404, get_circular_service_dep
from schemas.circular_api import (
    CircularOut,
    ClauseOut,
    EventOut,
    ObligationOut,
    SubmitCircularOut,
)
from services.circulars.circular_service import CircularBusyError, CircularService
from services.circulars.report import circular_out, circulars_out
from services.circulars.storage import safe_file_name
from utils.logging_config import SECURITY_LOGGER

logger = logging.getLogger(__name__)
security_logger = logging.getLogger(SECURITY_LOGGER)

router = APIRouter(prefix="/api/circulars", tags=["circulars"], dependencies=[Depends(current_user)])

PDF_SIGNATURE = b"%PDF-"


def _submit_response(circular: Circular, duplicate: bool, status_code: int) -> JSONResponse:
    body = SubmitCircularOut(
        circular=CircularOut.model_validate(circular),
        duplicate=duplicate,
        websocket=f"/ws/circulars/{circular.id}",
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


@router.post("", response_model=SubmitCircularOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_circular(
    file: UploadFile = File(..., description="Circular PDF"),
    force: bool = Query(False, description="Re-process even if an identical file was uploaded before"),
    user: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
    service: CircularService = Depends(get_circular_service_dep),
):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    file_name = safe_file_name(file.filename)
    if not data:
        logger.warning("User %s uploaded an empty file '%s'", user.id, file_name)
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(data) > limit:
        logger.warning("User %s uploaded '%s' over the %s MB limit", user.id, file_name, settings.max_upload_mb)
        raise HTTPException(status_code=413, detail=f"The file is larger than {settings.max_upload_mb} MB")
    if not data.startswith(PDF_SIGNATURE):
        security_logger.warning("User %s uploaded '%s', which is not a PDF; it was rejected", user.id, file_name)
        raise HTTPException(status_code=415, detail="Only PDF files are supported")
    try:
        registration = await service.submit(data, file_name, force, user.name)
    except CircularBusyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    logger.info(
        "User %s uploaded '%s' (%d bytes) as circular %s%s%s",
        user.id,
        file_name,
        len(data),
        registration.circular.id,
        " - duplicate of an earlier upload" if registration.duplicate else "",
        " (forced re-processing)" if force else "",
    )
    status_code = status.HTTP_200_OK if registration.duplicate else status.HTTP_202_ACCEPTED
    return _submit_response(registration.circular, registration.duplicate, status_code)


@router.get("", response_model=list[CircularOut])
async def list_circulars(
    _: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
):
    return await circulars_out(await circular_repository.list_all())


@router.get("/{circular_id}", response_model=CircularOut)
async def get_circular(circular: Circular = Depends(get_circular_or_404)):
    return await circular_out(circular)


@router.delete("/{circular_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_circular(
    admin: UserAccount = Depends(require_roles(UserRole.ADMINISTRATOR)),
    circular: Circular = Depends(get_circular_or_404),
    service: CircularService = Depends(get_circular_service_dep),
):
    try:
        await service.delete(circular, admin.name)
    except CircularBusyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    security_logger.warning("Administrator %s deleted circular %s ('%s')", admin.id, circular.id, circular.file_name)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{circular_id}/source")
async def view_source(circular: Circular = Depends(get_circular_or_404)):
    path = Path(circular.file_path).resolve()
    if not path.is_relative_to(settings.uploads_dir.resolve()) or not path.is_file():
        logger.warning("Source PDF for circular %s is missing or outside the uploads folder", circular.id)
        raise HTTPException(status_code=404, detail="The original PDF for this regulation is no longer stored")
    return FileResponse(path, media_type="application/pdf", filename=circular.file_name, content_disposition_type="inline")


@router.get("/{circular_id}/clauses", response_model=list[ClauseOut])
async def list_clauses(circular: Circular = Depends(get_circular_or_404)):
    return await circular_repository.list_clauses(circular.id)


@router.get("/{circular_id}/obligations", response_model=list[ObligationOut])
async def list_obligations(
    circular: Circular = Depends(get_circular_or_404),
    applicable: bool | None = Query(None, description="Filter by applicability to the organisation"),
):
    return await obligation_repository.list_for_circular(circular.id, applicable)


@router.get("/{circular_id}/events", response_model=list[EventOut])
async def list_events(circular: Circular = Depends(get_circular_or_404)):
    return await event_repository.list_for_circular(circular.id)


@router.post("/{circular_id}/reprocess", response_model=SubmitCircularOut, status_code=status.HTTP_202_ACCEPTED)
async def reprocess_circular(
    circular: Circular = Depends(get_circular_or_404),
    user: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR)),
    service: CircularService = Depends(get_circular_service_dep),
):
    try:
        await service.reprocess(circular)
    except CircularBusyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    logger.info("User %s restarted processing of circular %s", user.id, circular.id)
    return _submit_response(circular, False, status.HTTP_202_ACCEPTED)
