"""Vector search, node loading and rule-based graph expansion over the Neo4j company graph.

Expansion rules are (relationship type, direction) pairs per node label: seed rules apply to the nodes found by
search, follow rules to the nodes reached by expansion.
"""

from services.company_graph.nodes import EvidenceNode, snapshot, title

VECTOR_INDEXES = {"PolicySection": "policy_section_vec", "Control": "control_vec", "System": "system_vec"}
STATUS_OVERSAMPLING = 3

Rule = tuple[str, str]
Rules = dict[str, list[Rule]]

_EXPAND_QUERY = """
UNWIND $sources AS source
MATCH (n) WHERE n.id = source.id AND source.label IN labels(n)
MATCH (n)-[r]-(m)
WHERE [type(r), CASE WHEN startNode(r) = n THEN 'out' ELSE 'in' END] IN source.rules
RETURN source.label AS source_label, source.id AS source_id, type(r) AS rel, startNode(r) = n AS outgoing,
       labels(m)[0] AS label, properties(m) AS props
"""


async def vector_search(
    session, label: str, vector: list[float], limit: int, status: str | None = None
) -> list[tuple[str, float]]:
    """Top nodes of a label by similarity. With status, nodes with another status are skipped; the index is
    oversampled so that filtering still leaves up to `limit` hits."""
    if status is None:
        query = (
            f"MATCH (n:`{label}`) SEARCH n IN (VECTOR INDEX {VECTOR_INDEXES[label]} FOR $vector LIMIT {int(limit)}) "
            "SCORE AS score RETURN n.id AS id, score"
        )
    else:
        query = (
            f"MATCH (n:`{label}`) SEARCH n IN (VECTOR INDEX {VECTOR_INDEXES[label]} FOR $vector "
            f"LIMIT {int(limit) * STATUS_OVERSAMPLING}) SCORE AS score "
            f"WITH n, score WHERE n.status = $status RETURN n.id AS id, score ORDER BY score DESC LIMIT {int(limit)}"
        )
    result = await session.run(query, vector=vector, status=status)
    return [(record["id"], round(float(record["score"]), 4)) async for record in result]


async def load_seeds(session, seeds: list[tuple[str, str, float, str]]) -> dict[tuple[str, str], EvidenceNode]:
    """seeds holds (label, id, score, method); returns the nodes keyed by (label, id) in seed order."""
    result = await session.run(
        "UNWIND $seeds AS seed MATCH (n) WHERE n.id = seed.id AND seed.label IN labels(n) "
        "RETURN seed.label AS label, n.id AS id, properties(n) AS props",
        seeds=[{"label": label, "id": node_id} for label, node_id, _, _ in seeds],
    )
    props_by_key = {(record["label"], record["id"]): record["props"] async for record in result}
    nodes: dict[tuple[str, str], EvidenceNode] = {}
    for label, node_id, score, method in seeds:
        key = (label, node_id)
        if key in props_by_key and key not in nodes:
            props = props_by_key[key]
            nodes[key] = EvidenceNode(label, node_id, title(label, props), snapshot(props), method, score)
    return nodes


async def expand(
    session,
    nodes: dict[tuple[str, str], EvidenceNode],
    seed_rules: Rules,
    follow_rules: Rules,
    max_rounds: int,
) -> None:
    """Adds the nodes reachable along the rules to `nodes` and records every traversed edge on both end nodes."""
    frontier = [(key, seed_rules) for key in nodes]
    edges: set[tuple[str, str, str]] = set()
    for _ in range(max_rounds):
        sources = [
            {"label": label, "id": node_id, "rules": [list(rule) for rule in rules[label]]}
            for (label, node_id), rules in frontier
            if label in rules
        ]
        if not sources:
            break
        result = await session.run(_EXPAND_QUERY, sources=sources)
        added: list[tuple[str, str]] = []
        async for record in result:
            source_id, label, props = record["source_id"], record["label"], record["props"]
            target_id = props.get("id")
            if target_id is None:
                continue
            start, end = (source_id, target_id) if record["outgoing"] else (target_id, source_id)
            edges.add((start, record["rel"], end))
            key = (label, target_id)
            if key not in nodes:
                nodes[key] = EvidenceNode(
                    label, target_id, title(label, props), snapshot(props), "graph",
                    via=f"{start} -{record['rel']}-> {end}",
                )
                added.append(key)
        frontier = [(key, follow_rules) for key in added]

    attach_edges(nodes, edges)


def attach_edges(nodes: dict[tuple[str, str], EvidenceNode], edges: set[tuple[str, str, str]]) -> None:
    """Records every (from, relationship type, to) edge on both of its end nodes, in a stable order."""
    by_id: dict[str, list[EvidenceNode]] = {}
    for node in nodes.values():
        by_id.setdefault(node.id, []).append(node)
    for start, rel, end in sorted(edges):
        edge = {"type": rel, "from": start, "to": end}
        for node_id in (start, end):
            for node in by_id.get(node_id, []):
                if edge not in node.relationships:
                    node.relationships.append(edge)
