"""Ingests the extracted company graph into SQLite, used when NEO4J_FLAG is false.

Nodes are upserted by id (properties merged, like Neo4j's `SET n += properties`), relationships are added when
missing, and the embedding of each searchable node is stored on its row. Validation happens before this is called.
"""

from collections import Counter, defaultdict

from tortoise.transactions import in_transaction

from database.models.company_graph import GraphNode, GraphRelationship
from services import embedding_service
from utils.embedding_model import get_embedding_model


async def _embed(graph: dict) -> dict[str, list[float]]:
    nodes_by_label: dict[str, list[dict]] = defaultdict(list)
    for node in graph["nodes"]:
        if node["label"] in embedding_service.EMBEDDED_LABELS:
            nodes_by_label[node["label"]].append(node)

    vectors: dict[str, list[float]] = {}
    for label, nodes in nodes_by_label.items():
        texts = [embedding_service.node_embedding_text(label, node["properties"]) for node in nodes]
        for node, vector in zip(nodes, await get_embedding_model().aembed(texts)):
            vectors[node["id"]] = list(vector)
    return vectors


async def ingest_graph(graph: dict, reset: bool = False, embed: bool = True) -> dict:
    vectors = await _embed(graph) if embed else {}

    async with in_transaction():
        if reset:
            await GraphRelationship.all().delete()
            await GraphNode.all().delete()

        existing = {row.id: row for row in await GraphNode.all()}
        created: list[GraphNode] = []
        updated: list[GraphNode] = []
        for node in graph["nodes"]:
            row = existing.get(node["id"])
            if row is None:
                row = GraphNode(
                    id=node["id"], label=node["label"], properties=dict(node["properties"]),
                    embedding=vectors.get(node["id"]),
                )
                existing[node["id"]] = row
                created.append(row)
            else:
                row.label = node["label"]
                row.properties = {**(row.properties or {}), **node["properties"]}
                if node["id"] in vectors:
                    row.embedding = vectors[node["id"]]
                if row not in created:
                    updated.append(row)
        if created:
            await GraphNode.bulk_create(created)
        if updated:
            await GraphNode.bulk_update(updated, fields=["label", "properties", "embedding"])

        known = set(await GraphRelationship.all().values_list("rel_type", "source_id", "target_id"))
        new_relationships = []
        for rel in graph["relationships"]:
            key = (rel["type"], rel["from"], rel["to"])
            if key not in known:
                known.add(key)
                new_relationships.append(GraphRelationship(rel_type=key[0], source_id=key[1], target_id=key[2]))
        if new_relationships:
            await GraphRelationship.bulk_create(new_relationships)

    summary = await get_graph_summary()
    summary["embedded_nodes"] = len(vectors)
    summary["reset"] = reset
    return summary


async def get_graph_summary() -> dict:
    labels = Counter(await GraphNode.all().values_list("label", flat=True))
    rel_types = Counter(await GraphRelationship.all().values_list("rel_type", flat=True))
    nodes = dict(sorted(labels.items()))
    relationships = dict(sorted(rel_types.items()))
    return {
        "store": "sqlite",
        "nodes": nodes,
        "relationships": relationships,
        "total_nodes": sum(nodes.values()),
        "total_relationships": sum(relationships.values()),
    }
