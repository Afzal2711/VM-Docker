"""Decides whether each obligation applies to the organisation, by matching entity aliases on both sides.

- Obligation side: the obligated entity plus the aliases the LLM extracted with the obligation.
- Organisation side: its registered entity types plus LLM-generated aliases (regulatory umbrella terms,
  legal form, roles), generated once and stored on the Organization node as `entity_aliases`.

An obligation applies when one of its aliases matches the Organization node as a phrase over its name, entity
types, aliases and description (the `organization_text` full-text index in Neo4j, a token match in SQLite;
see NEO4J_FLAG), or when an alias embedding
is close enough to one of the organisation's alias embeddings. The method, alias and score are kept as evidence.
"""

import logging
from dataclasses import dataclass

from database.neo4j_client import DriverError, Neo4jError
from prompts.organization_profile import SYSTEM_INSTRUCTION, build_profile_prompt
from schemas.circular_extraction import OrganizationAliases
from services.circulars.consolidator import ConsolidatedObligation
from services.company_graph.access import open_graph
from utils.embedding_model import EmbeddingModel
from utils.llm import GeminiLLM, LLMError

logger = logging.getLogger(__name__)


@dataclass
class OrganizationProfile:
    id: str
    name: str
    terms: list[str]
    term_vectors: list[list[float]]


def _unique(values: list[str]) -> list[str]:
    return list({value.strip().lower(): value.strip() for value in values if value and value.strip()}.values())


class ApplicabilityMatcher:
    def __init__(self, llm: GeminiLLM, embedder: EmbeddingModel, vector_threshold: float):
        self.llm = llm
        self.embedder = embedder
        self.vector_threshold = vector_threshold

    async def _organization_aliases(self, graph, record) -> list[str]:
        if record["entity_aliases"]:
            return list(record["entity_aliases"])
        result = await self.llm.generate_json(
            build_profile_prompt(
                record["name"],
                list(record["entity_types"] or []),
                list(record["registrations"] or []),
                record["description"] or "",
            ),
            OrganizationAliases,
            SYSTEM_INSTRUCTION,
        )
        aliases = _unique(result.aliases)
        await graph.save_organization_aliases(record["id"], aliases)
        logger.info("Stored %s entity aliases on organisation %s", len(aliases), record["id"])
        return aliases

    async def _load_profile(self, graph) -> OrganizationProfile | None:
        record = await graph.load_organization()
        if record is None:
            return None
        terms = _unique([*(record["entity_types"] or []), *await self._organization_aliases(graph, record)])
        return OrganizationProfile(
            id=record["id"], name=record["name"], terms=terms, term_vectors=await self.embedder.aembed(terms)
        )

    async def assess(self, obligations: list[ConsolidatedObligation]) -> None:
        if not obligations:
            return
        aliases_by_code = {o.code: _unique([o.obligated_entity, *o.entity_aliases]) for o in obligations}
        unique_aliases = _unique([alias for aliases in aliases_by_code.values() for alias in aliases])

        try:
            async with open_graph() as graph:
                profile = await self._load_profile(graph)
                if profile is None:
                    raise LookupError("No Organization node found in the company graph")
                fulltext = await graph.organization_phrase_scores(unique_aliases, profile.id)
        except (Neo4jError, DriverError, LookupError, LLMError, OSError) as error:
            logger.warning("Applicability could not be assessed: %s", error)
            for obligation in obligations:
                obligation.applicable = None
                obligation.applicability_evidence = {"error": str(error)}
            return

        alias_vectors = dict(zip((alias.lower() for alias in unique_aliases), await self.embedder.aembed(unique_aliases)))

        for obligation in obligations:
            aliases = aliases_by_code[obligation.code]
            fulltext_hits = [
                {"alias": alias, "score": round(fulltext[alias.lower()], 4)} for alias in aliases if alias.lower() in fulltext
            ]
            best = {"alias": None, "organization_term": None, "score": 0.0}
            for alias in aliases:
                vector = alias_vectors[alias.lower()]
                for term, term_vector in zip(profile.terms, profile.term_vectors):
                    score = sum(a * b for a, b in zip(vector, term_vector))
                    if score > best["score"]:
                        best = {"alias": alias, "organization_term": term, "score": round(score, 4)}

            if fulltext_hits:
                method = "fulltext"
            elif best["score"] >= self.vector_threshold:
                method = "vector"
            else:
                method = None

            obligation.applicable = method is not None
            obligation.applicability_evidence = {
                "organization_id": profile.id,
                "method": method,
                "fulltext_hits": fulltext_hits,
                "best_vector_match": best,
                "vector_threshold": self.vector_threshold,
            }
