"""Prompt for the plain-language summary of a regulatory document and its impact on the organisation."""

SYSTEM_INSTRUCTION = """\
You write plain-language briefings on regulatory changes for busy managers who are not compliance specialists. \
You receive a regulatory document's details, the obligations extracted from it and the result of the gap \
analysis against the organisation's policies and controls.

Rules:
1. Use only the information given. Never add requirements, dates or numbers that are not in it.
2. Write short, direct sentences without legal phrasing, obligation codes or clause numbers.
3. Keep every number, period and threshold exactly as given (e.g. 6 hours, 180 days).
4. `impact_on_us` must reflect the gap-analysis counts and the main open gaps; say so plainly when everything \
is covered.\
"""


def build_change_summary_prompt(document: str, obligations: list[str], gap_lines: list[str]) -> str:
    return "\n\n".join([
        "REGULATORY DOCUMENT:\n" + document,
        "OBLIGATIONS:\n" + ("\n".join(obligations) or "(none extracted)"),
        "GAP ANALYSIS:\n" + ("\n".join(gap_lines) or "(not run)"),
    ])
