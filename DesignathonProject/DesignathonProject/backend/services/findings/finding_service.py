"""Findings are AI gap assessments awaiting or holding a compliance officer's sign-off.

Sign-off rules:
- only pending findings can be decided or edited; a decision is final until the circular is re-analysed;
- rejecting requires a comment;
- approving makes the action items that close the finding approved (they become assigned work);
- rejecting cancels an action item once every finding it closes has been rejected.
Every decision and edit is written to the audit trail.
"""

from datetime import datetime, timezone

from database.models import ActionItem, ActionStatus, Circular, GapAssessment, ReviewStatus
from repositories import action_plan_repository, audit_repository, gap_repository
from repositories.gap_repository import ObligationGap
from schemas.action_plan_api import ActionItemOut
from schemas.finding_api import CircularBriefOut, FindingOut, FindingReviewIn
from services.gap_analysis.report import to_obligation_gap_out


class FindingNotFoundError(LookupError):
    pass


class FindingConflictError(RuntimeError):
    pass


class InvalidReviewError(ValueError):
    pass


def finding_target(gap: ObligationGap) -> str:
    return f"{gap.obligation.code} · {gap.obligation.topic}"


def _linked(items: list[ActionItem], code: str) -> list[ActionItem]:
    return [item for item in items if code in item.obligation_codes]


async def _sync_action_text(items: list[ActionItem], action_text: str | None) -> None:
    if action_text is None:
        return
    for item in items:
        if item.description != action_text:
            item.description = action_text
            await item.save(update_fields=["description", "updated_at"])


def _finding_out(gap: ObligationGap, circular: Circular, items: list[ActionItem]) -> FindingOut:
    return FindingOut(
        **to_obligation_gap_out(gap).model_dump(),
        circular=CircularBriefOut.model_validate(circular),
        actions=[ActionItemOut.model_validate(item) for item in _linked(items, gap.obligation.code)],
    )


async def list_findings(review_status: ReviewStatus | None = None) -> list[FindingOut]:
    gaps = await gap_repository.list_assessed(review_status)
    circular_ids = sorted({gap.obligation.circular_id for gap in gaps})
    circulars = {circular.id: circular for circular in await Circular.filter(id__in=circular_ids)}
    items = await action_plan_repository.items_by_circular(circular_ids)
    return [
        _finding_out(gap, circulars[gap.obligation.circular_id], items.get(gap.obligation.circular_id, []))
        for gap in gaps
    ]


async def get_finding(obligation_id: int) -> FindingOut:
    gap = await gap_repository.get_assessed(obligation_id)
    if gap is None:
        raise FindingNotFoundError(f"Obligation {obligation_id} has no gap assessment")
    circular = await Circular.get(id=gap.obligation.circular_id)
    items = await action_plan_repository.items_by_circular([circular.id])
    return _finding_out(gap, circular, items.get(circular.id, []))


def _apply_edits(assessment: GapAssessment, review: FindingReviewIn) -> list[str]:
    edited = []
    if review.draft_text is not None and review.draft_text != (assessment.draft_text or ""):
        assessment.draft_text = review.draft_text
        edited.append("policy wording")
    if review.action_text is not None and review.action_text != (assessment.action_text or ""):
        assessment.action_text = review.action_text
        edited.append("remediation action")
    return edited


async def _approve_items(items: list[ActionItem]) -> None:
    for item in items:
        if item.status != ActionStatus.CANCELLED and item.review_status != ReviewStatus.APPROVED:
            item.review_status = ReviewStatus.APPROVED
            await item.save(update_fields=["review_status", "updated_at"])


async def _cancel_fully_rejected(items: list[ActionItem]) -> list[str]:
    cancelled = []
    for item in items:
        assessments = await gap_repository.assessments_by_code(item.obligation_codes)
        if assessments and all(a.review_status == ReviewStatus.REJECTED for a in assessments.values()):
            item.status = ActionStatus.CANCELLED
            item.review_status = ReviewStatus.REJECTED
            await item.save(update_fields=["status", "review_status", "updated_at"])
            cancelled.append(item.code)
    return cancelled


async def review(obligation_id: int, review: FindingReviewIn, actor: str) -> FindingOut:
    gap = await gap_repository.get_assessed(obligation_id)
    if gap is None:
        raise FindingNotFoundError(f"Obligation {obligation_id} has no gap assessment")
    assessment, obligation = gap.assessment, gap.obligation
    if assessment.review_status != ReviewStatus.PENDING:
        raise FindingConflictError(
            f"{obligation.code} was already {assessment.review_status.value} by {assessment.reviewed_by or 'a reviewer'}"
        )
    comment = (review.comment or "").strip() or None
    if review.decision == "rejected" and comment is None:
        raise InvalidReviewError("A comment is required to reject a finding")

    edited = _apply_edits(assessment, review)
    items = _linked((await action_plan_repository.items_by_circular([obligation.circular_id])).get(obligation.circular_id, []), obligation.code)
    target = finding_target(gap)
    if "remediation action" in edited:
        await _sync_action_text(items, assessment.action_text)

    if review.decision is None:
        if not edited:
            raise InvalidReviewError("Nothing to save: the edits match the stored finding")
        await assessment.save(update_fields=["draft_text", "action_text", "updated_at"])
        await audit_repository.add(
            actor, "Saved finding edits", target, comment or f"Updated the {' and '.join(edited)}", obligation.circular_id
        )
        return await get_finding(obligation_id)

    approved = review.decision == "approved"
    has_edits = bool(edited or assessment.draft_text or assessment.action_text)
    status = (ReviewStatus.EDITED if has_edits else ReviewStatus.APPROVED) if approved else ReviewStatus.REJECTED
    assessment.review_status = status
    assessment.reviewer_comment = comment
    assessment.reviewed_by = actor
    assessment.reviewed_at = datetime.now(timezone.utc)
    await assessment.save()
    obligation.review_status = status
    await obligation.save(update_fields=["review_status", "updated_at"])

    if approved:
        await _approve_items(items)
        owners = sorted({(item.owner or {}).get("name") or "an unassigned owner" for item in items})
        detail = comment or (
            f"Assigned {', '.join(item.code for item in items)} to {', '.join(owners)}" if items else "Approved without linked actions"
        )
        await audit_repository.add(actor, "Approved finding", target, detail, obligation.circular_id)
    else:
        cancelled = await _cancel_fully_rejected(items)
        detail = comment + (f" (cancelled {', '.join(cancelled)})" if cancelled else "")
        await audit_repository.add(actor, "Rejected finding", target, detail, obligation.circular_id)
    return await get_finding(obligation_id)
