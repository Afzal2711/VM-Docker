"""The company graph read from SQLite, used when NEO4J_FLAG is false.

It provides the same interface as neo4j_graph.py over the graph_node and graph_relationship tables:

- vector search: cosine similarity in Python over the stored embeddings (the graph is small, a few hundred nodes)
- section full-text search: BM25 over each section's title and text
- organisation phrase match: a token-sequence match over the organisation's name, types, aliases and description
- graph expansion: the same (relationship type, direction) rules, applied round by round over the relationship table
"""

import math
import re
from collections import Counter, defaultdict

from tortoise.expressions import Q
from tortoise.transactions import in_transaction

from database.models.company_graph import GraphNode, GraphRelationship
from services.company_graph.nodes import EvidenceNode, explorer_node, snapshot, title
from services.company_graph.search import Rules, attach_edges

BM25_K1 = 1.2
BM25_B = 0.75
SECTION_TEXT_FIELDS = ("title", "text")
ORGANIZATION_TEXT_FIELDS = ("name", "entity_types", "entity_aliases", "description")
QUERY_CHUNK = 400  # stays well below SQLite's limit on bound variables

_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def _chunks(values: list[str], size: int = QUERY_CHUNK):
    for start in range(0, len(values), size):
        yield values[start:start + size]


def _props(node: GraphNode) -> dict:
    return {**(node.properties or {}), "id": node.id}


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    norm = math.sqrt(sum(a * a for a in left)) * math.sqrt(sum(b * b for b in right))
    return dot / norm if norm else 0.0


def _contains(tokens: list[str], phrase: list[str]) -> bool:
    return any(tokens[start:start + len(phrase)] == phrase for start in range(len(tokens) - len(phrase) + 1))


def _texts(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if item]
    return [str(value)]


class SqliteGraph:
    async def update_policy_sections(self, updates: list[dict]) -> None:
        async with in_transaction():
            nodes = {
                node.id: node
                for node in await GraphNode.filter(
                    id__in=[update["section_id"] for update in updates], label="PolicySection"
                )
            }
            missing = {update["section_id"] for update in updates} - nodes.keys()
            if missing:
                raise LookupError(f"Policy section {sorted(missing)[0]} no longer exists")
            for update in updates:
                node = nodes[update["section_id"]]
                node.properties = {**(node.properties or {}), "text": update["proposed_text"]}
                node.embedding = update["embedding"]
                await node.save(update_fields=["properties", "embedding"])

    async def schema_visualization(self) -> dict:
        """The labels and relationship types present in the stored graph (the SQLite counterpart of Neo4j's
        db.schema.visualization), with node and relationship counts."""
        labels = {node_id: label for node_id, label in await GraphNode.all().values_list("id", "label")}
        node_counts = Counter(labels.values())
        shapes: Counter[tuple[str, str, str]] = Counter()
        for rel_type, source_id, target_id in await GraphRelationship.all().values_list("rel_type", "source_id", "target_id"):
            if source_id in labels and target_id in labels:
                shapes[(rel_type, labels[source_id], labels[target_id])] += 1
        return {
            "nodes": [
                {"key": label, "label": label, "count": count, "indexes": [], "constraints": []}
                for label, count in sorted(node_counts.items())
            ],
            "relationships": [
                {"type": rel_type, "source": source, "target": target, "count": count}
                for (rel_type, source, target), count in sorted(shapes.items())
            ],
        }

    async def explore(self, limit: int) -> dict:
        rows = await GraphNode.all().order_by("label", "id")
        nodes = [explorer_node(row.label, _props(row), len(row.embedding or [])) for row in rows[:limit]]
        ids = {node["id"] for node in nodes}
        relationships = [
            {"source": source_id, "type": rel_type, "target": target_id}
            for rel_type, source_id, target_id in await GraphRelationship.all().order_by("rel_type", "source_id", "target_id")
            .values_list("rel_type", "source_id", "target_id")
            if source_id in ids and target_id in ids
        ]
        return {"nodes": nodes, "relationships": relationships, "total_nodes": len(rows)}

    async def node_detail(self, node_id: str) -> dict | None:
        node = await GraphNode.get_or_none(id=node_id)
        if node is None:
            return None
        relationships = await GraphRelationship.filter(Q(source_id=node_id) | Q(target_id=node_id)).order_by("rel_type", "id")
        others = await self._nodes_by_id({rel.target_id if rel.source_id == node_id else rel.source_id for rel in relationships})
        neighbours = []
        for rel in relationships:
            outgoing = rel.source_id == node_id
            other = others.get(rel.target_id if outgoing else rel.source_id)
            if other is not None:
                neighbours.append({
                    "type": rel.rel_type,
                    "direction": "out" if outgoing else "in",
                    "node": explorer_node(other.label, _props(other), len(other.embedding or [])),
                })
        return {"node": explorer_node(node.label, _props(node), len(node.embedding or [])), "neighbours": neighbours}

    async def vector_search(
        self, label: str, vector: list[float], limit: int, status: str | None = None
    ) -> list[tuple[str, float]]:
        """Top nodes of a label by similarity, scaled to 0..1 like Neo4j's cosine score. With status, nodes with
        another status are skipped."""
        scored = []
        for node in await GraphNode.filter(label=label):
            if not node.embedding:
                continue
            if status is not None and (node.properties or {}).get("status") != status:
                continue
            scored.append((node.id, round((1 + _cosine(vector, node.embedding)) / 2, 4)))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:limit]

    async def fulltext_sections(self, topic: str, text: str, limit: int) -> list[tuple[str, float]]:
        """BM25 over policy sections for the topic and the obligation text; topic terms count double, like the
        boosted phrase in the Neo4j query."""
        documents = [
            (node.id, _tokens(" ".join(str((node.properties or {}).get(field) or "") for field in SECTION_TEXT_FIELDS)))
            for node in await GraphNode.filter(label="PolicySection")
        ]
        if not documents:
            return []
        weights: Counter[str] = Counter(_tokens(f"{topic} {text}"))
        weights.update(_tokens(topic))

        document_count = len(documents)
        average_length = sum(len(tokens) for _, tokens in documents) / document_count or 1.0
        document_frequency: Counter[str] = Counter()
        for _, tokens in documents:
            document_frequency.update(set(tokens))

        ranked = []
        for node_id, tokens in documents:
            frequencies = Counter(tokens)
            norm = 1 - BM25_B + BM25_B * len(tokens) / average_length
            score = 0.0
            for term, weight in weights.items():
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                idf = math.log(1 + (document_count - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
                score += weight * idf * frequency * (BM25_K1 + 1) / (frequency + BM25_K1 * norm)
            if score > 0:
                ranked.append((node_id, round(score, 4)))
        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:limit]

    async def _nodes_by_id(self, ids) -> dict[str, GraphNode]:
        found: dict[str, GraphNode] = {}
        for chunk in _chunks(list(ids)):
            for node in await GraphNode.filter(id__in=chunk):
                found[node.id] = node
        return found

    async def _relationships(self, ids: list[str]) -> list[GraphRelationship]:
        found: dict[int, GraphRelationship] = {}
        for chunk in _chunks(ids):
            for relationship in await GraphRelationship.filter(Q(source_id__in=chunk) | Q(target_id__in=chunk)):
                found[relationship.id] = relationship
        return [found[key] for key in sorted(found)]

    async def load_seeds(self, seeds: list[tuple[str, str, float, str]]) -> dict[tuple[str, str], EvidenceNode]:
        """seeds holds (label, id, score, method); returns the nodes keyed by (label, id) in seed order."""
        rows = await self._nodes_by_id({node_id for _, node_id, _, _ in seeds})
        nodes: dict[tuple[str, str], EvidenceNode] = {}
        for label, node_id, score, method in seeds:
            row = rows.get(node_id)
            key = (label, node_id)
            if row is not None and row.label == label and key not in nodes:
                props = _props(row)
                nodes[key] = EvidenceNode(label, node_id, title(label, props), snapshot(props), method, score)
        return nodes

    async def expand(
        self,
        nodes: dict[tuple[str, str], EvidenceNode],
        seed_rules: Rules,
        follow_rules: Rules,
        max_rounds: int,
    ) -> None:
        """Adds the nodes reachable along the rules to `nodes` and records every traversed edge on both end nodes."""
        frontier = [(key, seed_rules) for key in nodes]
        edges: set[tuple[str, str, str]] = set()
        for _ in range(max_rounds):
            rules_by_id: dict[str, set[tuple[str, str]]] = defaultdict(set)
            for (label, node_id), rules in frontier:
                if label in rules:
                    rules_by_id[node_id].update(tuple(rule) for rule in rules[label])
            if not rules_by_id:
                break

            relationships = await self._relationships(list(rules_by_id))
            ends = await self._nodes_by_id({end for rel in relationships for end in (rel.source_id, rel.target_id)})
            added: list[tuple[str, str]] = []
            for rel in relationships:
                for source_id, target_id, direction in (
                    (rel.source_id, rel.target_id, "out"),
                    (rel.target_id, rel.source_id, "in"),
                ):
                    if (rel.rel_type, direction) not in rules_by_id.get(source_id, ()):
                        continue
                    target = ends.get(target_id)
                    if target is None:
                        continue
                    start, end = (source_id, target_id) if direction == "out" else (target_id, source_id)
                    edges.add((start, rel.rel_type, end))
                    key = (target.label, target.id)
                    if key not in nodes:
                        props = _props(target)
                        nodes[key] = EvidenceNode(
                            target.label, target.id, title(target.label, props), snapshot(props), "graph",
                            via=f"{start} -{rel.rel_type}-> {end}",
                        )
                        added.append(key)
            frontier = [(key, follow_rules) for key in added]

        attach_edges(nodes, edges)

    async def load_organization(self) -> dict | None:
        node = await GraphNode.filter(label="Organization").order_by("id").first()
        if node is None:
            return None
        props = _props(node)
        return {
            "id": node.id,
            "name": props.get("name"),
            "entity_types": props.get("entity_types"),
            "registrations": props.get("registrations"),
            "description": props.get("description"),
            "entity_aliases": props.get("entity_aliases"),
        }

    async def save_organization_aliases(self, organization_id: str, aliases: list[str]) -> None:
        node = await GraphNode.get_or_none(id=organization_id, label="Organization")
        if node is not None:
            node.properties = {**(node.properties or {}), "entity_aliases": aliases}
            await node.save(update_fields=["properties"])

    async def organization_phrase_scores(self, aliases: list[str], organization_id: str) -> dict[str, float]:
        """Score (the phrase length in words) per lower-cased alias that appears as a phrase in one of the
        organisation's text fields."""
        node = await GraphNode.get_or_none(id=organization_id, label="Organization")
        if node is None:
            return {}
        props = node.properties or {}
        field_tokens = [_tokens(text) for field in ORGANIZATION_TEXT_FIELDS for text in _texts(props.get(field))]
        scores: dict[str, float] = {}
        for alias in aliases:
            phrase = _tokens(alias)
            if phrase and any(_contains(tokens, phrase) for tokens in field_tokens):
                scores[alias.lower()] = float(len(phrase))
        return scores

    async def list_owners(self) -> list[dict]:
        owners = await GraphNode.filter(label="Owner")
        owned: dict[str, list[dict]] = defaultdict(list)
        if owners:
            relationships: dict[int, GraphRelationship] = {}
            for chunk in _chunks([owner.id for owner in owners]):
                for rel in await GraphRelationship.filter(rel_type="OWNED_BY", target_id__in=chunk):
                    relationships[rel.id] = rel
            sources = await self._nodes_by_id({rel.source_id for rel in relationships.values()})
            for rel in relationships.values():
                source = sources.get(rel.source_id)
                if source is not None:
                    owned[rel.target_id].append({"label": source.label, "id": source.id})
        owners.sort(key=lambda owner: (owner.properties or {}).get("name") or "")
        return [
            {**snapshot(_props(owner)), "owns": sorted(owned[owner.id], key=lambda item: item["id"])}
            for owner in owners
        ]

    async def get_owner(self, owner_id: str) -> dict | None:
        node = await GraphNode.get_or_none(id=owner_id, label="Owner")
        return snapshot(_props(node)) if node is not None else None
