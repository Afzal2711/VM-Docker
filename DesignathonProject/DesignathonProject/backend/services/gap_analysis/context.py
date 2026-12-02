"""Renders an obligation's retrieved evidence into the text block sent to the LLM and stored with the verdict.

The rendering depends only on the node snapshots and their links (not on retrieval scores or order), so its
hash changes exactly when the company data behind a verdict changes.
"""

import hashlib

from services.company_graph.nodes import EvidenceNode

LABEL_ORDER = {"Policy": 0, "PolicySection": 1, "Control": 2, "System": 3, "Owner": 4}


def _render_value(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _render_node(node: EvidenceNode) -> str:
    lines = [f"[{node.label} {node.id}]" + (f" {node.title}" if node.title else "")]
    lines += [f"  {key}: {_render_value(value)}" for key, value in node.snapshot.items() if key != "id"]
    if node.relationships:
        lines.append("  links: " + "; ".join(f"{edge['from']} -{edge['type']}-> {edge['to']}" for edge in node.relationships))
    return "\n".join(lines)


def render_evidence(nodes: list[EvidenceNode]) -> str:
    ordered = sorted(nodes, key=lambda node: (LABEL_ORDER.get(node.label, len(LABEL_ORDER)), node.id))
    return "\n\n".join(_render_node(node) for node in ordered)


def context_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
