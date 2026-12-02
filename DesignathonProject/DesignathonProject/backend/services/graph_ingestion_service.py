from collections import defaultdict

from config import settings
from database.neo4j_client import get_session
from services import embedding_service
from services.company_graph import sqlite_ingestion
from services.graph_file_service import load_graph, load_schema
from utils.embedding_model import get_embedding_model

VECTOR_INDEXES = {
    "Organization": "organization_vec",
    "PolicySection": "policy_section_vec",
    "Control": "control_vec",
    "System": "system_vec",
}
FULLTEXT_INDEXES = {
    "policy_section_text": ("PolicySection", ["title", "text"]),
    "organization_text": ("Organization", ["name", "entity_types", "entity_aliases", "description"]),
}


class GraphValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} validation error(s): " + "; ".join(errors[:10]))
        self.errors = errors


def validate_graph(graph: dict, schema: dict) -> None:
    errors: list[str] = []
    allowed_labels = set(schema["node_labels"])
    allowed_rels = {rel["type"]: rel for rel in schema["relationships"]}

    labels_by_id: dict[str, str] = {}
    for node in graph["nodes"]:
        if node["label"] not in allowed_labels:
            errors.append(f"Node {node['id']} has unknown label {node['label']}")
        if node["id"] in labels_by_id:
            errors.append(f"Duplicate node id {node['id']}")
        if node["properties"].get("id") != node["id"]:
            errors.append(f"Node {node['id']} properties.id does not match its id")
        labels_by_id[node["id"]] = node["label"]

    for rel in graph["relationships"]:
        rule = allowed_rels.get(rel["type"])
        if rule is None:
            errors.append(f"Unknown relationship type {rel['type']}")
            continue
        start_label = labels_by_id.get(rel["from"])
        end_label = labels_by_id.get(rel["to"])
        if start_label is None or end_label is None:
            errors.append(f"{rel['type']} {rel['from']} -> {rel['to']} references a missing node")
        elif start_label not in rule["from"] or end_label not in rule["to"]:
            errors.append(f"{rel['type']} not allowed from {start_label} to {end_label} ({rel['from']} -> {rel['to']})")

    if errors:
        raise GraphValidationError(errors)


async def _run(session, query: str, **params) -> None:
    result = await session.run(query, **params)
    await result.consume()


async def _create_constraints_and_indexes(session, labels: list[str]) -> None:
    for label in labels:
        await _run(
            session,
            f"CREATE CONSTRAINT {label.lower()}_id_unique IF NOT EXISTS "
            f"FOR (n:`{label}`) REQUIRE n.id IS UNIQUE",
        )
    for index_name, (label, properties) in FULLTEXT_INDEXES.items():
        existing = await session.run(
            "SHOW FULLTEXT INDEXES YIELD name, properties WHERE name = $name RETURN properties", name=index_name
        )
        record = await existing.single()
        if record is not None and list(record["properties"]) != properties:
            await _run(session, f"DROP INDEX {index_name}")
        fields = ", ".join(f"n.{prop}" for prop in properties)
        await _run(
            session,
            f"CREATE FULLTEXT INDEX {index_name} IF NOT EXISTS FOR (n:`{label}`) ON EACH [{fields}]",
        )


async def _create_vector_indexes(session, dimensions: int) -> None:
    for label, index_name in VECTOR_INDEXES.items():
        await _run(
            session,
            f"CREATE VECTOR INDEX {index_name} IF NOT EXISTS "
            f"FOR (n:`{label}`) ON (n.embedding) "
            "OPTIONS {indexConfig: {"
            f"`vector.dimensions`: {int(dimensions)}, "
            "`vector.similarity_function`: 'cosine'}}",
        )


async def _write_embeddings(session, graph: dict) -> int:
    rows_by_label: dict[str, list[dict]] = defaultdict(list)
    for node in graph["nodes"]:
        if node["label"] in embedding_service.EMBEDDED_LABELS:
            rows_by_label[node["label"]].append(node)

    count = 0
    for label, nodes in rows_by_label.items():
        texts = [embedding_service.node_embedding_text(label, node["properties"]) for node in nodes]
        vectors = await get_embedding_model().aembed(texts)
        rows = [{"id": node["id"], "embedding": vector} for node, vector in zip(nodes, vectors)]
        await _run(
            session,
            f"UNWIND $rows AS row MATCH (n:`{label}` {{id: row.id}}) SET n.embedding = row.embedding",
            rows=rows,
        )
        count += len(rows)
    return count


async def ingest_graph(graph: dict, schema: dict, reset: bool = False, embed: bool = True) -> dict:
    """Validates the graph, then writes it to Neo4j (NEO4J_FLAG true) or to SQLite (NEO4J_FLAG false)."""
    validate_graph(graph, schema)
    if not settings.neo4j_flag:
        return await sqlite_ingestion.ingest_graph(graph, reset=reset, embed=embed)
    labels_by_id = {node["id"]: node["label"] for node in graph["nodes"]}

    nodes_by_label: dict[str, list[dict]] = defaultdict(list)
    for node in graph["nodes"]:
        nodes_by_label[node["label"]].append({"id": node["id"], "properties": node["properties"]})

    rels_by_shape: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for rel in graph["relationships"]:
        shape = (rel["type"], labels_by_id[rel["from"]], labels_by_id[rel["to"]])
        rels_by_shape[shape].append({"src": rel["from"], "dst": rel["to"]})

    embedded = 0
    async with get_session() as session:
        if reset:
            await _run(session, "MATCH (n) DETACH DELETE n")

        await _create_constraints_and_indexes(session, schema["node_labels"])

        for label, rows in nodes_by_label.items():
            await _run(
                session,
                f"UNWIND $rows AS row MERGE (n:`{label}` {{id: row.id}}) SET n += row.properties",
                rows=rows,
            )

        for (rel_type, start_label, end_label), rows in rels_by_shape.items():
            await _run(
                session,
                f"UNWIND $rows AS row "
                f"MATCH (a:`{start_label}` {{id: row.src}}) "
                f"MATCH (b:`{end_label}` {{id: row.dst}}) "
                f"MERGE (a)-[:`{rel_type}`]->(b)",
                rows=rows,
            )

        if embed:
            embedded = await _write_embeddings(session, graph)
            await _create_vector_indexes(session, get_embedding_model().dimension)

    summary = await get_graph_summary()
    summary["embedded_nodes"] = embedded
    summary["reset"] = reset
    return summary


async def get_graph_summary() -> dict:
    if not settings.neo4j_flag:
        return await sqlite_ingestion.get_graph_summary()
    async with get_session() as session:
        node_result = await session.run(
            "MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS count ORDER BY label"
        )
        nodes = {record["label"]: record["count"] async for record in node_result}
        rel_result = await session.run(
            "MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY type"
        )
        relationships = {record["type"]: record["count"] async for record in rel_result}

    return {
        "store": "neo4j",
        "nodes": nodes,
        "relationships": relationships,
        "total_nodes": sum(nodes.values()),
        "total_relationships": sum(relationships.values()),
    }


async def ingest_if_empty() -> dict | None:
    """Loads the extracted company graph when the active store has no nodes, so gap analysis always has evidence.

    Returns the ingestion summary, or None when the store already had a graph or no extracted graph exists.
    """
    if (await get_graph_summary())["total_nodes"] or not settings.extracted_graph_path.exists():
        return None
    graph = load_graph(settings.extracted_graph_path)
    return await ingest_graph(graph, load_schema(settings.graph_schema_path))
