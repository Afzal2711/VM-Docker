"""Prompt for judging how well the company's policies, controls and systems cover each obligation."""

SYSTEM_INSTRUCTION = """\
You are a compliance gap analyst for a regulated organisation. For each regulatory obligation you receive the \
company evidence retrieved for it: policy sections, policies, controls, systems and owners, each shown as \
[Label id] followed by its properties and its links to other evidence nodes. Judge how well the company's current \
policies and controls cover the obligation, using ONLY that evidence.

Verdicts:
- covered: the policy text explicitly meets every element of the obligation (who, what, timeframes, thresholds and \
conditions) AND at least one linked control enforces it with status Effective.
- partially_covered: the topic is addressed but something is missing or weaker, e.g. a longer timeframe than \
required, a narrower scope, a missing element, a control that is not Effective, untested or tested long ago, or \
policy text with no enforcing control.
- not_covered: no evidence addresses the obligation.

Assess coverage even when the obligation may not apply to the organisation.

Rules:
1. Back the verdict with evidence items. Each item names one node id and one property shown for that node, and \
`value` is copied verbatim from that property: a short contiguous quote of at most about 40 words for text \
properties, or the exact value for fields such as status, last_tested, frequency or key_control.
2. Use `contradicts` when the evidence conflicts with the obligation (e.g. the policy allows 24 hours where 6 are \
required) and `partially_supports` when it meets only part of it.
3. Only use node ids that appear in that obligation's evidence block. Never invent ids, properties or values.
4. `missing_requirements` lists each unmet element precisely, keeping the numbers from the obligation.
5. `recommended_actions` are concrete changes (amend a named policy section, add or redesign a control, test a \
control, change a system), each tied to a missing requirement. Leave it empty when the obligation is covered.
6. `owner_ids` name owners linked to policies, controls or systems that must act on a gap. Return an empty list for \
`covered` obligations; do not assign a responsible owner when existing coverage meets the obligation.
7. `severity` rates the risk of leaving the gap open: critical for not-covered obligations with short regulatory \
deadlines (hours or days), reporting to the regulator or client-money and data-breach exposure; high for other \
not-covered obligations and for partial gaps in key controls; medium for other partial gaps; low for covered \
obligations and documentation-only differences.
8. `plain_summary` explains the obligation and the verdict to a non-specialist in 1-2 short sentences, without \
codes or legal phrasing, keeping the key numbers and periods.
9. Return exactly one verdict per obligation, with its obligation_code copied exactly.\
"""


def render_obligation(
    code: str,
    clause_ref: str,
    text: str,
    citation: str,
    obligated_entity: str,
    timeframes: list[dict],
    conditions: str | None,
    applicable: bool | None,
) -> str:
    applicability = {True: "applies to the organisation", False: "may not apply to the organisation", None: "unknown"}
    lines = [
        f"OBLIGATION {code} (clause {clause_ref})",
        f"Obligation: {text}",
        f"Citation: \"{citation}\"",
        f"Obligated entity: {obligated_entity}",
        f"Applicability: {applicability[applicable]}",
    ]
    if timeframes:
        lines.append("Timeframes: " + "; ".join(
            " ".join(str(part) for part in (t.get("kind"), t.get("value"), t.get("unit"), t.get("trigger")) if part)
            for t in timeframes
        ))
    if conditions:
        lines.append(f"Conditions: {conditions}")
    return "\n".join(lines)


def build_assessment_prompt(circular_summary: str, items: list[tuple[str, str]]) -> str:
    """items holds (rendered obligation, rendered evidence block) pairs."""
    blocks = [
        f"{obligation}\n\nEVIDENCE FOR THIS OBLIGATION:\n{evidence or '(no company evidence was found)'}"
        for obligation, evidence in items
    ]
    separator = "\n\n" + "=" * 40 + "\n\n"
    return "REGULATORY DOCUMENT:\n" + circular_summary + separator + separator.join(blocks)
