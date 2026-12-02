"""Lists action items across circulars and applies updates from authorised workspace users.

Status moves forward one step at a time: open -> in_progress -> submitted (for verification) -> done. A submitted
action can be sent back to in_progress, and any action that is not done can be cancelled. Owners are looked up
among the responsible owners in the database so the stored owner snapshot stays current. Each change is written
to the audit trail under the name of the signed-in person.

Officers and administrators see every action. Action owners only see approved work assigned to the responsible owner
record matched to their sign-in email, and can move it through work and submission for verification.
"""

from datetime import datetime, timezone

from database.models import ActionItem, ActionStatus, Circular, ReviewStatus, UserAccount, UserRole
from repositories import action_plan_repository, audit_repository, owner_repository
from schemas.action_api import ActionOut, ActionSubmissionIn, ActionUpdateIn, ActionVerificationIn
from schemas.action_plan_api import ActionItemOut
from schemas.finding_api import CircularBriefOut
from services.company_graph.policy_updates import PolicySectionUpdateError, apply_policy_updates

ALLOWED_TRANSITIONS = {
    ActionStatus.OPEN: {ActionStatus.IN_PROGRESS, ActionStatus.CANCELLED},
    ActionStatus.IN_PROGRESS: {ActionStatus.SUBMITTED, ActionStatus.CANCELLED},
    ActionStatus.SUBMITTED: {ActionStatus.DONE, ActionStatus.IN_PROGRESS, ActionStatus.CANCELLED},
    ActionStatus.DONE: set(),
    ActionStatus.CANCELLED: set(),
}


class ActionNotFoundError(LookupError):
    pass


class InvalidActionUpdateError(ValueError):
    pass


class ActionVerificationConflictError(RuntimeError):
    pass


def _action_out(item: ActionItem, circular: Circular) -> ActionOut:
    return ActionOut(**ActionItemOut.model_validate(item).model_dump(), circular=CircularBriefOut.model_validate(circular))


async def list_actions(user: UserAccount | None = None) -> list[ActionOut]:
    items = await action_plan_repository.items_by_circular()
    if user is not None and user.role == UserRole.ACTION_OWNER:
        owner_id = await owner_repository.owner_id_for_email(user.email)
        if owner_id is None:
            return []
        items = {
            circular_id: [
                item for item in group
                if item.owner_id == owner_id and item.review_status in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
            ]
            for circular_id, group in items.items()
        }
        items = {circular_id: group for circular_id, group in items.items() if group}
    circulars = {circular.id: circular for circular in await Circular.filter(id__in=list(items))}
    return [_action_out(item, circulars[circular_id]) for circular_id, group in items.items() for item in group]


async def _find(code: str) -> tuple[ActionItem, int]:
    found = await action_plan_repository.get_item(code)
    if found is None:
        raise ActionNotFoundError(f"Action {code} not found")
    return found


async def get_action(code: str, user: UserAccount | None = None) -> ActionOut:
    item, circular_id = await _find(code)
    circular = await Circular.get(id=circular_id)
    if user is not None and user.role == UserRole.ACTION_OWNER:
        owner_id = await owner_repository.owner_id_for_email(user.email)
        if (
            owner_id is None
            or item.owner_id != owner_id
            or item.review_status not in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
        ):
            raise ActionNotFoundError(f"Action {code} not found")
    return _action_out(item, circular)


def _owner_name(owner: dict | None) -> str:
    return (owner or {}).get("name") or "no owner"


async def update(code: str, update: ActionUpdateIn, user: UserAccount) -> ActionOut:
    item, circular_id = await _find(code)
    circular = await Circular.get(id=circular_id)
    if user.role == UserRole.ACTION_OWNER:
        owner_id = await owner_repository.owner_id_for_email(user.email)
        if (
            owner_id is None
            or item.owner_id != owner_id
            or item.review_status not in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
        ):
            raise ActionNotFoundError(f"Action {code} not found")
        if any(getattr(update, field) is not None for field in ("owner_id", "due_date", "title", "description")):
            raise InvalidActionUpdateError("Action owners may only update action status.")
    if update.owner_id is not None and user.role != UserRole.COMPLIANCE_OFFICER:
        raise InvalidActionUpdateError("Only compliance officers may reassign action owners.")
    if update.status is not None and (
        update.status in (ActionStatus.SUBMITTED, ActionStatus.DONE) or item.status == ActionStatus.SUBMITTED
    ):
        raise InvalidActionUpdateError("Use the action submission or compliance verification workflow to change this status.")
    if item.status in (ActionStatus.DONE, ActionStatus.CANCELLED):
        raise InvalidActionUpdateError(f"{item.code} is {item.status.value} and can no longer be changed")
    actor = user.name
    target = f"{item.code} · {item.title}"
    changes: list[tuple[str, str]] = []

    if update.status is not None and update.status != item.status:
        owner_transitions = {
            ActionStatus.OPEN: {ActionStatus.IN_PROGRESS},
            ActionStatus.IN_PROGRESS: set(),
            ActionStatus.SUBMITTED: set(),
            ActionStatus.DONE: set(),
            ActionStatus.CANCELLED: set(),
        }
        allowed = owner_transitions if user.role == UserRole.ACTION_OWNER else ALLOWED_TRANSITIONS
        if update.status not in allowed[item.status]:
            raise InvalidActionUpdateError(f"{item.code} cannot move from {item.status.value} to {update.status.value}")
        changes.append(("Changed action status", f"{item.status.value} → {update.status.value}"))
        item.status = update.status

    if update.owner_id is not None and update.owner_id != item.owner_id:
        owner = await owner_repository.get_owner(update.owner_id)
        if owner is None:
            raise InvalidActionUpdateError(f"Owner {update.owner_id} is not an active responsible owner")
        changes.append(("Reassigned action owner", f"{_owner_name(item.owner)} → {_owner_name(owner)}"))
        item.owner_id, item.owner = update.owner_id, owner

    if update.due_date is not None and update.due_date != item.due_date:
        changes.append(("Changed target date", f"{item.due_date.isoformat()} → {update.due_date.isoformat()}"))
        item.due_date = update.due_date
        item.due_date_basis = f"Set by {actor}"

    for field_name in ("title", "description"):
        value = getattr(update, field_name)
        if value is not None and value.strip() and value != getattr(item, field_name):
            changes.append(("Edited action", f"Updated the {field_name}"))
            setattr(item, field_name, value)

    if not changes:
        raise InvalidActionUpdateError("Nothing to update")
    await item.save()

    comment = (update.comment or "").strip()
    for action, detail in changes:
        await audit_repository.add(actor, action, target, f"{detail}. {comment}" if comment else detail, circular_id)
    return _action_out(item, circular)


async def submit_for_verification(code: str, submission: ActionSubmissionIn, user: UserAccount) -> ActionOut:
    item, circular_id = await _find(code)
    if user.role != UserRole.ACTION_OWNER:
        raise InvalidActionUpdateError("Only the assigned action owner can submit work for verification.")
    owner_id = await owner_repository.owner_id_for_email(user.email)
    if (
        owner_id is None
        or item.owner_id != owner_id
        or item.review_status not in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
    ):
        raise ActionNotFoundError(f"Action {code} not found")
    if item.status != ActionStatus.IN_PROGRESS:
        raise InvalidActionUpdateError("Start work before submitting it for verification.")

    completion_notes = submission.completion_notes.strip()
    if not completion_notes:
        raise InvalidActionUpdateError("Describe the completed work before submitting it.")

    planned_updates = item.policy_updates or []
    submitted_by_id = {update.section_id: update.proposed_text.strip() for update in submission.policy_updates}
    planned_ids = [update.get("section_id") for update in planned_updates]
    if len(submitted_by_id) != len(submission.policy_updates) or set(submitted_by_id) != set(planned_ids):
        raise InvalidActionUpdateError("Submit a proposed revision for every policy section in this action.")
    if any(not text for text in submitted_by_id.values()):
        raise InvalidActionUpdateError("Proposed policy text cannot be blank.")

    item.completion_notes = completion_notes
    item.submitted_policy_updates = [
        {"section_id": section_id, "proposed_text": submitted_by_id[section_id]}
        for section_id in planned_ids
    ]
    item.status = ActionStatus.SUBMITTED
    await item.save(update_fields=["completion_notes", "submitted_policy_updates", "status", "updated_at"])
    detail = f"Submitted completion notes and {len(planned_ids)} policy section update(s)" if planned_ids else "Submitted completion notes"
    await audit_repository.add(user.name, "Submitted action for verification", f"{item.code} · {item.title}", detail, circular_id)
    return await get_action(code, user)


async def verify_submission(code: str, verification: ActionVerificationIn, user: UserAccount) -> ActionOut:
    item, circular_id = await _find(code)
    if user.role != UserRole.COMPLIANCE_OFFICER:
        raise InvalidActionUpdateError("Only a compliance officer can verify submitted work.")
    if item.status != ActionStatus.SUBMITTED:
        raise InvalidActionUpdateError("Only submitted actions can be verified.")

    comment = (verification.comment or "").strip() or None

    if verification.decision == "approved":
        planned_updates = item.policy_updates or []
        submitted_updates = item.submitted_policy_updates or []
        submitted_by_id = {update["section_id"]: update["proposed_text"] for update in submitted_updates}
        if len(submitted_by_id) != len(submitted_updates) or set(submitted_by_id) != {
            update.get("section_id") for update in planned_updates
        }:
            raise InvalidActionUpdateError("The submitted policy revisions are incomplete; return this action to its owner.")
        to_apply = [
            {
                **update,
                "proposed_text": submitted_by_id[update["section_id"]],
            }
            for update in planned_updates
        ]
        try:
            applied_updates = await apply_policy_updates(to_apply)
        except (PolicySectionUpdateError, LookupError) as error:
            raise ActionVerificationConflictError(str(error)) from error
        applied_by_id = {update["section_id"]: update for update in applied_updates}
        item.policy_updates = [
            {
                **update,
                "current_text": applied_by_id[update["section_id"]]["current_text"],
                "proposed_text": applied_by_id[update["section_id"]]["proposed_text"],
            }
            for update in planned_updates
        ]
        item.status = ActionStatus.DONE
        action = "Verified and closed action"
        detail = f"Approved and applied {len(applied_updates)} policy section update(s)" if applied_updates else "Approved completion"
    else:
        item.status = ActionStatus.IN_PROGRESS
        action = "Returned action to assigned owner"
        detail = f"Returned to {_owner_name(item.owner)} for rework"
        if comment:
            detail = f"{detail}. Compliance feedback: {comment}"

    item.verification_comment = comment
    item.verified_by = user.name
    item.verified_at = datetime.now(timezone.utc)
    update_fields = ["status", "policy_updates", "verification_comment", "verified_by", "verified_at", "updated_at"]
    if verification.decision == "changes_requested":
        update_fields.extend(["owner_id", "owner"])
    await item.save(update_fields=update_fields)
    await audit_repository.add(user.name, action, f"{item.code} · {item.title}", detail, circular_id)
    return await get_action(code, user)
