"""Retrieves the company evidence relevant to an obligation from the company graph (Neo4j or SQLite, see NEO4J_FLAG).

1. Policy sections: vector search (policy_section_vec) and full-text search (policy_section_text), merged with
   reciprocal rank fusion. In SQLite these are cosine similarity and BM25.
2. Controls and systems: direct vector search (control_vec, system_vec), so evidence that is not linked to a
   matched section is still found.
3. Graph expansion from those seeds along fixed relationship rules (parent and child sections, references,
   enforcing controls, governed and implementing systems, policies and owners).

Every node is captured as a snapshot of its properties at retrieval time, so a verdict can later be audited
against exactly the evidence it was based on, even after the company graph changes.
"""

import asyncio
import logging
from dataclasses import dataclass

from services.company_graph.access import open_graph
from services.company_graph.nodes import EvidenceNode
from services.company_graph.search import Rules
from utils.embedding_model import EmbeddingModel

logger = logging.getLogger(__name__)

SECTION_VECTOR_LIMIT = 10
SECTION_FULLTEXT_LIMIT = 10
FUSED_SECTION_LIMIT = 6
CONTROL_VECTOR_LIMIT = 5
SYSTEM_VECTOR_LIMIT = 3
RRF_K = 60
MAX_EXPANSION_ROUNDS = 4

SEED_RULES: Rules = {
    "PolicySection": [
        ("HAS_SECTION", "in"), ("HAS_SUBSECTION", "in"), ("HAS_SUBSECTION", "out"),
        ("REFERENCES", "out"), ("ENFORCED_BY", "out"), ("GOVERNS", "out"),
    ],
    "Control": [("ENFORCED_BY", "in"), ("IMPLEMENTED_IN", "out"), ("OWNED_BY", "out")],
    "System": [("OWNED_BY", "out")],
}
FOLLOW_RULES: Rules = {
    "PolicySection": [("HAS_SECTION", "in"), ("HAS_SUBSECTION", "in")],
    "Control": [("IMPLEMENTED_IN", "out"), ("OWNED_BY", "out")],
    "System": [("OWNED_BY", "out")],
    "Policy": [("OWNED_BY", "out")],
}


@dataclass
class ObligationEvidence:
    nodes: list[EvidenceNode]

    def get(self, label: str, node_id: str) -> EvidenceNode | None:
        return next((node for node in self.nodes if node.label == label and node.id == node_id), None)

    def ids(self, label: str) -> set[str]:
        return {node.id for node in self.nodes if node.label == label}


@dataclass
class EvidenceQuery:
    text: str
    topic: str


def _fuse(ranked_lists: dict[str, list[tuple[str, float]]], limit: int) -> list[tuple[str, float, str]]:
    """Reciprocal rank fusion; returns (id, fused score, method) with method naming the lists it came from."""
    scores: dict[str, float] = {}
    methods: dict[str, list[str]] = {}
    for method, ranked in ranked_lists.items():
        for position, (node_id, _) in enumerate(ranked, start=1):
            scores[node_id] = scores.get(node_id, 0.0) + 1.0 / (RRF_K + position)
            methods.setdefault(node_id, []).append(method)
    ordered = sorted(scores, key=lambda node_id: scores[node_id], reverse=True)[:limit]
    return [
        (node_id, round(scores[node_id], 6), "hybrid" if len(methods[node_id]) > 1 else methods[node_id][0])
        for node_id in ordered
    ]


class EvidenceRetriever:
    def __init__(self, embedder: EmbeddingModel, concurrency: int):
        self.embedder = embedder
        self.concurrency = concurrency

    async def retrieve_many(self, queries: list[EvidenceQuery]) -> list[ObligationEvidence]:
        if not queries:
            return []
        vectors = await self.embedder.aembed([f"{query.topic}: {query.text}" for query in queries])
        semaphore = asyncio.Semaphore(self.concurrency)

        async def run(query: EvidenceQuery, vector: list[float]) -> ObligationEvidence:
            async with semaphore:
                return await self.retrieve(query, vector)

        return list(await asyncio.gather(*(run(query, vector) for query, vector in zip(queries, vectors))))

    async def retrieve(self, query: EvidenceQuery, vector: list[float]) -> ObligationEvidence:
        async with open_graph() as graph:
            section_hits = _fuse(
                {
                    "vector": await graph.vector_search("PolicySection", vector, SECTION_VECTOR_LIMIT),
                    "fulltext": await graph.fulltext_sections(query.topic, query.text, SECTION_FULLTEXT_LIMIT),
                },
                FUSED_SECTION_LIMIT,
            )
            control_hits = await graph.vector_search("Control", vector, CONTROL_VECTOR_LIMIT)
            system_hits = await graph.vector_search("System", vector, SYSTEM_VECTOR_LIMIT)

            seeds = (
                [("PolicySection", node_id, score, method) for node_id, score, method in section_hits]
                + [("Control", node_id, score, "vector") for node_id, score in control_hits]
                + [("System", node_id, score, "vector") for node_id, score in system_hits]
            )
            nodes = await graph.load_seeds(seeds)
            await graph.expand(nodes, SEED_RULES, FOLLOW_RULES, MAX_EXPANSION_ROUNDS)

        ordered = list(nodes.values())
        for rank, node in enumerate(ordered, start=1):
            node.rank = rank
        return ObligationEvidence(nodes=ordered)
