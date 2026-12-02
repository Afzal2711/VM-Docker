"""Drafts the action plan for a circular's open gaps and validates it against the gap-analysis evidence.

Open gaps are verdicts other than `covered` on obligations that apply to the organisation (or whose
applicability is unknown). One LLM call drafts the whole plan so related gaps can share an action. The draft is
validated: every action must close at least one open gap, ids must come from the retrieved evidence of the gaps it
closes, every action must name an owner from the directory, and every open gap must be closed by some action.
Problems are sent back once for a corrected plan; any gap still left uncovered gets an action built from its own
recommended actions.

The owner directory is every active responsible owner in the database, annotated with what each one owns in the
gaps' evidence. Actions still without a valid owner after the correction go to the owner-assignment agent, so
every action is assigned.

Drafted policy updates are kept only for sections in the evidence of the gaps the action closes, and are stored
next to the section text they were drafted from, so the reviewer sees the current and proposed wording together.
"""

import logging
from dataclasses import dataclass, field
from datetime import date

from database.models import Circular, Coverage
from prompts.action_plan import SYSTEM_INSTRUCTION, build_action_plan_prompt
from prompts.gap_assessment import render_obligation
from repositories.gap_repository import ObligationGap
from schemas.action_plan import ActionItemDraft, ActionPlanDraft
from services.action_plans.owner_assigner import OwnerAssigner, OwnerTask, render_directory
from services.action_plans.scheduler import due_date
from services.text_match import normalise
from utils.llm import GeminiLLM, LLMError

logger = logging.getLogger(__name__)

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
LINKED_SECTIONS_SHOWN = 3
LINKED_CONTROLS_SHOWN = 2
ID_FIELDS = (("section_ids", "PolicySection"), ("control_ids", "Control"), ("system_ids", "System"))


@dataclass
class PlannedItem:
    title: str
    description: str
    action_type: str
    priority: str
    owner_id: str | None
    owner: dict | None
    obligation_codes: list[str]
    section_ids: list[str]
    control_ids: list[str]
    system_ids: list[str]
    acceptance_criteria: list[str]
    compliance_deadline: date | None
    due_date: date
    due_date_basis: str
    source: str
    policy_updates: list[dict] = field(default_factory=list)
    validation_notes: list[str] = field(default_factory=list)


@dataclass
class DraftedPlan:
    summary: str
    open_gap_codes: list[str]
    items: list[PlannedItem]
    validation_notes: list[str]


def open_gaps(gaps: list[ObligationGap]) -> list[ObligationGap]:
    return [
        gap for gap in gaps
        if gap.assessment is not None
        and gap.assessment.coverage != Coverage.COVERED
        and gap.obligation.applicable is not False
    ]


def _parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def owned_by_index(gaps: list[ObligationGap]) -> dict[str, list[str]]:
    """Node id -> ids of its owners, from the OWNED_BY edges in the gaps' evidence.

    Sections inherit the owners of the policy (or parent section) they belong to.
    """
    owned_by: dict[str, list[str]] = {}
    parents: dict[str, str] = {}
    for gap in gaps:
        for match in gap.matches:
            for edge in match.relationships:
                if edge["type"] == "OWNED_BY" and edge["to"] not in owned_by.setdefault(edge["from"], []):
                    owned_by[edge["from"]].append(edge["to"])
                elif edge["type"] in ("HAS_SECTION", "HAS_SUBSECTION"):
                    parents.setdefault(edge["to"], edge["from"])
    for node_id in parents:
        parent, seen = parents.get(node_id), {node_id}
        while parent and not owned_by.get(node_id) and parent not in seen:
            owned_by[node_id] = list(owned_by.get(parent, []))
            seen.add(parent)
            parent = parents.get(parent)
    return owned_by


def assignable_owners(gaps: list[ObligationGap], directory: list[dict]) -> dict[str, dict]:
    """The assignable owners: the database directory, or the evidence's Owner nodes when the directory is empty."""
    owners = {owner["id"]: owner for owner in directory}
    if not owners:
        owners = {m.node_id: m.snapshot for gap in gaps for m in gap.matches if m.node_label == "Owner"}
    owns: dict[str, set[str]] = {}
    for node_id, owner_ids in owned_by_index(gaps).items():
        for owner_id in owner_ids:
            owns.setdefault(owner_id, set()).add(node_id)
    return {owner_id: {**owner, "owns": sorted(owns.get(owner_id, set()))} for owner_id, owner in owners.items()}


def owner_snapshot(owners: dict[str, dict], owner_id: str | None) -> dict | None:
    owner = owners.get(owner_id)
    return {key: value for key, value in owner.items() if key != "owns"} if owner else None


def linked_owners(gaps: list[ObligationGap], node_ids: list[str], owned_by: dict[str, list[str]]) -> list[str]:
    """Owners named by the gap assessments, then the owners of the nodes the action changes, then of any evidence."""
    linked = [owner_id for gap in gaps for owner_id in gap.assessment.owner_ids]
    linked += [owner_id for node_id in node_ids for owner_id in owned_by.get(node_id, [])]
    for gap in gaps:
        cited = set(gap.assessment.section_ids) | set(gap.assessment.control_ids) | set(gap.assessment.system_ids)
        linked += [owner_id for node_id in cited for owner_id in owned_by.get(node_id, [])]
    return list(dict.fromkeys(linked))


def _linked_matches(gap: ObligationGap) -> list:
    assessment = gap.assessment
    cited = set(assessment.section_ids) | set(assessment.control_ids) | set(assessment.system_ids)
    sections = [m for m in gap.matches if m.node_label == "PolicySection"]
    controls = [m for m in gap.matches if m.node_label == "Control"]
    shown = [m for m in gap.matches if m.node_id in cited]
    shown += [m for m in sections[:LINKED_SECTIONS_SHOWN] + controls[:LINKED_CONTROLS_SHOWN] if m not in shown]
    return shown


def _describe_match(match) -> str:
    snapshot = match.snapshot
    if match.node_label == "Control":
        return (f"Control {match.node_id}: {snapshot.get('name')} (status {snapshot.get('status')}, "
                f"last tested {snapshot.get('last_tested')}, frequency {snapshot.get('frequency')})")
    if match.node_label == "PolicySection" and snapshot.get("text"):
        return f"PolicySection {match.node_id}: {match.title}\n  Current text: {snapshot['text']}"
    return f"{match.node_label} {match.node_id}: {match.title}"


def _render_gap(gap: ObligationGap) -> str:
    obligation, assessment = gap.obligation, gap.assessment
    lines = [
        f"GAP {obligation.code} ({assessment.coverage.value}, severity {assessment.severity or 'unrated'})",
        render_obligation(
            obligation.code, obligation.clause_ref, obligation.text, obligation.citation, obligation.obligated_entity,
            obligation.timeframes, obligation.conditions, obligation.applicable,
        ),
        f"Assessment: {assessment.rationale}",
        "Missing requirements:\n" + "\n".join(f"- {item}" for item in assessment.missing_requirements or ["(none listed)"]),
        "Suggested actions:\n" + "\n".join(f"- {item}" for item in assessment.recommended_actions or ["(none listed)"]),
        "Linked evidence:\n" + "\n".join(f"- {_describe_match(match)}" for match in _linked_matches(gap)),
    ]
    if assessment.owner_ids:
        lines.append("Owners named in the assessment: " + ", ".join(assessment.owner_ids))
    return "\n".join(lines)


def _policy_updates(draft: ActionItemDraft, sections: dict, notes: list[str]) -> list[dict]:
    updates: list[dict] = []
    for update in draft.policy_updates:
        section = sections.get(update.section_id.strip())
        if section is None:
            notes.append(f"Dropped the policy update for {update.section_id}: not in the gaps' evidence")
            continue
        current = section.snapshot.get("text") or ""
        if normalise(update.proposed_text) == normalise(current):
            notes.append(f"Dropped the policy update for {section.node_id}: the proposed text is unchanged")
            continue
        updates.append({
            "section_id": section.node_id,
            "policy_id": section.snapshot.get("policy_id"),
            "section_no": section.snapshot.get("section_no"),
            "title": section.title,
            "current_text": current,
            "proposed_text": update.proposed_text,
            "change_note": update.change_note,
        })
    return updates


class ActionPlanner:
    def __init__(self, llm: GeminiLLM, buffer_days: int):
        self.llm = llm
        self.buffer_days = buffer_days
        self.owner_assigner = OwnerAssigner(llm)

    async def draft(
        self,
        circular: Circular,
        circular_summary: str,
        gaps: list[ObligationGap],
        today: date,
        owner_directory: list[dict],
    ) -> DraftedPlan:
        targets = open_gaps(gaps)
        codes = [gap.obligation.code for gap in targets]
        if not targets:
            return DraftedPlan("No open gaps: every applicable obligation is covered, so no actions are required.", [], [], [])

        by_code = {gap.obligation.code: gap for gap in targets}
        owners = assignable_owners(targets, owner_directory)
        rendered = [_render_gap(gap) for gap in targets]
        notes: list[str] = []

        draft: ActionPlanDraft | None = None
        errors: list[str] | None = None
        for _ in range(2):
            try:
                candidate = await self.llm.generate_json(
                    build_action_plan_prompt(circular_summary, rendered, render_directory(owners), errors),
                    ActionPlanDraft,
                    SYSTEM_INSTRUCTION,
                )
            except LLMError as error:
                if draft is None:
                    raise
                logger.warning("Action plan retry failed, keeping the first draft: %s", error)
                break
            draft = candidate
            errors = self._problems(draft, by_code, owners)
            if not errors:
                break
            logger.info("Action plan draft had %s problem(s): %s", len(errors), errors)
        if errors:
            notes.append(f"Draft still had {len(errors)} problem(s) after one correction; they were repaired: " + "; ".join(errors))

        items = [
            item for item in (self._build(draft_item, by_code, owners, circular, today) for draft_item in draft.items)
            if item is not None
        ]
        closed = {code for item in items for code in item.obligation_codes}
        for code in codes:
            if code not in closed:
                items.append(self._fallback(by_code[code], circular, today))
                notes.append(f"Added a fallback action for {code}, which no drafted action closed")
        await self._assign_missing_owners(items, by_code, owners)

        items.sort(key=lambda item: (PRIORITY_ORDER[item.priority], item.due_date, item.obligation_codes[0]))
        return DraftedPlan(draft.summary, codes, items, notes)

    def _problems(self, draft: ActionPlanDraft, by_code: dict[str, ObligationGap], owners: dict[str, dict]) -> list[str]:
        problems = []
        closed = set()
        for index, item in enumerate(draft.items, start=1):
            valid = [code for code in item.obligation_codes if code in by_code]
            closed.update(valid)
            if not valid:
                problems.append(f"Action {index} '{item.title}' does not close any open gap code")
            if not (item.owner_id or "").strip():
                problems.append(f"Action {index} '{item.title}' has no owner_id; every action needs an owner from the directory")
            elif item.owner_id.strip() not in owners:
                problems.append(f"Action {index} uses owner id {item.owner_id}, which is not in the owner directory")
        missing = [code for code in by_code if code not in closed]
        if missing:
            problems.append("These open gaps are not closed by any action: " + ", ".join(missing))
        return problems

    async def _assign_missing_owners(
        self, items: list[PlannedItem], by_code: dict[str, ObligationGap], owners: dict[str, dict],
    ) -> None:
        owned_by = owned_by_index(list(by_code.values()))
        waiting = {f"A{index}": item for index, item in enumerate(items, start=1) if item.owner_id is None}
        tasks = [
            OwnerTask(key, item.title, item.description, linked_owners(
                [by_code[code] for code in item.obligation_codes], item.section_ids + item.control_ids + item.system_ids, owned_by,
            ))
            for key, item in waiting.items()
        ]
        for key, assignment in (await self.owner_assigner.assign(tasks, owners)).items():
            item = waiting[key]
            item.owner_id, item.owner = assignment.owner_id, owner_snapshot(owners, assignment.owner_id)
            item.validation_notes.append(assignment.note)

    def _schedule(self, priority: str, deadline: date | None, circular: Circular, today: date) -> tuple[date, str]:
        return due_date(priority, deadline, circular.effective_date, today, self.buffer_days)

    def _build(
        self,
        draft: ActionItemDraft,
        by_code: dict[str, ObligationGap],
        owners: dict[str, dict],
        circular: Circular,
        today: date,
    ) -> PlannedItem | None:
        notes: list[str] = []
        codes = list(dict.fromkeys(code for code in draft.obligation_codes if code in by_code))
        dropped = [code for code in draft.obligation_codes if code not in by_code]
        if dropped:
            notes.append(f"Dropped codes that are not open gaps: {', '.join(dropped)}")
        if not codes:
            return None

        retrieved = {(m.node_label, m.node_id) for code in codes for m in by_code[code].matches}
        ids: dict[str, list[str]] = {}
        for field_name, label in ID_FIELDS:
            values = list(dict.fromkeys(getattr(draft, field_name)))
            ids[field_name] = [value for value in values if (label, value) in retrieved]
            if len(ids[field_name]) < len(values):
                notes.append(f"Dropped {label} ids outside the gaps' evidence: "
                             + ", ".join(v for v in values if (label, v) not in retrieved))

        owner_id = (draft.owner_id or "").strip()
        if owner_id not in owners:
            notes.append(f"Owner {owner_id or '(none)'} is not in the owner directory")
            owner_id = None

        deadline = _parse_date(draft.compliance_deadline)
        if draft.compliance_deadline and (deadline is None or (circular.issue_date and deadline < circular.issue_date)):
            notes.append(f"Ignored compliance deadline {draft.compliance_deadline}: not a valid date after the issue date")
            deadline = None
        due, basis = self._schedule(draft.priority, deadline, circular, today)
        sections = {m.node_id: m for code in codes for m in by_code[code].matches if m.node_label == "PolicySection"}

        return PlannedItem(
            title=draft.title,
            description=draft.description,
            action_type=draft.action_type,
            priority=draft.priority,
            owner_id=owner_id,
            owner=owner_snapshot(owners, owner_id),
            obligation_codes=codes,
            section_ids=ids["section_ids"],
            control_ids=ids["control_ids"],
            system_ids=ids["system_ids"],
            acceptance_criteria=draft.acceptance_criteria,
            compliance_deadline=deadline,
            due_date=due,
            due_date_basis=basis,
            source="llm",
            policy_updates=_policy_updates(draft, sections, notes),
            validation_notes=notes,
        )

    def _fallback(self, gap: ObligationGap, circular: Circular, today: date) -> PlannedItem:
        assessment = gap.assessment
        priority = "high" if assessment.coverage == Coverage.NOT_COVERED else "medium"
        due, basis = self._schedule(priority, None, circular, today)
        return PlannedItem(
            title=f"Close the gap for {gap.obligation.code}: {gap.obligation.topic}",
            description=" ".join(assessment.recommended_actions) or gap.obligation.text,
            action_type="policy_update" if assessment.section_ids else "process_change",
            priority=priority,
            owner_id=None,
            owner=None,
            obligation_codes=[gap.obligation.code],
            section_ids=list(assessment.section_ids),
            control_ids=list(assessment.control_ids),
            system_ids=list(assessment.system_ids),
            acceptance_criteria=[f"Evidence shows: {item}" for item in assessment.missing_requirements],
            compliance_deadline=None,
            due_date=due,
            due_date_basis=basis,
            source="fallback",
        )
