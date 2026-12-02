import re


def _normalize(value):
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value).strip()
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


def compare_graphs(expected: dict, actual: dict) -> list[str]:
    """Returns human-readable differences between two graphs; empty when they match."""
    differences: list[str] = []

    expected_nodes = {node["id"]: node for node in expected["nodes"]}
    actual_nodes = {node["id"]: node for node in actual["nodes"]}

    for node_id in sorted(expected_nodes.keys() - actual_nodes.keys()):
        differences.append(f"Missing node: {node_id}")
    for node_id in sorted(actual_nodes.keys() - expected_nodes.keys()):
        differences.append(f"Unexpected node: {node_id}")

    for node_id in sorted(expected_nodes.keys() & actual_nodes.keys()):
        want, got = expected_nodes[node_id], actual_nodes[node_id]
        if want["label"] != got["label"]:
            differences.append(f"{node_id}: label {got['label']!r} != expected {want['label']!r}")
        for key in sorted(want["properties"].keys() | got["properties"].keys()):
            want_value = _normalize(want["properties"].get(key))
            got_value = _normalize(got["properties"].get(key))
            if want_value != got_value:
                differences.append(f"{node_id}.{key}: {got_value!r} != expected {want_value!r}")

    def rel_keys(graph: dict) -> set[tuple[str, str, str]]:
        return {(rel["type"], rel["from"], rel["to"]) for rel in graph["relationships"]}

    expected_rels, actual_rels = rel_keys(expected), rel_keys(actual)
    for rel in sorted(expected_rels - actual_rels):
        differences.append(f"Missing relationship: ({rel[1]})-[:{rel[0]}]->({rel[2]})")
    for rel in sorted(actual_rels - expected_rels):
        differences.append(f"Unexpected relationship: ({rel[1]})-[:{rel[0]}]->({rel[2]})")

    return differences
