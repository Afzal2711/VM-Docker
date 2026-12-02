import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from config import settings
from database.neo4j_client import Neo4jError, ServiceUnavailable
from database.models import UserAccount, UserRole
from repositories import circular_repository, obligation_repository
from routers.auth_dependencies import current_user, require_roles
from schemas.action_api import (
    ActionObligationOut,
    ActionOut,
    ActionSubmissionIn,
    ActionUpdateIn,
    ActionVerificationIn,
    PolicySectionContextOut,
)
from services.action_plans import action_service
from services.action_plans.action_service import (
    ActionNotFoundError,
    ActionVerificationConflictError,
    InvalidActionUpdateError,
)
from services.company_graph.access import open_graph
from services.company_graph.handbook_source import handbook_section_page

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/actions", tags=["actions"], dependencies=[Depends(current_user)])


@router.get("", response_model=list[ActionOut])
async def list_actions(user: UserAccount = Depends(current_user)):
    return await action_service.list_actions(user)


@router.get("/{code}", response_model=ActionOut)
async def get_action(code: str, user: UserAccount = Depends(current_user)):
    try:
        return await action_service.get_action(code, user)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


async def _action_policy_update(code: str, section_id: str, user: UserAccount) -> dict:
    try:
        action = await action_service.get_action(code, user)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    update = next((item for item in action.policy_updates or [] if item.get("section_id") == section_id), None)
    if update is None:
        raise HTTPException(status_code=404, detail="This policy section is not linked to the action.")
    return update


async def _action_and_obligations(code: str, user: UserAccount):
    try:
        action = await action_service.get_action(code, user)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    obligation_codes = set(action.obligation_codes)
    obligations = await obligation_repository.list_for_circular(action.circular.id)
    return action, [item for item in obligations if item.code in obligation_codes]


async def _action_regulation_source(code: str, user: UserAccount):
    try:
        action = await action_service.get_action(code, user)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    circular = await circular_repository.get(action.circular.id)
    if circular is None:
        raise HTTPException(status_code=404, detail=f"Circular {action.circular.id} not found")
    return circular


def _clause_page(clauses, clause_ref: str) -> int | None:
    match = max(
        (
            clause for clause in clauses
            if clause_ref == clause.ref
            or clause_ref.startswith(clause.ref + "(")
            or clause_ref.startswith(clause.ref + ".")
        ),
        key=lambda clause: len(clause.ref),
        default=None,
    )
    return match.page_start if match else None


@router.get("/{code}/obligations", response_model=list[ActionObligationOut])
async def list_action_obligations(code: str, user: UserAccount = Depends(current_user)):
    action, obligations = await _action_and_obligations(code, user)
    clauses = await circular_repository.list_clauses(action.circular.id)
    return [
        ActionObligationOut.model_validate(obligation).model_copy(
            update={"source_page": _clause_page(clauses, obligation.clause_ref)}
        )
        for obligation in obligations
    ]


@router.get("/{code}/regulation-source/document")
async def view_action_regulation_source(
    code: str,
    user: UserAccount = Depends(current_user),
):
    circular = await _action_regulation_source(code, user)
    path = Path(circular.file_path).resolve()
    if not path.is_relative_to(settings.uploads_dir.resolve()) or not path.is_file():
        logger.warning("Source PDF for circular %s is missing or outside the uploads folder", circular.id)
        raise HTTPException(status_code=404, detail="The original PDF for this regulation is no longer stored")
    return FileResponse(path, media_type="application/pdf", filename=circular.file_name, content_disposition_type="inline")


@router.get("/{code}/policy-sections/{section_id}", response_model=PolicySectionContextOut)
async def get_policy_section_context(
    code: str,
    section_id: str,
    user: UserAccount = Depends(current_user),
):
    update = await _action_policy_update(code, section_id, user)
    try:
        async with open_graph() as graph:
            nodes = await graph.load_seeds([("PolicySection", section_id, 0.0, "action owner handbook view")])
    except ServiceUnavailable as error:
        logger.warning("Handbook section lookup could not reach Neo4j: %s", error)
        raise HTTPException(status_code=503, detail="The active policy graph is not reachable right now.") from error
    except Neo4jError as error:
        logger.error("Handbook section lookup failed in Neo4j: %s", error.message)
        raise HTTPException(status_code=502, detail="The active policy graph could not load this section.") from error

    section = nodes.get(("PolicySection", section_id))
    if section is None:
        raise HTTPException(status_code=404, detail="This section is no longer present in the active policy graph.")

    document_path = settings.handbook_pdf_path.resolve()
    document_available = document_path.is_relative_to(settings.documents_dir.resolve()) and document_path.is_file()
    properties = section.snapshot
    page = handbook_section_page(
        document_path,
        properties.get("section_no") or update.get("section_no"),
        properties.get("title"),
    ) if document_available else None
    return PolicySectionContextOut(
        section_id=section_id,
        title=properties.get("title") or update.get("title"),
        breadcrumb=properties.get("breadcrumb") or update.get("title"),
        text=properties.get("text") or "",
        page=page,
        source_available=document_available,
    )


@router.get("/{code}/policy-sections/{section_id}/source")
async def view_policy_section_source(
    code: str,
    section_id: str,
    user: UserAccount = Depends(current_user),
):
    await _action_policy_update(code, section_id, user)
    document_path = settings.handbook_pdf_path.resolve()
    if not document_path.is_relative_to(settings.documents_dir.resolve()) or not document_path.is_file():
        raise HTTPException(status_code=404, detail="The original company handbook PDF is not available.")
    return FileResponse(
        document_path,
        media_type="application/pdf",
        filename=settings.handbook_pdf_name,
        content_disposition_type="inline",
    )


@router.patch("/{code}", response_model=ActionOut)
async def update_action(code: str, update: ActionUpdateIn, user: UserAccount = Depends(current_user)):
    try:
        updated = await action_service.update(code, update, user)
        logger.info(
            "User %s updated action %s: %s", user.id, code, ", ".join(sorted(update.model_dump(exclude_unset=True)))
        )
        return updated
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidActionUpdateError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/{code}/submission", response_model=ActionOut)
async def submit_action(
    code: str,
    submission: ActionSubmissionIn,
    user: UserAccount = Depends(require_roles(UserRole.ACTION_OWNER)),
):
    try:
        return await action_service.submit_for_verification(code, submission, user)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidActionUpdateError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/{code}/verification", response_model=ActionOut)
async def verify_action(
    code: str,
    verification: ActionVerificationIn,
    officer: UserAccount = Depends(require_roles(UserRole.COMPLIANCE_OFFICER)),
):
    try:
        return await action_service.verify_submission(code, verification, officer)
    except ActionNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ActionVerificationConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except InvalidActionUpdateError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
