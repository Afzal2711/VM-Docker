"""The administrator's knowledge-graph explorer and knowledge-source pages, against the SQLite graph store."""

import pytest

from database.models.company_graph import GraphNode, GraphRelationship

POLICY = {"id": "POL-1", "title": "Information Security Policy"}
SECTION = {"id": "SEC-1", "breadcrumb": "Information Security Policy > 4 Access > 4.1 Reviews", "text": "Access is reviewed every quarter.", "status": "approved"}
CONTROL = {"id": "CTL-1", "name": "Quarterly access review", "description": "Managers certify access.", "status": "operating"}
NODES = [("Policy", POLICY), ("PolicySection", SECTION), ("Control", CONTROL)]
RELATIONSHIPS = [("HAS_SECTION", "POL-1", "SEC-1"), ("ENFORCED_BY", "SEC-1", "CTL-1")]


@pytest.fixture
def graph(client):
    async def seed():
        for label, props in NODES:
            await GraphNode.create(id=props["id"], label=label, properties=props, embedding=[0.1, 0.2, 0.3] if label != "Policy" else None)
        for rel_type, source, target in RELATIONSHIPS:
            await GraphRelationship.create(rel_type=rel_type, source_id=source, target_id=target)

    async def clear():
        await GraphRelationship.all().delete()
        await GraphNode.all().delete()

    client.portal.call(seed)
    yield
    client.portal.call(clear)


@pytest.mark.parametrize("path", [
    "/api/graph/schema", "/api/graph/explore", "/api/graph/nodes/SEC-1",
    "/api/sources", "/api/sources/policy-handbook/chunks", "/api/sources/policy-handbook/document", "/api/sources/policy-handbook/file",
])
def test_explorer_and_sources_are_for_administrators_only(client, officer, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=officer).status_code == 403


def test_schema_lists_labels_with_counts_and_relationship_shapes(client, admin, graph):
    body = client.get("/api/graph/schema", headers=admin).json()
    assert body["store"] == "sqlite"
    counts = {node["label"]: node["count"] for node in body["nodes"]}
    assert counts == {"Policy": 1, "PolicySection": 1, "Control": 1}
    keys = {node["key"]: node["label"] for node in body["nodes"]}
    shapes = {(rel["type"], keys[rel["source"]], keys[rel["target"]]) for rel in body["relationships"]}
    assert shapes == {("HAS_SECTION", "Policy", "PolicySection"), ("ENFORCED_BY", "PolicySection", "Control")}


def test_explore_returns_nodes_without_embeddings_and_reports_truncation(client, admin, graph):
    body = client.get("/api/graph/explore?limit=2", headers=admin).json()
    assert body["total_nodes"] == 3
    assert body["truncated"] is True
    assert len(body["nodes"]) == 2
    assert all("embedding" not in node["properties"] for node in body["nodes"])
    everything = client.get("/api/graph/explore", headers=admin).json()
    assert everything["truncated"] is False
    section = next(node for node in everything["nodes"] if node["id"] == "SEC-1")
    assert section["embedded"] is True and section["dimensions"] == 3
    assert section["properties"]["text"] == SECTION["text"]
    assert len(everything["relationships"]) == 2


def test_node_detail_lists_neighbours_in_both_directions(client, admin, graph):
    body = client.get("/api/graph/nodes/SEC-1", headers=admin).json()
    assert body["node"]["title"] == SECTION["breadcrumb"]
    seen = {(item["type"], item["direction"], item["node"]["id"]) for item in body["neighbours"]}
    assert seen == {("HAS_SECTION", "in", "POL-1"), ("ENFORCED_BY", "out", "CTL-1")}
    assert client.get("/api/graph/nodes/NOPE", headers=admin).status_code == 404


def test_sources_describe_the_real_documents_and_what_was_indexed(client, admin, graph):
    sources = {item["id"]: item for item in client.get("/api/sources", headers=admin).json()}
    assert set(sources) == {"policy-handbook", "control-register"}
    handbook = sources["policy-handbook"]
    assert handbook["kind"] == "pdf" and handbook["size_bytes"] > 0
    assert handbook["chunk_count"] == 2 and handbook["embedded_count"] == 1
    assert sources["control-register"]["chunk_count"] == 1


def test_source_chunks_carry_the_text_that_was_indexed(client, admin, graph):
    body = client.get("/api/sources/policy-handbook/chunks", headers=admin).json()
    section = next(chunk for chunk in body["chunks"] if chunk["id"] == "SEC-1")
    assert SECTION["text"] in section["content"]
    assert section["embedded"] is True
    assert section["embedding_text"]
    assert section["properties"]["status"] == "approved"


def test_whole_documents_and_originals_can_be_read(client, admin):
    pdf = client.get("/api/sources/policy-handbook/document", headers=admin).json()
    assert pdf["pages"] and all({"page", "text"} <= set(page) for page in pdf["pages"])
    sheet = client.get("/api/sources/control-register/document", headers=admin).json()
    assert sheet["sheets"] and sheet["sheets"][0]["header"]
    original = client.get("/api/sources/policy-handbook/file", headers=admin)
    assert original.status_code == 200 and original.content.startswith(b"%PDF")


def test_unknown_source_is_not_found(client, admin):
    assert client.get("/api/sources/nope/chunks", headers=admin).status_code == 404
    assert client.get("/api/sources/nope/document", headers=admin).status_code == 404
    assert client.get("/api/sources/nope/file", headers=admin).status_code == 404
