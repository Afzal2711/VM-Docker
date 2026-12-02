import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from database.models import ReviewStatus, UserAccount, UserRole
from routers.auth_dependencies import require_roles
from schemas.finding_api import FindingOut, FindingReviewIn
from services.findings import finding_service
from services.findings.finding_service import FindingConflictError, FindingNotFoundError, InvalidReviewError

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/findings",
    tags=["findings"],
    dependencies=[Depends(require_roles(UserRole.COMPLIANCE_OFFICER, UserRole.ADMINISTRATOR))],
)


@router.get("", response_model=list[FindingOut])
async def list_findings(
    review_status: ReviewStatus | None = Query(None, description="Only findings with this review status"),
):
    return await finding_service.list_findings(review_status)


@router.get("/{obligation_id}", response_model=FindingOut)
async def get_finding(obligation_id: int):
    try:
        return await finding_service.get_finding(obligation_id)
    except FindingNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.patch("/{obligation_id}/review", response_model=FindingOut)
async def review_finding(
    obligation_id: int,
    review: FindingReviewIn,
    officer: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER)),
):
    try:
        reviewed = await finding_service.review(obligation_id, review, officer.name)
        logger.info(
            "Officer %s reviewed finding %s: decision=%s, edited=%s",
            officer.id,
            obligation_id,
            review.decision or "none",
            ", ".join(sorted(review.model_dump(exclude_unset=True, exclude={"decision"}))) or "nothing",
        )
        return reviewed
    except FindingNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except FindingConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except InvalidReviewError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
