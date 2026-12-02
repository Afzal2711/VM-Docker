"""Due dates for action items, computed from the circular's compliance dates rather than guessed by the LLM.

The compliance date is the earlier of the deadline the circular states for the item's obligations and the
circular's effective date. The action is due a buffer before it. When there is no compliance date, or it is too
close or already past, the action is due a fixed number of days after drafting, by priority.
"""

from datetime import date, timedelta

PRIORITY_LEAD_DAYS = {"critical": 7, "high": 14, "medium": 30, "low": 60}


def due_date(
    priority: str,
    compliance_deadline: date | None,
    effective_date: date | None,
    today: date,
    buffer_days: int,
) -> tuple[date, str]:
    lead = PRIORITY_LEAD_DAYS[priority]
    fallback = today + timedelta(days=lead)
    candidates = [
        (deadline, source)
        for deadline, source in ((compliance_deadline, "compliance deadline stated in the circular"),
                                 (effective_date, "circular's effective date"))
        if deadline is not None
    ]
    if not candidates:
        return fallback, f"No compliance date in the circular; {lead} days from drafting for {priority} priority"

    deadline, source = min(candidates)
    due = deadline - timedelta(days=buffer_days)
    if due >= today:
        return due, f"{buffer_days} days before the {source} ({deadline.isoformat()})"
    if deadline >= today:
        return min(fallback, deadline), (
            f"The {source} ({deadline.isoformat()}) is less than {buffer_days} days away; due by that date "
            f"or {lead} days from drafting, whichever is earlier"
        )
    return fallback, (
        f"The {source} ({deadline.isoformat()}) has passed; {lead} days from drafting for {priority} priority"
    )
