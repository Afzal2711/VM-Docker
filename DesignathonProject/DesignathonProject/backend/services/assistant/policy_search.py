"""Finds the company context for an employee question in the company graph (Neo4j or SQLite, see NEO4J_FLAG).

The question is embedded with the same model as the graph, matched by vector similarity against approved policy
sections, controls and systems, and expanded one hop to the policies, owners, controls and systems linked to
those hits (plus the owner of each policy). Policy sections that are not approved are left out, so answers can
only rest on approved policy.
"""

from dataclasses import dataclass

from services.company_graph.access import open_graph
from services.company_graph.nodes import EvidenceNode
from services.company_graph.search import Rules
from utils.embedding_model import EmbeddingModel

APPROVED = "Approved"
SECTION_LIMIT = 6
CONTROL_LIMIT = 3
SYSTEM_LIMIT = 3
EXPANSION_ROUNDS = 2

SEED_RULES: Rules = {
    "PolicySection": [("HAS_SECTION", "in"), ("HAS_SUBSECTION", "in"), ("ENFORCED_BY", "out"), ("GOVERNS", "out")],
    "Control": [("ENFORCED_BY", "in"), ("IMPLEMENTED_IN", "out"), ("OWNED_BY", "out")],
    "System": [("OWNED_BY", "out")],
}
FOLLOW_RULES: Rules = {"Policy": [("OWNED_BY", "out")]}


@dataclass
class PolicyContext:
    nodes: list[EvidenceNode]

    def get(self, node_id: str) -> EvidenceNode | None:
        return next((node for node in self.nodes if node.id == node_id), None)


def _is_approved(node: EvidenceNode) -> bool:
    return node.label != "PolicySection" or node.snapshot.get("status") == APPROVED


class PolicySearch:
    def __init__(self, embedder: EmbeddingModel):
        self.embedder = embedder

    async def search(self, question: str) -> PolicyContext:
        vector = (await self.embedder.aembed([question]))[0]
        async with open_graph() as graph:
            seeds = (
                [("PolicySection", node_id, score, "vector")
                 for node_id, score in await graph.vector_search("PolicySection", vector, SECTION_LIMIT, APPROVED)]
                + [("Control", node_id, score, "vector")
                   for node_id, score in await graph.vector_search("Control", vector, CONTROL_LIMIT)]
                + [("System", node_id, score, "vector")
                   for node_id, score in await graph.vector_search("System", vector, SYSTEM_LIMIT)]
            )
            nodes = await graph.load_seeds(seeds)
            await graph.expand(nodes, SEED_RULES, FOLLOW_RULES, EXPANSION_ROUNDS)
        kept = [node for node in nodes.values() if _is_approved(node)]
        for rank, node in enumerate(kept, start=1):
            node.rank = rank
        return PolicyContext(kept)
