"""Answers common workflow questions from the current regulation, review and action records."""

import re
from dataclasses import dataclass

from database.models import (
    ActionItem,
    ActionPlan,
    ActionStatus,
    Circular,
    CircularStatus,
    GapAssessment,
    Obligation,
    ReviewStatus,
    UserRole,
)
from repositories import owner_repository
from services.assistant.policy_search import PolicyContext
from services.company_graph.nodes import EvidenceNode
from services.gap_analysis.context import render_evidence


_COUNT_WORDS = ("how many", "count", "number of", "total")
_REVIEW_WORDS = ("review", "pending", "left", "remain", "remaining", "awaiting", "queue")
_ASSIGNMENT_WORDS = ("assigned", "assignment", "responsible", "who owns", "who handles", "owner")
_REGULATION_WORDS = ("regulation", "regulations", "circular", "circulars")
_PRIORITY_WORDS = ("first", "priority", "prioritise", "prioritize", "next")
_PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
_STOP_WORDS = {
    "a", "an", "and", "are", "assigned", "assignment", "be", "by", "circular", "do", "for", "from",
    "have", "how", "i", "in", "is", "it", "me", "many", "my", "of", "on", "or", "regulation",
    "regulations", "the", "this", "to", "who", "with",
}
_ISSUER_ALIASES = {
    "rbi": {"rbi", "reserve", "bank", "india"},
    "sebi": {"sebi", "securities", "exchange", "board", "india"},
}


@dataclass
class WorkspaceContext:
    context: PolicyContext
    sources: list[dict]
    rendered: str


def classify_workspace_question(question: str) -> str | None:
    text = question.casefold()
    asks_what_to_do_first = any(word in text for word in _PRIORITY_WORDS)
    if asks_what_to_do_first and (
        "obligation" in text or "action" in text or "task" in text or "complete" in text or "finish" in text
    ):
        return "obligation_priority"
    if "obligation" in text and any(word in text for word in _ASSIGNMENT_WORDS):
        return "obligation_assignments"
    asks_assignment = any(word in text for word in _ASSIGNMENT_WORDS)
    if asks_assignment and (any(word in text for word in _REGULATION_WORDS) or "sebi" in text or "rbi" in text):
        return "regulation_assignments"
    if "obligation" in text and any(word in text for word in _REVIEW_WORDS):
        return "pending_obligations"
    asks_count = any(word in text for word in _COUNT_WORDS)
    if asks_count and any(word in text for word in _REGULATION_WORDS):
        return "regulation_count"
    asks_which_regulations = any(
        phrase in text for phrase in (
            "what regulation", "what regulations", "which regulation", "which regulations",
            "my regulation", "my regulations", "regulation do i have", "regulations do i have",
        )
    )
    if asks_which_regulations:
        return "regulation_count"
    return None


def _workspace_context(records: list[tuple[str, str, dict]]) -> WorkspaceContext:
    nodes = [
        EvidenceNode(label="Workspace", id=node_id, title=title, snapshot=snapshot, method="live_workspace")
        for node_id, title, snapshot in records
    ]
    return WorkspaceContext(PolicyContext(nodes), [
        {
            "label": node.label,
            "id": node.id,
            "title": node.title,
            "score": None,
            "method": node.method,
        }
        for node in nodes
    ], render_evidence(nodes))


def workspace_citations(context: PolicyContext) -> list[dict]:
    return [
        {
            "node_id": node.id,
            "node_label": node.label,
            "title": node.title,
            "quote": node.snapshot["fact"],
        }
        for node in context.nodes
        if isinstance(node.snapshot.get("fact"), str)
    ][:8]


def _circular_title(circular: Circular) -> str:
    return " - ".join(value for value in (circular.issuer, circular.circular_no or circular.file_name) if value)


async def _pending_obligations() -> WorkspaceContext:
    assessments = await GapAssessment.filter(review_status=ReviewStatus.PENDING).values_list("obligation_id", flat=True)
    obligations = await Obligation.filter(
        id__in=assessments,
    ).filter(applicable=True)
    # Unknown applicability is included in the review queue, matching the Review Queue endpoint.
    unknown = await Obligation.filter(id__in=assessments, applicable__isnull=True)
    obligations.extend(unknown)
    circular_ids = sorted({item.circular_id for item in obligations})
    circulars = {item.id: item for item in await Circular.filter(id__in=circular_ids)}
    grouped: dict[int, int] = {}
    for obligation in obligations:
        grouped[obligation.circular_id] = grouped.get(obligation.circular_id, 0) + 1

    records = []
    for circular_id, count in sorted(grouped.items()):
        circular = circulars.get(circular_id)
        if circular is None:
            continue
        title = _circular_title(circular) or f"Regulation {circular_id}"
        noun = "obligation" if count == 1 else "obligations"
        verb = "is" if count == 1 else "are"
        records.append((f"circular:{circular_id}", title, {
            "regulation": title,
            "applicable_obligations_pending_review": count,
            "fact": f"{count} applicable {noun} {verb} awaiting Compliance review.",
        }))
    total = sum(grouped.values())
    if not total:
        return _workspace_context([(
            "workspace:pending-obligations",
            "Live review queue",
            {
                "applicable_obligations_pending_review": 0,
                "fact": "No applicable obligations are awaiting Compliance review.",
            },
        )])
    noun = "obligation" if total == 1 else "obligations"
    verb = "is" if total == 1 else "are"
    return _workspace_context([
        (
            "workspace:pending-obligations",
            "Live review queue",
            {
                "total_applicable_obligations_pending_review": total,
                "fact": f"{total} applicable {noun} {verb} awaiting Compliance review.",
            },
        ),
        *records,
    ])


async def _actions_by_circular(email: str | None, role: UserRole) -> dict[int, list[ActionItem]]:
    items = await ActionItem.all().order_by("plan_id", "position")
    plans = {
        plan_id: circular_id
        for plan_id, circular_id in await ActionPlan.all().values_list("id", "circular_id")
    }
    if role == UserRole.ACTION_OWNER and email:
        owner_id = await owner_repository.owner_id_for_email(email)
        if owner_id is None:
            return {}
        items = [
            item for item in items
            if item.owner_id == owner_id and item.review_status in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
        ]
    grouped: dict[int, list[ActionItem]] = {}
    for item in items:
        circular_id = plans.get(item.plan_id)
        if circular_id is not None:
            grouped.setdefault(circular_id, []).append(item)
    return grouped


async def _regulation_count(email: str | None, role: UserRole) -> WorkspaceContext:
    circulars = await Circular.all().order_by("-created_at")
    if role == UserRole.ACTION_OWNER:
        actions = await _actions_by_circular(email, role)
        selected = [item for item in circulars if item.id in actions]
        scope = "with actions assigned to you"
    else:
        selected = circulars
        actions = {}
        scope = "in the workspace"

    if not selected:
        return _workspace_context([(
            "workspace:regulation-count",
            "Live regulation register",
            {
                "regulation_count": 0,
                "scope": scope,
                "fact": f"There are no regulations {scope}.",
            },
        )])

    status_counts: dict[str, int] = {}
    for circular in selected:
        status_counts[circular.status.value] = status_counts.get(circular.status.value, 0) + 1
    status_labels = {
        CircularStatus.ANALYSED.value: "analysed",
        CircularStatus.PLANNED.value: "action plan drafted",
        CircularStatus.FAILED.value: "failed processing",
    }
    breakdown = ", ".join(
        f"{count} {status_labels.get(status, status.replace('_', ' '))}"
        for status, count in sorted(status_counts.items())
    )
    records = [
        (
            f"circular:{circular.id}",
            _circular_title(circular) or f"Regulation {circular.id}",
            {
                "status": circular.status.value.replace("_", " "),
                "fact": (
                    f"{_circular_title(circular) or f'Regulation {circular.id}'} is in the workspace "
                    f"with status {circular.status.value.replace('_', ' ')}."
                ),
            },
        )
        for circular in selected
    ]
    return _workspace_context([
        (
            "workspace:regulation-count",
            "Live regulation register",
            {
                "regulation_count": len(selected),
                "scope": scope,
                "status_breakdown": breakdown,
                "fact": f"There are {len(selected)} regulations {scope}. Status breakdown: {breakdown}.",
            },
        ),
        *records,
    ])


def _question_terms(question: str) -> set[str]:
    return {
        word for word in re.findall(r"[a-z0-9]+", question.casefold())
        if word not in _STOP_WORDS and len(word) > 1
    }


def _matching_circulars(question: str, circulars: list[Circular]) -> list[Circular]:
    question_text = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    terms = _question_terms(question)
    exact_matches = []
    for circular in circulars:
        for value in (circular.circular_no, circular.file_name):
            normalized = " ".join(re.findall(r"[a-z0-9]+", (value or "").casefold()))
            if normalized and normalized in question_text:
                exact_matches.append(circular)
                break
    if exact_matches:
        return exact_matches

    issuer_matches = []
    for circular in circulars:
        issuer_terms = set(re.findall(r"[a-z0-9]+", (circular.issuer or "").casefold()))
        aliases = set()
        for alias, alias_terms in _ISSUER_ALIASES.items():
            if alias in terms and issuer_terms.intersection(alias_terms):
                aliases.update(alias_terms)
        if issuer_terms.intersection(terms) or aliases.intersection(issuer_terms):
            issuer_matches.append(circular)
    if issuer_matches:
        return issuer_matches

    scored: list[tuple[float, Circular]] = []
    for circular in circulars:
        best = 0.0
        for value in (circular.circular_no, circular.issuer, circular.subject, circular.file_name):
            value_terms = set(re.findall(r"[a-z0-9]+", (value or "").casefold())) - _STOP_WORDS
            if value_terms and terms:
                best = max(best, len(terms & value_terms) / len(value_terms))
        if best >= 0.5:
            scored.append((best, circular))
    if not scored:
        return []
    highest = max(score for score, _ in scored)
    return [circular for score, circular in scored if score == highest]


async def _regulation_assignments(question: str, email: str | None, role: UserRole) -> WorkspaceContext:
    circulars = await Circular.all().order_by("-created_at")
    matches = _matching_circulars(question, circulars)
    if not matches:
        return _workspace_context([(
            "workspace:regulation-lookup",
            "Regulation lookup",
            {
                "match_found": False,
                "searched_fields": ["issuer", "circular number", "subject", "file name"],
                "fact": "No regulation record matched the regulation details in the question.",
            },
        )])

    by_circular = await _actions_by_circular(email, role)
    records = []
    for circular in matches:
        title = _circular_title(circular) or f"Regulation {circular.id}"
        items = by_circular.get(circular.id, [])
        if not items:
            records.append((
                f"circular:{circular.id}",
                title,
                {
                    "regulation": title,
                    "action_assignment_count": 0,
                    "scope": "actions assigned to this user" if role == UserRole.ACTION_OWNER else "all recorded actions",
                    "fact": (
                        f"No actions are assigned to this user for {title}."
                        if role == UserRole.ACTION_OWNER
                        else f"No action assignments are recorded for {title}."
                    ),
                },
            ))
            continue
        for item in items:
            owner = (item.owner or {}).get("name") or "Owner not assigned"
            status = item.status.value.replace("_", " ")
            review = item.review_status.value
            records.append((
                f"action:{item.code}",
                title,
                {
                    "regulation": title,
                    "action_code": item.code,
                    "action_title": item.title,
                    "assigned_to": owner,
                    "action_status": status,
                    "assignment_review_status": review,
                    "fact": f"{item.code} is assigned to {owner}; status: {status}.",
                },
            ))
    return _workspace_context(records)


def _assignment_target_name(question: str, owner_names: set[str]) -> str | None:
    normalized_question = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    for name in sorted(owner_names, key=len, reverse=True):
        normalized_name = " ".join(re.findall(r"[a-z0-9]+", name.casefold()))
        if normalized_name and normalized_name in normalized_question:
            return name

    match = re.search(r"\b(?:assigned to|owned by|for)\s+(.+)$", question, re.IGNORECASE)
    if not match:
        return None
    target = re.split(r"\b(?:under|in|on)\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0]
    return target.strip(" .?!") or None


async def _obligation_assignments(
    question: str, email: str | None, role: UserRole
) -> WorkspaceContext:
    by_circular = await _actions_by_circular(email, role)
    assigned_actions = [
        (circular_id, item)
        for circular_id, items in by_circular.items()
        for item in items
    ]
    owner_names = {
        owner_name
        for _, item in assigned_actions
        if (owner_name := (item.owner or {}).get("name"))
    }
    target_name = _assignment_target_name(question, owner_names)
    if target_name is None:
        return _workspace_context([(
            "workspace:obligation-assignments",
            "Obligation assignment lookup",
            {
                "fact": "The person assigned to the obligations could not be identified from the question.",
            },
        )])

    matching_actions = [
        (circular_id, item)
        for circular_id, item in assigned_actions
        if ((item.owner or {}).get("name") or "").casefold() == target_name.casefold()
    ]
    if not matching_actions:
        return _workspace_context([(
            "workspace:obligation-assignments",
            "Obligation assignments",
            {
                "person": target_name,
                "obligation_count": 0,
                "fact": f"No assigned actions were found for {target_name} in the available workspace records.",
            },
        )])

    obligation_codes = sorted({
        code
        for _, action in matching_actions
        for code in (action.obligation_codes or [])
    })
    obligations = await Obligation.filter(code__in=obligation_codes)
    obligations_by_code = {item.code: item for item in obligations}
    circular_ids = sorted({circular_id for circular_id, _ in matching_actions})
    circulars = {item.id: item for item in await Circular.filter(id__in=circular_ids)}
    records = []
    for circular_id, action in matching_actions:
        circular = circulars.get(circular_id)
        regulation = _circular_title(circular) if circular else f"Regulation {circular_id}"
        action_status = action.status.value.replace("_", " ")
        for code in action.obligation_codes or []:
            obligation = obligations_by_code.get(code)
            if obligation is None:
                continue
            text = " ".join((obligation.text or "").split())[:400]
            records.append((
                f"obligation:{obligation.code}:action:{action.code}",
                regulation,
                {
                    "obligation_code": obligation.code,
                    "obligation_text": text,
                    "assigned_to": target_name,
                    "regulation": regulation,
                    "action_code": action.code,
                    "action_title": action.title,
                    "action_status": action_status,
                    "fact": (
                        f"{obligation.code} is assigned to {target_name} through action {action.code} "
                        f"for {regulation}; action status: {action_status}. "
                        f"Obligation: {text or 'No obligation text is available.'}"
                    ),
                },
            ))

    if records:
        count = len(records)
        noun = "obligation" if count == 1 else "obligations"
        verb = "is" if count == 1 else "are"
        fact = f"{count} {noun} {verb} assigned to {target_name} across {len(matching_actions)} actions."
    else:
        fact = (
            f"No linked obligation records were found for {target_name}, "
            f"although {len(matching_actions)} assigned actions are recorded."
        )
    return _workspace_context([
        (
            "workspace:obligation-assignments",
            f"Obligations assigned to {target_name}",
            {
                "person": target_name,
                "action_count": len(matching_actions),
                "obligation_count": len(records),
                "fact": fact,
            },
        ),
        *records,
    ])


async def _prioritized_obligations(email: str | None, role: UserRole) -> WorkspaceContext:
    by_circular = await _actions_by_circular(email, role)
    active = [
        item
        for items in by_circular.values()
        for item in items
        if item.status in (ActionStatus.OPEN, ActionStatus.IN_PROGRESS)
        and item.review_status in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
    ]
    submitted = [
        item
        for items in by_circular.values()
        for item in items
        if item.status == ActionStatus.SUBMITTED
        and item.review_status in (ReviewStatus.APPROVED, ReviewStatus.EDITED)
    ]
    if not active:
        if submitted:
            return _workspace_context([
                (
                    f"action:{item.code}",
                    item.title,
                    {
                        "action_code": item.code,
                        "action_status": "submitted",
                        "verification_status": "awaiting Compliance verification",
                        "fact": f"{item.code} is awaiting Compliance verification.",
                    },
                )
                for item in submitted[:5]
            ] + [(
                "workspace:action-priority",
                "Action workload",
                {
                    "open_or_in_progress_action_count": 0,
                    "submitted_action_count": len(submitted),
                    "fact": f"0 actions await completion; {len(submitted)} are awaiting Compliance verification.",
                },
            )])
        return _workspace_context([(
            "workspace:action-priority",
            "Action workload",
            {
                "open_or_in_progress_action_count": 0,
                "submitted_action_count": 0,
                "fact": "There are no approved unfinished actions available to prioritize.",
            },
        )])

    circular_id_by_action = {
        item.id: circular_id
        for circular_id, items in by_circular.items()
        for item in items
    }
    codes = sorted({code for item in active for code in (item.obligation_codes or [])})
    obligations = await Obligation.filter(code__in=codes)
    obligations_by_code = {item.code: item for item in obligations}
    circular_ids = sorted({circular_id_by_action[item.id] for item in active})
    circulars = {item.id: item for item in await Circular.filter(id__in=circular_ids)}
    rows = []
    for action in active:
        for code in action.obligation_codes or []:
            obligation = obligations_by_code.get(code)
            if obligation is not None:
                rows.append((action, obligation, circulars.get(circular_id_by_action[action.id])))
    rows.sort(key=lambda row: (
        _PRIORITY_ORDER.get((row[0].priority or "").casefold(), len(_PRIORITY_ORDER)),
        row[0].due_date,
        row[1].position,
        row[1].code,
    ))
    if not rows:
        return _workspace_context([(
            "workspace:action-priority",
            "Action workload",
            {
                "open_or_in_progress_action_count": len(active),
                "linked_obligation_count": 0,
                "fact": "There are unfinished actions, but no linked obligation records.",
            },
        )])

    visible = rows[:5]
    records = [(
        "workspace:action-priority",
        "Action workload",
        {
            "prioritization_order": "action priority (Critical, High, Medium, Low), then earliest due date",
            "outstanding_obligation_count": len(rows),
            "showing": len(visible),
            "fact": (
                "The outstanding obligations are ordered by action priority "
                "(Critical, High, Medium, Low), then earliest due date."
            ),
        },
    )]
    for index, (action, obligation, circular) in enumerate(visible, start=1):
        regulation = _circular_title(circular) if circular else "Regulation"
        owner = (action.owner or {}).get("name") or "Owner not assigned"
        priority = (action.priority or "unrated").capitalize()
        due = action.due_date.isoformat()
        status = action.status.value.replace("_", " ")
        records.append((
            f"obligation:{obligation.code}",
            regulation,
            {
                "rank": index,
                "obligation_code": obligation.code,
                "obligation_text": " ".join((obligation.text or "").split())[:500],
                "regulation": regulation,
                "action_code": action.code,
                "action_title": action.title,
                "priority": priority,
                "due_date": due,
                "assigned_to": owner,
                "action_status": status,
                "fact": (
                    f"Rank {index}: {obligation.code}; {priority} priority; due {due}; "
                    f"assigned to {owner}; status {status}."
                ),
            },
        ))
    return _workspace_context(records)


async def answer_workspace_question(
    question: str, role: UserRole, email: str | None
) -> WorkspaceContext | None:
    intent = classify_workspace_question(question)
    if intent == "obligation_priority":
        return await _prioritized_obligations(email, role)
    if intent == "pending_obligations":
        if role == UserRole.ACTION_OWNER:
            actions = await _actions_by_circular(email, role)
            pending = [item for items in actions.values() for item in items if item.status == ActionStatus.SUBMITTED]
            records = [
                (
                    f"action:{item.code}",
                    item.title,
                    {
                        "action_code": item.code,
                        "action_status": "submitted",
                        "verification_status": "awaiting Compliance verification",
                    },
                )
                for item in pending
            ]
            return _workspace_context([
                (
                    "workspace:verification-queue",
                    "Your assigned actions",
                    {
                        "submitted_actions_awaiting_verification": len(pending),
                        "fact": f"{len(pending)} of your assigned actions are awaiting Compliance verification.",
                    },
                ),
                *records,
            ])
        return await _pending_obligations()
    if intent == "regulation_count":
        return await _regulation_count(email, role)
    if intent == "regulation_assignments":
        return await _regulation_assignments(question, email, role)
    if intent == "obligation_assignments":
        return await _obligation_assignments(question, email, role)
    return None
