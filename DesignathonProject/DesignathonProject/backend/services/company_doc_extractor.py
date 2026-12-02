"""Extracts the company graph from the policy handbook PDF and the control register XLSX.

The handbook is read layout-aware: bold lines are headings, plain lines are body text or
"Label: value" document-control fields, and annexure tables are read with table detection.
Relationships are inferred the way a reader would infer them: section cross-references from
"Section N of ..." phrases, governed systems from application names mentioned in a section,
and owners from role titles resolved against the Roles and Responsibilities annexure.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import pymupdf
from openpyxl import load_workbook

from services.company_document_generator import (
    APPLICATION_DETAILS_COLUMNS,
    APPLICATION_INVENTORY_COLUMNS,
    CONTROL_REGISTER_COLUMNS,
    CONTROL_REGISTER_SHEET,
    DOCUMENT_CONTROL_SHEET,
    LIST_SEPARATOR,
    ROLES_COLUMNS,
)

PAGE_FURNITURE_MAX_FONT_SIZE = 8.5
BODY_MIN_FONT_SIZE = 8.75

STANDALONE_HEADINGS = {
    "Document Control": "doc_control",
    "Contents": "contents",
    "Corporate Information": "corporate",
    "Annexure A: Application Register": "annexure",
    "A.1 Application Inventory": "annexure",
    "A.2 Application Descriptions and Dependencies": "annexure",
    "Annexure B: Roles and Responsibilities": "annexure",
}

CHAPTER_HEADING = re.compile(r"^Chapter (?P<no>\d+): (?P<name>.+)$")
SECTION_HEADING = re.compile(r"^(?P<no>\d+(?:\.\d+)*) (?P<title>.+)$")
SEBI_REGISTRATION = re.compile(r"^SEBI registration \((?P<type>[^)]+)\): (?P<number>.+)$")
REFERENCE_OTHER = re.compile(r"Section (\d+(?:\.\d+)*) of the [^()]+? \((AS/[A-Z]+/\d+)\)")
REFERENCE_THIS = re.compile(r"Section (\d+(?:\.\d+)*) of this policy")
CONTROL_POLICY_REFERENCE = re.compile(r"^(AS/[A-Z]+/\d+) s\.(\d+(?:\.\d+)*)$")

FIELD_LABELS = {
    "doc_control": ["Document reference", "Version", "Date of issue", "Approved by", "Classification", "Related document"],
    "corporate": ["Registered name", "Corporate Identity Number", "Registered office", "Primary hosting", "Business"],
    "policy": ["Policy reference", "Version", "Effective date", "Review frequency", "Policy owner", "Approved by"],
}


class ExtractionError(ValueError):
    pass


@dataclass
class _Line:
    text: str
    bold: bool
    size: float


@dataclass
class _Block:
    kind: str
    heading: str
    body: list[str] = field(default_factory=list)
    fields: dict[str, str] = field(default_factory=dict)
    registrations: list[tuple[str, str]] = field(default_factory=list)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _iso_from_long_date(value: str) -> str:
    return datetime.strptime(value, "%d %B %Y").date().isoformat()


def _policy_code(reference: str) -> str:
    return reference.split("/")[1]


def _policy_id(reference: str) -> str:
    _, code, number = reference.split("/")
    return f"POL-{code}-{number}"


def _inside(bbox: tuple, rect) -> bool:
    x = (bbox[0] + bbox[2]) / 2
    y = (bbox[1] + bbox[3]) / 2
    return rect.x0 <= x <= rect.x1 and rect.y0 <= y <= rect.y1


def _read_pdf(pdf_path: Path) -> tuple[list[_Line], list[list[str]]]:
    lines: list[_Line] = []
    table_rows: list[list[str]] = []
    with pymupdf.open(pdf_path) as document:
        for page in document:
            tables = page.find_tables().tables
            for table in tables:
                table_rows.extend([[_clean(cell) for cell in row] for row in table.extract()])
            table_rects = [pymupdf.Rect(table.bbox) for table in tables]

            for block in page.get_text("dict")["blocks"]:
                if block.get("type") != 0:
                    continue
                for line in block["lines"]:
                    spans = [span for span in line["spans"] if span["text"].strip()]
                    if not spans:
                        continue
                    size = max(span["size"] for span in spans)
                    if size <= PAGE_FURNITURE_MAX_FONT_SIZE or any(_inside(line["bbox"], rect) for rect in table_rects):
                        continue
                    lines.append(_Line(
                        text=_clean("".join(span["text"] for span in line["spans"])),
                        bold=all("Bold" in span["font"] for span in spans),
                        size=round(size, 1),
                    ))
    return lines, table_rows


def _merge_wrapped_headings(lines: list[_Line]) -> list[_Line]:
    merged: list[_Line] = []
    for line in lines:
        previous = merged[-1] if merged else None
        continues_heading = (
            line.bold
            and previous is not None
            and previous.bold
            and previous.size == line.size
            and previous.text not in STANDALONE_HEADINGS
            and not CHAPTER_HEADING.match(line.text)
            and not SECTION_HEADING.match(line.text)
        )
        if continues_heading:
            previous.text = f"{previous.text} {line.text}"
        else:
            merged.append(_Line(line.text, line.bold, line.size))
    return merged


def _parse_blocks(lines: list[_Line]) -> list[_Block]:
    blocks: list[_Block] = []
    current: _Block | None = None
    open_field: str | None = None
    in_chapter = False

    for line in _merge_wrapped_headings(lines):
        if line.bold:
            if line.text in STANDALONE_HEADINGS:
                kind = STANDALONE_HEADINGS[line.text]
                in_chapter = in_chapter and kind != "annexure"
            elif CHAPTER_HEADING.match(line.text):
                kind, in_chapter = "chapter", True
            elif in_chapter and SECTION_HEADING.match(line.text):
                kind = "section"
            elif in_chapter:
                kind = "policy"
            elif blocks:
                raise ExtractionError(f"Unrecognised heading in handbook: {line.text!r}")
            else:
                continue
            current, open_field = _Block(kind=kind, heading=line.text), None
            blocks.append(current)
            continue

        if current is None or line.size < BODY_MIN_FONT_SIZE:
            continue

        if current.kind == "corporate":
            registration = SEBI_REGISTRATION.match(line.text)
            if registration:
                current.registrations.append((registration["type"], registration["number"]))
                open_field = None
                continue

        label = next(
            (name for name in FIELD_LABELS.get(current.kind, []) if line.text.startswith(f"{name}:")),
            None,
        )
        if label is not None:
            current.fields[label] = line.text[len(label) + 1:].strip()
            open_field = label
        elif open_field is not None:
            current.fields[open_field] = f"{current.fields[open_field]} {line.text}"
        else:
            current.body.append(line.text)

    return blocks


def _parse_tables(table_rows: list[list[str]]) -> tuple[dict[str, dict], dict[str, dict], list[dict]]:
    inventory: dict[str, dict] = {}
    details: dict[str, dict] = {}
    roles: list[dict] = []
    current_columns: list[str] | None = None

    for row in table_rows:
        if row in (APPLICATION_INVENTORY_COLUMNS, APPLICATION_DETAILS_COLUMNS, ROLES_COLUMNS):
            current_columns = row
            continue
        if current_columns is None or not any(row):
            continue
        record = dict(zip(current_columns, row))
        if current_columns == APPLICATION_INVENTORY_COLUMNS:
            inventory[record["Asset ID"]] = record
        elif current_columns == APPLICATION_DETAILS_COLUMNS:
            details[record["Asset ID"]] = record
        else:
            roles.append(record)

    return inventory, details, roles


def _section_references(text: str, own_code: str) -> list[str]:
    found = [(m.start(), f"SEC-{_policy_code(m.group(2))}-{m.group(1)}") for m in REFERENCE_OTHER.finditer(text)]
    found += [(m.start(), f"SEC-{own_code}-{m.group(1)}") for m in REFERENCE_THIS.finditer(text)]
    return [section_id for _, section_id in sorted(found)]


def _mentioned_systems(text: str, system_id_by_name: dict[str, str]) -> list[str]:
    return [system_id for name, system_id in system_id_by_name.items() if re.search(rf"\b{re.escape(name)}\b", text)]


def _extract_handbook(pdf_path: Path) -> tuple[dict, list[dict], list[dict], dict[str, str], dict[str, str]]:
    lines, table_rows = _read_pdf(pdf_path)
    blocks = _parse_blocks(lines)
    inventory, details, roles = _parse_tables(table_rows)
    if not inventory or not roles:
        raise ExtractionError("Application register or roles table not found in handbook")

    owner_id_by_role = {role["Role"]: f'OWN-{role["Employee ID"]}' for role in roles}
    system_id_by_name = {record["Application"]: asset_id for asset_id, record in inventory.items()}

    def owner_for(role: str) -> str:
        if role not in owner_id_by_role:
            raise ExtractionError(f"Role {role!r} is not listed in Roles and Responsibilities")
        return owner_id_by_role[role]

    metadata: dict = {}
    nodes: list[dict] = []
    relationships: list[dict] = []

    def add_node(label: str, properties: dict) -> None:
        nodes.append({"id": properties["id"], "label": label, "properties": properties})

    def add_rel(rel_type: str, start: str, end: str) -> None:
        relationships.append({"type": rel_type, "from": start, "to": end})

    org_id: str | None = None
    domain_id: str | None = None
    policy: dict | None = None
    section_labels: dict[str, str] = {}
    sections: list[tuple[str, str, list[str]]] = []

    def close_policy_sections() -> None:
        for section_id, code, body in sections:
            text = _clean(" ".join(body))
            node = next(n for n in nodes if n["id"] == section_id)
            node["properties"]["text"] = text
            for system_id in _mentioned_systems(text, system_id_by_name):
                add_rel("GOVERNS", section_id, system_id)
            for ref_id in _section_references(text, code):
                add_rel("REFERENCES", section_id, ref_id)
        sections.clear()

    for block in blocks:
        f = {key: _clean(value) for key, value in block.fields.items()}

        if block.kind == "doc_control":
            metadata.update({
                "document_reference": f["Document reference"],
                "version": f["Version"],
                "date_of_issue": _iso_from_long_date(f["Date of issue"]),
            })

        elif block.kind == "corporate":
            name = f["Registered name"]
            org_id = "ORG-" + name.split()[0].upper()
            metadata["organization"] = name
            add_node("Organization", {
                "id": org_id,
                "name": name,
                "cin": f["Corporate Identity Number"],
                "entity_types": [reg_type for reg_type, _ in block.registrations],
                "registrations": [f"{reg_type}: {number}" for reg_type, number in block.registrations],
                "registered_office": f["Registered office"],
                "hosting": f["Primary hosting"],
                "description": f["Business"],
            })

        elif block.kind == "chapter":
            match = CHAPTER_HEADING.match(block.heading)
            domain_id = f'DOM-{int(match["no"]):02d}'
            add_node("PolicyDomain", {"id": domain_id, "name": match["name"], "description": _clean(" ".join(block.body))})
            add_rel("HAS_DOMAIN", org_id, domain_id)

        elif block.kind == "policy":
            reference = f["Policy reference"]
            policy = {"id": _policy_id(reference), "code": _policy_code(reference), "title": block.heading,
                      "effective_date": _iso_from_long_date(f["Effective date"])}
            section_labels = {}
            add_node("Policy", {
                "id": policy["id"],
                "policy_no": reference,
                "title": block.heading,
                "version": f["Version"],
                "effective_date": policy["effective_date"],
                "review_cycle": f["Review frequency"],
                "approved_by": f["Approved by"],
            })
            add_rel("HAS_POLICY", domain_id, policy["id"])
            add_rel("OWNED_BY", policy["id"], owner_for(f["Policy owner"]))

        elif block.kind == "section":
            if policy is None:
                raise ExtractionError(f"Section {block.heading!r} appears before any policy")
            match = SECTION_HEADING.match(block.heading)
            section_no, title = match["no"], match["title"]
            parts = section_no.split(".")
            chain = [".".join(parts[: i + 1]) for i in range(len(parts))]
            section_labels[section_no] = f"{section_no} {title}"
            section_id = f'SEC-{policy["code"]}-{section_no}'

            add_node("PolicySection", {
                "id": section_id,
                "policy_id": policy["id"],
                "section_no": section_no,
                "title": title,
                "text": "",
                "breadcrumb": " > ".join([policy["title"]] + [section_labels[no] for no in chain]),
                "depth": len(parts),
                "status": "Approved",
                "updated_at": policy["effective_date"],
            })
            if len(parts) == 1:
                add_rel("HAS_SECTION", policy["id"], section_id)
            else:
                add_rel("HAS_SUBSECTION", section_id.rsplit(".", 1)[0], section_id)
            sections.append((section_id, policy["code"], block.body))

    close_policy_sections()
    if org_id is None:
        raise ExtractionError("Corporate Information not found in handbook")

    for asset_id, record in inventory.items():
        detail = details.get(asset_id, {})
        add_node("System", {
            "id": asset_id,
            "name": record["Application"],
            "category": record["Category"],
            "criticality": record["Criticality"],
            "stores_pii": record["Personal Data"] == "Yes",
            "hosting": record["Hosting"],
            "description": detail.get("Description", ""),
        })
        add_rel("OWNED_BY", asset_id, owner_for(record["Application Owner"]))
        dependencies = detail.get("Upstream Dependencies", "None")
        if dependencies != "None":
            for dependency in dependencies.split(","):
                add_rel("DEPENDS_ON", asset_id, dependency.strip())

    for role in roles:
        add_node("Owner", {
            "id": f'OWN-{role["Employee ID"]}',
            "employee_id": role["Employee ID"],
            "name": role["Name"],
            "role": role["Role"],
            "department": role["Department"],
            "email": role["Email"],
        })

    return metadata, nodes, relationships, owner_id_by_role, system_id_by_name


def _cell(value) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return _clean("" if value is None else str(value))


def _extract_control_register(
    xlsx_path: Path,
    owner_id_by_role: dict[str, str],
    system_id_by_name: dict[str, str],
) -> tuple[dict, list[dict], list[dict]]:
    workbook = load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        rows = list(workbook[CONTROL_REGISTER_SHEET].iter_rows(values_only=True))
        header = [_cell(value) for value in rows[0]]
        missing = [column for column in CONTROL_REGISTER_COLUMNS if column not in header]
        if missing:
            raise ExtractionError(f"Control register is missing columns: {missing}")
        position = {name: header.index(name) for name in CONTROL_REGISTER_COLUMNS}

        nodes: list[dict] = []
        relationships: list[dict] = []
        separator = LIST_SEPARATOR.strip()
        for row in rows[1:]:
            values = {name: _cell(row[index]) for name, index in position.items()}
            control_id = values["Control ID"]
            if not control_id:
                continue
            nodes.append({
                "id": control_id,
                "label": "Control",
                "properties": {
                    "id": control_id,
                    "name": values["Control Title"],
                    "description": values["Control Description"],
                    "control_type": values["Control Type"],
                    "frequency": values["Frequency"],
                    "key_control": values["Key Control"] == "Yes",
                    "status": values["Status"],
                    "last_tested": values["Last Tested"],
                },
            })
            for reference in filter(None, (item.strip() for item in values["Policy Reference"].split(separator))):
                match = CONTROL_POLICY_REFERENCE.match(reference)
                if not match:
                    raise ExtractionError(f"{control_id}: unrecognised policy reference {reference!r}")
                relationships.append({"type": "ENFORCED_BY", "from": f"SEC-{_policy_code(match[1])}-{match[2]}", "to": control_id})
            for name in filter(None, (item.strip() for item in values["Application(s)"].split(separator))):
                if name not in system_id_by_name:
                    raise ExtractionError(f"{control_id}: application {name!r} is not in the Application Register")
                relationships.append({"type": "IMPLEMENTED_IN", "from": control_id, "to": system_id_by_name[name]})
            owner_role = values["Control Owner"]
            if owner_role not in owner_id_by_role:
                raise ExtractionError(f"{control_id}: role {owner_role!r} is not listed in Roles and Responsibilities")
            relationships.append({"type": "OWNED_BY", "from": control_id, "to": owner_id_by_role[owner_role]})

        info = {
            _cell(row[0]): _cell(row[1])
            for row in workbook[DOCUMENT_CONTROL_SHEET].iter_rows(min_row=2, values_only=True)
            if row and row[0]
        }
    finally:
        workbook.close()

    return {"document_reference": info.get("Document reference"), "version": info.get("Version")}, nodes, relationships


def extract_company_graph(pdf_path: Path, xlsx_path: Path) -> dict:
    handbook_meta, nodes, relationships, owner_id_by_role, system_id_by_name = _extract_handbook(pdf_path)
    register_meta, control_nodes, control_rels = _extract_control_register(xlsx_path, owner_id_by_role, system_id_by_name)

    return {
        "metadata": {
            **handbook_meta,
            "source_documents": [pdf_path.name, xlsx_path.name],
            "control_register": register_meta,
            "extracted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "nodes": nodes + control_nodes,
        "relationships": relationships + control_rels,
    }
