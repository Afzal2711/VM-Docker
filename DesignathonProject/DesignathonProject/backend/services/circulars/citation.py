"""Pins each obligation's citation to an exact place in the circular: the clause, its heading path and the page.

- `locate_citation_pages` finds the page where each verbatim quote starts, while the PDF layout is still at hand.
- `build_clause_detail` turns a stored clause (plus its ancestors) into the reader-facing reference, such as
  "Clause 3.4.1.1 — Reporting timelines · p. 5", from the stored rows alone.
"""

from collections.abc import Iterable

from database.models import CircularClause, Obligation
from schemas.circular_api import ClauseDetailOut
from services.circulars.consolidator import ConsolidatedObligation
from services.circulars.layout import DocumentLayout
from services.circulars.structurer import Section, StructuredDocument, join_lines
from services.text_match import normalise

QUOTE_PROBE_WORDS = 8
NEXT_PAGE_PROBE_CHARS = 200
MAX_PATH_DEPTH = 12

KIND_LABELS = {
    "clause": "Clause",
    "recital": "Recital",
    "definition": "Definition",
    "annexure": "Annexure",
    "preamble": "Preamble",
    "closing": "Closing paragraph",
    "signature": "Signature block",
}


def clause_label(ref: str, kind: str) -> str:
    """'Clause 3.4.1', 'Annexure-III(a)': the ref with its kind in front, unless the ref already names the kind."""
    ref = ref.split("#")[0].strip()
    if any(ref.lower().startswith(label.lower().split()[0]) for label in KIND_LABELS.values()):
        return ref[:1].upper() + ref[1:]
    return f"{KIND_LABELS.get(kind, 'Clause')} {ref}"


def page_texts(layout: DocumentLayout) -> dict[int, str]:
    lines_by_page: dict[int, list] = {}
    for line in layout.lines:
        if line.role == "body":
            lines_by_page.setdefault(line.page, []).append(line)
    return {page: normalise(join_lines(lines)) for page, lines in lines_by_page.items()}


def quote_page(quote: str, section: Section, pages: dict[int, str]) -> int:
    """The page of the section where the quote begins (a quote may run on to the next page)."""
    probe = " ".join(normalise(quote).split()[:QUOTE_PROBE_WORDS])
    if section.page_start == section.page_end or not probe:
        return section.page_start
    for page in range(section.page_start, section.page_end + 1):
        own = pages.get(page, "")
        following = pages.get(page + 1, "")[:NEXT_PAGE_PROBE_CHARS]
        position = f"{own} {following}".find(probe)
        if 0 <= position < len(own):
            return page
    return section.page_start


def locate_citation_pages(
    obligations: Iterable[ConsolidatedObligation], document: StructuredDocument, layout: DocumentLayout
) -> None:
    sections = document.by_ref()
    pages = page_texts(layout)
    for obligation in obligations:
        section = sections.get(obligation.clause_ref)
        if section is not None:
            obligation.citation_page = quote_page(obligation.citation, section, pages)


def _path(clause: CircularClause, clauses: dict[str, CircularClause]) -> list[str]:
    """Breadcrumb from the top-level section down to the clause itself."""
    chain: list[CircularClause] = []
    current: CircularClause | None = clause
    while current is not None and current not in chain and len(chain) < MAX_PATH_DEPTH:
        chain.append(current)
        current = clauses.get(current.parent_ref) if current.parent_ref else None
    return [
        f"{clause_label(item.ref, item.kind)} — {item.title}" if item.title else clause_label(item.ref, item.kind)
        for item in reversed(chain)
    ]


def _page_label(page_start: int, page_end: int, page: int | None) -> str:
    if page is not None:
        return f"p. {page}"
    return f"p. {page_start}" if page_start == page_end else f"pp. {page_start}–{page_end}"


def build_clause_detail(obligation: Obligation, clauses: dict[str, CircularClause]) -> ClauseDetailOut | None:
    clause = clauses.get(obligation.clause_ref)
    if clause is None:
        return None
    page = obligation.citation_page
    if page is None and clause.page_start == clause.page_end:
        page = clause.page_start
    label = clause_label(clause.ref, clause.kind)
    locator = f"{label} — {clause.title}" if clause.title else label
    return ClauseDetailOut(
        ref=clause.ref,
        label=label,
        kind=clause.kind,
        title=clause.title,
        path=_path(clause, clauses),
        page_start=clause.page_start,
        page_end=clause.page_end,
        page=page,
        locator=f"{locator} · {_page_label(clause.page_start, clause.page_end, page)}",
    )
