"""Merges per-batch extraction output into one consistent, ordered obligation list.

- verifies every citation against the stored section text (whitespace/quote-normalised substring,
  with a difflib fallback) and re-homes a citation found in a different section;
- removes near-duplicates within a section using embedding similarity;
- keeps only references to sections that exist and links them to the obligations extracted there;
- assigns stable codes in document order.
"""

from dataclasses import dataclass, field

from schemas.circular_extraction import ExtractedObligation
from services.circulars.extractor import ExtractedItem
from services.circulars.structurer import Section, StructuredDocument
from services.text_match import normalise, quote_in
from utils.embedding_model import EmbeddingModel


@dataclass
class ConsolidatedObligation:
    code: str
    clause_ref: str
    position: int
    citation: str
    text: str
    obligated_entity: str
    entity_aliases: list[str]
    obligation_type: str
    topic: str
    timeframes: list[dict]
    conditions: str | None
    referenced_clauses: list[str]
    related_obligations: list[str]
    external_references: list[str]
    confidence: str
    quote_verified: bool
    citation_page: int | None = None
    applicable: bool | None = None
    applicability_evidence: dict | None = field(default=None)


PLACEHOLDER_ENTITIES = {"", "n/a", "na", "none", "not applicable", "no obligation"}


def _is_placeholder(obligation: ExtractedObligation) -> bool:
    return normalise(obligation.obligated_entity) in PLACEHOLDER_ENTITIES


def _clean_ref(ref: str) -> str:
    return ref.strip().strip("[]").strip()


def _subtree_texts(sections: list[Section]) -> dict[str, str]:
    """Text of each section followed by the text of all its descendants, in document order."""
    texts = {section.ref: section.text for section in sections}
    children: dict[str, list[Section]] = {}
    for section in sorted(sections, key=lambda item: item.position):
        if section.parent_ref in texts:
            children.setdefault(section.parent_ref, []).append(section)

    def collect(ref: str) -> str:
        parts = [texts[ref]] + [collect(child.ref) for child in children.get(ref, [])]
        return " ".join(part for part in parts if part)

    return {section.ref: collect(section.ref) for section in sections}


def _descendants(ref: str, sections: list[Section]) -> list[Section]:
    """Sections nested under ref at any depth, deepest first, so the most specific clause wins."""
    nested: list[Section] = []
    frontier = {ref}
    while frontier:
        children = [section for section in sections if section.parent_ref in frontier and section not in nested]
        nested += children
        frontier = {section.ref for section in children}
    return sorted(nested, key=lambda section: (-section.depth, section.position))


def most_specific_clause(ref: str, quote: str, sections: list[Section]) -> str:
    """The clause the quote is printed in: a section nested under ref when the quote lies wholly inside its own text."""
    normalised = normalise(quote)
    own_text = next((section.text for section in sections if section.ref == ref), "")
    if not normalised or normalised in normalise(own_text):
        return ref
    for section in _descendants(ref, sections):
        if normalised in normalise(section.text):
            return section.ref
    return ref


def _locate(obligation: ExtractedObligation, subtree_text: dict[str, str], sections: list[Section]) -> tuple[str, bool]:
    clause_ref = _clean_ref(obligation.clause_ref)
    if clause_ref in subtree_text and quote_in(obligation.citation, subtree_text[clause_ref]):
        return most_specific_clause(clause_ref, obligation.citation, sections), True
    quote = normalise(obligation.citation)
    for section in sections:
        if quote and quote in normalise(section.text):
            return section.ref, True
    return clause_ref, False


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for value in values:
        key = value.strip().lower()
        if key and key not in seen:
            seen.add(key)
            result.append(value.strip())
    return result


class ObligationConsolidator:
    def __init__(self, embedder: EmbeddingModel, duplicate_similarity: float):
        self.embedder = embedder
        self.duplicate_similarity = duplicate_similarity

    async def consolidate(
        self,
        circular_id: int,
        document: StructuredDocument,
        items: list[ExtractedItem],
    ) -> list[ConsolidatedObligation]:
        sections = document.sections
        by_ref = document.by_ref()
        position_of = {section.ref: section.position for section in sections}
        subtree_text = _subtree_texts(sections)

        located = []
        for item in items:
            if _is_placeholder(item.obligation):
                continue
            clause_ref, verified = _locate(item.obligation, subtree_text, sections)
            located.append((item, clause_ref, verified))
        located.sort(key=lambda entry: (position_of.get(entry[1], len(sections)), entry[0].batch_index, entry[0].order))

        vectors = await self.embedder.aembed([entry[0].obligation.obligation for entry in located]) if located else []

        kept: list[tuple[ExtractedItem, str, bool, list[float], dict]] = []
        for (item, clause_ref, verified), vector in zip(located, vectors):
            obligation = item.obligation
            duplicate = next(
                (
                    entry for entry in kept
                    if entry[1] == clause_ref
                    and sum(a * b for a, b in zip(entry[3], vector)) >= self.duplicate_similarity
                ),
                None,
            )
            if duplicate:
                merged = duplicate[4]
                merged["entity_aliases"] = _unique(merged["entity_aliases"] + obligation.entity_aliases)
                merged["referenced_clauses"] = _unique(
                    merged["referenced_clauses"] + [_clean_ref(ref) for ref in obligation.referenced_clauses]
                )
                merged["external_references"] = _unique(merged["external_references"] + obligation.external_references)
                for timeframe in obligation.timeframes:
                    if timeframe.model_dump() not in merged["timeframes"]:
                        merged["timeframes"].append(timeframe.model_dump())
                continue
            kept.append((item, clause_ref, verified, vector, {
                "entity_aliases": _unique(obligation.entity_aliases),
                "referenced_clauses": _unique([_clean_ref(ref) for ref in obligation.referenced_clauses]),
                "external_references": _unique(obligation.external_references),
                "timeframes": [timeframe.model_dump() for timeframe in obligation.timeframes],
            }))

        results: list[ConsolidatedObligation] = []
        for position, (item, clause_ref, verified, _, merged) in enumerate(kept, start=1):
            obligation = item.obligation
            results.append(ConsolidatedObligation(
                code=f"OBL-{circular_id:04d}-{position:03d}",
                clause_ref=clause_ref,
                position=position,
                citation=obligation.citation,
                text=obligation.obligation,
                obligated_entity=obligation.obligated_entity,
                entity_aliases=merged["entity_aliases"],
                obligation_type=obligation.obligation_type,
                topic=obligation.topic,
                timeframes=merged["timeframes"],
                conditions=obligation.conditions,
                referenced_clauses=[ref for ref in merged["referenced_clauses"] if ref in by_ref and ref != clause_ref],
                related_obligations=[],
                external_references=merged["external_references"],
                confidence=obligation.confidence,
                quote_verified=verified,
            ))

        codes_by_ref: dict[str, list[str]] = {}
        for result in results:
            codes_by_ref.setdefault(result.clause_ref, []).append(result.code)
        for result in results:
            result.related_obligations = [code for ref in result.referenced_clauses for code in codes_by_ref.get(ref, [])]
        return results
