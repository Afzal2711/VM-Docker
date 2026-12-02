"""The company graph read from Neo4j, used when NEO4J_FLAG is true.

This is the original pipeline unchanged: the same Cypher queries and indexes, moved behind the interface that the
SQLite implementation (sqlite_graph.py) also provides.
"""

import logging

from database.neo4j_client import ClientError
from services.company_graph import search as graph_search
from services.company_graph.nodes import EvidenceNode, explorer_node, snapshot
from services.company_graph.search import Rules
from services.text_match import lucene_escape, lucene_phrase

logger = logging.getLogger(__name__)

SECTION_FULLTEXT_INDEX = "policy_section_text"
ORGANIZATION_FULLTEXT_INDEX = "organization_text"

_OWNERS_QUERY = """
MATCH (o:Owner)
OPTIONAL MATCH (n)-[:OWNED_BY]->(o)
WITH o, collect(DISTINCT {label: labels(n)[0], id: n.id}) AS owns
RETURN properties(o) AS props, owns
ORDER BY o.name
"""


# The graph's own schema, exactly as Neo4j reports it (db.schema.visualization), with the live node counts.
_SCHEMA_QUERY = """
CALL db.schema.visualization() YIELD nodes, relationships
RETURN [n IN nodes | {key: elementId(n), label: head(labels(n)), props: properties(n)}] AS nodes,
[r IN relationships | {type: type(r), source: elementId(startNode(r)), target: elementId(endNode(r))}] AS relationships
"""
_LABEL_COUNTS_QUERY = "MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS count"
_RELATIONSHIP_COUNTS_QUERY = """
MATCH (a)-[r]->(b) RETURN type(r) AS type, labels(a)[0] AS source, labels(b)[0] AS target, count(*) AS count
"""

_EXPLORE_NODES_QUERY = """
MATCH (n) WHERE n.id IS NOT NULL
RETURN labels(n)[0] AS label, n {.*, embedding: null} AS props, coalesce(size(n.embedding), 0) AS dimensions
ORDER BY label, n.id LIMIT $limit
"""
_EXPLORE_RELATIONSHIPS_QUERY = """
MATCH (a)-[r]->(b) WHERE a.id IN $ids AND b.id IN $ids
RETURN a.id AS source, type(r) AS type, b.id AS target ORDER BY type, source, target
"""
_NODE_QUERY = """
MATCH (n {id: $id})
RETURN labels(n)[0] AS label, n {.*, embedding: null} AS props, coalesce(size(n.embedding), 0) AS dimensions LIMIT 1
"""
_NEIGHBOURS_QUERY = """
MATCH (n {id: $id})-[r]-(m) WHERE m.id IS NOT NULL
RETURN type(r) AS type, startNode(r).id = n.id AS outgoing, labels(m)[0] AS label,
       m {.*, embedding: null} AS props, coalesce(size(m.embedding), 0) AS dimensions
ORDER BY type, m.id
"""


class Neo4jGraph:
    def __init__(self, session):
        self.session = session

    async def update_policy_sections(self, updates: list[dict]) -> None:
        result = await self.session.run(
            "WITH $updates AS updates "
            "MATCH (s:PolicySection) WHERE s.id IN [update IN updates | update.section_id] "
            "WITH updates, collect(s) AS sections "
            "WHERE size(sections) = size(updates) "
            "UNWIND updates AS update "
            "MATCH (section:PolicySection {id: update.section_id}) "
            "SET section.text = update.proposed_text, section.embedding = update.embedding "
            "RETURN count(section) AS updated",
            updates=updates,
        )
        record = await result.single()
        if record is None or record["updated"] != len(updates):
            raise LookupError("One or more policy sections could not be updated")

    async def schema_visualization(self) -> dict:
        """The node labels and relationship types Neo4j reports for the graph, with how many nodes each label has."""
        result = await self.session.run(_SCHEMA_QUERY)
        record = await result.single()
        counts = {r["label"]: r["count"] async for r in await self.session.run(_LABEL_COUNTS_QUERY)}
        shape_counts = {
            (r["type"], r["source"], r["target"]): r["count"]
            async for r in await self.session.run(_RELATIONSHIP_COUNTS_QUERY)
        }
        nodes = [
            {
                "key": node["key"],
                "label": node["label"],
                "count": counts.get(node["label"], 0),
                "indexes": list(node["props"].get("indexes") or []),
                "constraints": list(node["props"].get("constraints") or []),
            }
            for node in (record["nodes"] if record else [])
        ]
        label_by_key = {node["key"]: node["label"] for node in nodes}
        return {
            "nodes": nodes,
            "relationships": [
                {
                    **rel,
                    "count": shape_counts.get((rel["type"], label_by_key.get(rel["source"]), label_by_key.get(rel["target"])), 0),
                }
                for rel in (record["relationships"] if record else [])
            ],
        }

    async def explore(self, limit: int) -> dict:
        """Nodes (without embeddings) and the relationships among them, up to `limit` nodes."""
        total_result = await self.session.run("MATCH (n) WHERE n.id IS NOT NULL RETURN count(n) AS total")
        total = (await total_result.single())["total"]
        result = await self.session.run(_EXPLORE_NODES_QUERY, limit=limit)
        nodes = [explorer_node(r["label"], r["props"], r["dimensions"]) async for r in result]
        relationships = []
        if nodes:
            rel_result = await self.session.run(_EXPLORE_RELATIONSHIPS_QUERY, ids=[node["id"] for node in nodes])
            relationships = [dict(record) async for record in rel_result]
        return {"nodes": nodes, "relationships": relationships, "total_nodes": total}

    async def node_detail(self, node_id: str) -> dict | None:
        result = await self.session.run(_NODE_QUERY, id=node_id)
        record = await result.single()
        if record is None:
            return None
        neighbours = [
            {
                "type": row["type"],
                "direction": "out" if row["outgoing"] else "in",
                "node": explorer_node(row["label"], row["props"], row["dimensions"]),
            }
            async for row in await self.session.run(_NEIGHBOURS_QUERY, id=node_id)
        ]
        return {"node": explorer_node(record["label"], record["props"], record["dimensions"]), "neighbours": neighbours}

    async def vector_search(
        self, label: str, vector: list[float], limit: int, status: str | None = None
    ) -> list[tuple[str, float]]:
        return await graph_search.vector_search(self.session, label, vector, limit, status)

    async def fulltext_sections(self, topic: str, text: str, limit: int) -> list[tuple[str, float]]:
        """Policy sections matching the topic (boosted as a phrase) and the obligation text."""
        terms = lucene_escape(f"{topic} {text}".lower())
        search = f"{lucene_phrase(topic.lower())}^2 {terms}" if topic.strip() else terms
        try:
            result = await self.session.run(
                f"CALL db.index.fulltext.queryNodes('{SECTION_FULLTEXT_INDEX}', $search) YIELD node, score "
                f"RETURN node.id AS id, score LIMIT {int(limit)}",
                search=search,
            )
            return [(record["id"], round(float(record["score"]), 4)) async for record in result]
        except ClientError as error:
            logger.warning("Full-text section search failed, using vector results only: %s", error.message)
            return []

    async def load_seeds(self, seeds: list[tuple[str, str, float, str]]) -> dict[tuple[str, str], EvidenceNode]:
        return await graph_search.load_seeds(self.session, seeds)

    async def expand(
        self,
        nodes: dict[tuple[str, str], EvidenceNode],
        seed_rules: Rules,
        follow_rules: Rules,
        max_rounds: int,
    ) -> None:
        await graph_search.expand(self.session, nodes, seed_rules, follow_rules, max_rounds)

    async def load_organization(self) -> dict | None:
        result = await self.session.run(
            "MATCH (o:Organization) RETURN o.id AS id, o.name AS name, o.entity_types AS entity_types, "
            "o.registrations AS registrations, o.description AS description, o.entity_aliases AS entity_aliases LIMIT 1"
        )
        record = await result.single()
        return dict(record) if record is not None else None

    async def save_organization_aliases(self, organization_id: str, aliases: list[str]) -> None:
        await (await self.session.run(
            "MATCH (o:Organization {id: $id}) SET o.entity_aliases = $aliases", id=organization_id, aliases=aliases
        )).consume()

    async def organization_phrase_scores(self, aliases: list[str], organization_id: str) -> dict[str, float]:
        """Score per lower-cased alias that appears as a phrase in the organisation's searchable text."""
        scores: dict[str, float] = {}
        for alias in aliases:
            result = await self.session.run(
                f"CALL db.index.fulltext.queryNodes('{ORGANIZATION_FULLTEXT_INDEX}', $search) YIELD node, score "
                "WHERE node.id = $organization_id RETURN score",
                search=lucene_phrase(alias),
                organization_id=organization_id,
            )
            record = await result.single()
            if record is not None:
                scores[alias.lower()] = float(record["score"])
        return scores

    async def list_owners(self) -> list[dict]:
        result = await self.session.run(_OWNERS_QUERY)
        return [
            {
                **snapshot(record["props"]),
                "owns": sorted((item for item in record["owns"] if item["id"]), key=lambda item: item["id"]),
            }
            async for record in result
        ]

    async def get_owner(self, owner_id: str) -> dict | None:
        result = await self.session.run("MATCH (o:Owner {id: $id}) RETURN properties(o) AS props", id=owner_id)
        record = await result.single()
        return snapshot(record["props"]) if record else None
