"""Exact clause citations: the reader-facing clause label, path and page, and the deepest-clause attribution."""

from types import SimpleNamespace

from schemas.circular_extraction import ExtractedObligation
from services.circulars.citation import build_clause_detail, clause_label, locate_citation_pages
from services.circulars.consolidator import ConsolidatedObligation, _locate, _subtree_texts
from services.circulars.extraction_agent import states_requirement
from services.circulars.layout import DocumentLayout, LayoutLine
from services.circulars.structurer import Section, StructuredDocument


def _clause(ref, kind="clause", parent=None, title=None, pages=(1, 1)):
    return SimpleNamespace(ref=ref, kind=kind, parent_ref=parent, title=title, page_start=pages[0], page_end=pages[1])


def _obligation(ref, page=None):
    return SimpleNamespace(clause_ref=ref, citation_page=page)


def test_clause_label_names_the_kind_unless_the_ref_already_does():
    assert clause_label("3.4.1.1", "clause") == "Clause 3.4.1.1"
    assert clause_label("(v)a.", "clause") == "Clause (v)a."
    assert clause_label("Annexure-III(a)", "annexure") == "Annexure-III(a)"
    assert clause_label("Annexure-III(a)", "clause") == "Annexure-III(a)"
    assert clause_label("recital-3", "recital") == "Recital-3"
    assert clause_label("3.2#2", "clause") == "Clause 3.2"


def test_clause_detail_has_label_path_title_and_page():
    clauses = {
        "3": _clause("3", title="Reporting", pages=(4, 6)),
        "3.4": _clause("3.4", parent="3", title="Timelines", pages=(5, 5)),
        "3.4.1": _clause("3.4.1", parent="3.4", pages=(5, 5)),
    }
    detail = build_clause_detail(_obligation("3.4.1"), clauses)

    assert detail.label == "Clause 3.4.1"
    assert detail.path == ["Clause 3 — Reporting", "Clause 3.4 — Timelines", "Clause 3.4.1"]
    assert detail.page == 5
    assert detail.locator == "Clause 3.4.1 · p. 5"


def test_clause_detail_prefers_the_recorded_quote_page_and_shows_a_range_otherwise():
    clauses = {"5": _clause("5", title="Penalties", pages=(7, 9))}

    assert build_clause_detail(_obligation("5", page=8), clauses).locator == "Clause 5 — Penalties · p. 8"
    spanning = build_clause_detail(_obligation("5"), clauses)
    assert spanning.page is None
    assert spanning.locator == "Clause 5 — Penalties · pp. 7–9"


def test_clause_detail_is_missing_for_an_unknown_clause():
    assert build_clause_detail(_obligation("9.9"), {"1": _clause("1")}) is None


def _section(ref, text, parent=None, depth=1, position=0, pages=(1, 1), kind="clause"):
    return Section(
        ref=ref, parent_ref=parent, title=None, kind=kind, depth=depth, position=position,
        text=text, page_start=pages[0], page_end=pages[1],
    )


def _extracted(ref, citation):
    return ExtractedObligation(
        clause_ref=ref, citation=citation, obligation="Do it.", obligated_entity="Broker", entity_aliases=[],
        obligation_type="action", topic="Reporting", timeframes=[], conditions=None, referenced_clauses=[],
        external_references=[], confidence="high",
    )


def test_quote_printed_in_a_sub_clause_is_attributed_to_that_sub_clause():
    sections = [
        _section("3", "Brokers shall comply with the following.", position=0),
        _section("3.1", "Report incidents within six hours.", parent="3", depth=2, position=1),
        _section("3.1.1", "Keep the report for five years.", parent="3.1", depth=3, position=2),
    ]
    subtree = _subtree_texts(sections)

    assert _locate(_extracted("3", "Keep the report for five years."), subtree, sections) == ("3.1.1", True)
    assert _locate(_extracted("3", "Brokers shall comply with the following."), subtree, sections) == ("3", True)


def test_quote_in_another_section_is_rehomed_and_an_invented_quote_is_unverified():
    sections = [_section("1", "Alpha duty applies.", position=0), _section("2", "Beta duty applies.", position=1)]
    subtree = _subtree_texts(sections)

    assert _locate(_extracted("1", "Beta duty applies."), subtree, sections) == ("2", True)
    assert _locate(_extracted("1", "A sentence that is not printed anywhere."), subtree, sections) == ("1", False)


def _line(line_id, page, text):
    return LayoutLine(id=line_id, page=page, text=text, size=11.0, bold=False, y0=100, y1=112, page_height=800)


def test_citation_page_is_where_the_quote_starts():
    layout = DocumentLayout(
        lines=[
            _line(0, 4, "Preamble text on the fourth page."),
            _line(1, 4, "Brokers shall inform the exchange"),
            _line(2, 5, "within two hours of the breach and shall keep a record."),
            _line(3, 5, "Penalties apply to every default."),
        ],
        page_count=5,
        body_size=11.0,
    )
    document = StructuredDocument(
        metadata=None, sections=[_section("2", "x", pages=(4, 5))]
    )
    obligations = [
        ConsolidatedObligation(
            code="OBL-1", clause_ref="2", position=1, citation=citation, text="", obligated_entity="Broker",
            entity_aliases=[], obligation_type="action", topic="", timeframes=[], conditions=None,
            referenced_clauses=[], related_obligations=[], external_references=[], confidence="high",
            quote_verified=True,
        )
        for citation in (
            "Brokers shall inform the exchange within two hours of the breach",
            "Penalties apply to every default.",
            "text that cannot be found",
        )
    ]
    locate_citation_pages(obligations, document, layout)

    assert [obligation.citation_page for obligation in obligations] == [4, 5, 4]


def test_mandatory_wording_is_matched_as_whole_words():
    assert states_requirement("The broker shall report the incident.")
    assert states_requirement("Entities are required to keep records, and may not delay.")
    assert not states_requirement("Marshalling yards are described below.")
    assert not states_requirement("This section is purely descriptive.")
