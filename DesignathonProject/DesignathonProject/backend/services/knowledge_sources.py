"""The company documents that ground gap analysis, and what was indexed from them.

Two documents feed the knowledge graph: the policy handbook (PDF), which yields the organisation, policy domains,
policies, policy sections, systems and owners, and the control register (Excel), which yields the controls. For each
the administrator can see the chunks that were indexed (with the text that was embedded) and the whole document.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from openpyxl import load_workbook

from config import settings
from services import embedding_service
from services.graph_explorer_service import all_nodes, store_name
from services.graph_file_service import load_graph

MAX_SHEET_ROWS = 500
CONTENT_PROPERTIES = ("text", "description", "role")


class UnknownSourceError(LookupError):
    pass


@dataclass(frozen=True)
class SourceSpec:
    id: str
    type: str
    kind: str  # "pdf" or "sheet"
    labels: tuple[str, ...]

    @property
    def path(self) -> Path:
        return settings.handbook_pdf_path if self.kind == "pdf" else settings.control_register_path


SOURCES = {
    "policy-handbook": SourceSpec(
        "policy-handbook", "Policy handbook", "pdf",
        ("Organization", "PolicyDomain", "Policy", "PolicySection", "System", "Owner"),
    ),
    "control-register": SourceSpec("control-register", "Control register", "sheet", ("Control",)),
}


def _spec(source_id: str) -> SourceSpec:
    try:
        return SOURCES[source_id]
    except KeyError as error:
        raise UnknownSourceError(f"Unknown knowledge source {source_id}") from error


def _extraction_metadata() -> dict:
    try:
        return load_graph(settings.extracted_graph_path).get("metadata", {})
    except (OSError, ValueError):
        return {}


def _content(node: dict) -> str:
    properties = node["properties"]
    for key in CONTENT_PROPERTIES:
        if properties.get(key):
            return str(properties[key])
    return str(node["title"] or "")


def _embedding_text(node: dict) -> str | None:
    if node["label"] not in embedding_service.EMBEDDED_LABELS:
        return None
    try:
        return embedding_service.node_embedding_text(node["label"], node["properties"])
    except KeyError:
        return None


def _chunk(node: dict) -> dict:
    return {
        "id": node["id"],
        "label": node["label"],
        "title": node["title"],
        "content": _content(node),
        "embedding_text": _embedding_text(node),
        "embedded": node["embedded"],
        "dimensions": node["dimensions"],
        "properties": node["properties"],
    }


def _status(spec: SourceSpec, nodes: list[dict]) -> str:
    if not nodes:
        return "Not indexed"
    wanted = [node for node in nodes if node["label"] in embedding_service.EMBEDDED_LABELS]
    return "Indexed" if all(node["embedded"] for node in wanted) else "Needs re-index"


def _updated(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def _reference(spec: SourceSpec, metadata: dict) -> tuple[str | None, str | None]:
    info = metadata if spec.kind == "pdf" else metadata.get("control_register", {})
    return info.get("document_reference"), info.get("version")


def _page_count(spec: SourceSpec) -> int | None:
    if spec.kind != "pdf":
        return None
    with pymupdf.open(spec.path) as document:
        return document.page_count


async def list_sources() -> list[dict]:
    nodes = await all_nodes()
    metadata = _extraction_metadata()
    sources = []
    for spec in SOURCES.values():
        if not spec.path.is_file():
            continue
        own = [node for node in nodes if node["label"] in spec.labels]
        reference, version = _reference(spec, metadata)
        sources.append({
            "id": spec.id,
            "name": spec.path.name,
            "type": spec.type,
            "kind": spec.kind,
            "size_bytes": spec.path.stat().st_size,
            "updated_at": _updated(spec.path),
            "document_reference": reference,
            "version": version,
            "pages": _page_count(spec),
            "store": store_name(),
            "status": _status(spec, own),
            "chunk_count": len(own),
            "embedded_count": sum(1 for node in own if node["embedded"]),
            "dimensions": next((node["dimensions"] for node in own if node["dimensions"]), None),
            "labels": [
                {"label": label, "count": sum(1 for node in own if node["label"] == label)}
                for label in spec.labels
                if any(node["label"] == label for node in own)
            ],
        })
    return sources


async def source_chunks(source_id: str) -> dict:
    spec = _spec(source_id)
    chunks = [_chunk(node) for node in await all_nodes() if node["label"] in spec.labels]
    rank = {label: position for position, label in enumerate(spec.labels)}
    chunks.sort(key=lambda chunk: rank[chunk["label"]])
    return {"id": spec.id, "name": spec.path.name, "store": store_name(), "chunks": chunks}


def _pdf_pages(path: Path) -> list[dict]:
    with pymupdf.open(path) as document:
        return [{"page": number, "text": page.get_text().strip()} for number, page in enumerate(document, start=1)]


def _sheets(path: Path) -> list[dict]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = []
        for sheet in workbook:
            rows = [
                ["" if value is None else str(value) for value in row]
                for row in sheet.iter_rows(values_only=True, max_row=MAX_SHEET_ROWS + 1)
            ]
            sheets.append({"name": sheet.title, "header": rows[0] if rows else [], "rows": rows[1:]})
        return sheets
    finally:
        workbook.close()


def source_document(source_id: str) -> dict:
    """The whole document as text: every PDF page, or every worksheet row."""
    spec = _spec(source_id)
    if not spec.path.is_file():
        raise UnknownSourceError(f"The file of {source_id} is missing")
    body = {"pages": _pdf_pages(spec.path)} if spec.kind == "pdf" else {"sheets": _sheets(spec.path)}
    return {"id": spec.id, "name": spec.path.name, "kind": spec.kind, **body}


def source_file(source_id: str) -> Path:
    spec = _spec(source_id)
    if not spec.path.is_file():
        raise UnknownSourceError(f"The file of {source_id} is missing")
    return spec.path
