"""Graph-specific embedding helpers: which nodes are embedded and the text used for each.

Every kind of node is embedded, so the whole graph is searchable by meaning. Retrieval for gap analysis and the
assistant only searches policy sections, controls and systems (see company_graph.search); the other embeddings
are stored with the nodes and are not part of those searches.
"""

EMBEDDED_LABELS = ("Organization", "PolicyDomain", "Policy", "PolicySection", "Control", "System", "Owner")


def node_embedding_text(label: str, props: dict) -> str:
    if label == "Organization":
        return f'{props["name"]}. Regulated as: {", ".join(props["entity_types"])}. {props["description"]}'
    if label == "PolicyDomain":
        return f'{props["name"]}: {props["description"]}'
    if label == "Policy":
        return (
            f'{props["policy_no"]} {props["title"]}. Version {props["version"]}, effective {props["effective_date"]}, '
            f'reviewed {props["review_cycle"].lower()}, approved by {props["approved_by"]}'
        )
    if label == "PolicySection":
        return f'{props["breadcrumb"]}: {props["text"]}'
    if label == "Control":
        return f'{props["id"]} {props["name"]}: {props["description"]}'
    if label == "System":
        stores_pii = "Yes" if props["stores_pii"] else "No"
        return f'{props["name"]} ({props["category"]}): {props["description"]}. Stores PII: {stores_pii}'
    if label == "Owner":
        return f'{props["name"]}, {props["role"]}, {props["department"]} department'
    raise ValueError(f"No embedding text defined for label {label}")
