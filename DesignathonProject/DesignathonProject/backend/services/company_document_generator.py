"""Renders the company policy handbook (PDF) and control register (XLSX)."""

from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CONTROL_REGISTER_SHEET = "Control Register"
DOCUMENT_CONTROL_SHEET = "Document Control"
CONTROL_REGISTER_COLUMNS = [
    "Control ID",
    "Control Title",
    "Control Description",
    "Control Type",
    "Frequency",
    "Key Control",
    "Policy Reference",
    "Application(s)",
    "Control Owner",
    "Last Tested",
    "Status",
]
LIST_SEPARATOR = "; "

APPLICATION_INVENTORY_HEADING = "A.1 Application Inventory"
APPLICATION_DETAILS_HEADING = "A.2 Application Descriptions and Dependencies"
APPLICATION_INVENTORY_COLUMNS = ["Asset ID", "Application", "Category", "Criticality", "Personal Data", "Hosting", "Application Owner"]
APPLICATION_DETAILS_COLUMNS = ["Asset ID", "Description", "Upstream Dependencies"]
ROLES_COLUMNS = ["Employee ID", "Name", "Role", "Department", "Email"]

_TITLE = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=24, leading=30, alignment=TA_CENTER, spaceAfter=10)
_SUBTITLE = ParagraphStyle("subtitle", fontName="Helvetica-Bold", fontSize=16, leading=22, alignment=TA_CENTER, spaceAfter=30)
_COVER = ParagraphStyle("cover", fontName="Helvetica", fontSize=11, leading=16, alignment=TA_CENTER, spaceAfter=4)
_H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=15, leading=19, spaceBefore=6, spaceAfter=8)
_H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13, leading=17, spaceBefore=10, spaceAfter=6)
_H3 = ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=10.5, leading=14, spaceBefore=8, spaceAfter=3)
_BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10, leading=14, spaceAfter=4)
_META = ParagraphStyle("meta", fontName="Helvetica", fontSize=9, leading=12.5, leftIndent=10)
_TOC = ParagraphStyle("toc", fontName="Helvetica", fontSize=10, leading=15)
_TOC_INDENT = ParagraphStyle("toc_indent", parent=_TOC, leftIndent=18)
_CELL = ParagraphStyle("cell", fontName="Helvetica", fontSize=8, leading=10)
_CELL_HEADER = ParagraphStyle("cell_header", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white)


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def _meta(name: str, value: str) -> Paragraph:
    return _p(f"{name}: {value}", _META)


def long_date(iso_date: str) -> str:
    return date.fromisoformat(iso_date).strftime("%d %B %Y")


def _table(columns: list[str], rows: list[list[str]], widths: list[float]) -> Table:
    data = [[_p(column, _CELL_HEADER) for column in columns]]
    data += [[_p(value, _CELL) for value in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#8EA9C1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def render_handbook_pdf(company: dict, output_path: Path) -> Path:
    control = company["document_control"]
    corporate = company["corporate"]
    roles = {owner["role"] for owner in company["owners"]}

    story: list = [
        Spacer(1, 200),
        _p(corporate["name"], _TITLE),
        _p("Policy Handbook", _SUBTITLE),
        _p(f'Version {control["version"]} | {long_date(control["date_of_issue"])}', _COVER),
        _p(f'Classification: {control["classification"]}', _COVER),
        PageBreak(),
        _p("Document Control", _H1),
        _meta("Document reference", control["reference"]),
        _meta("Version", control["version"]),
        _meta("Date of issue", long_date(control["date_of_issue"])),
        _meta("Approved by", control["approved_by"]),
        _meta("Classification", control["classification"]),
        _meta("Related document", f'Control Register ({control["control_register_reference"]})'),
        Spacer(1, 14),
        _p("Contents", _H1),
        _p("Corporate Information", _TOC),
    ]
    for chapter_no, chapter in enumerate(company["chapters"], start=1):
        story.append(_p(f'Chapter {chapter_no}: {chapter["name"]}', _TOC))
        for policy in chapter["policies"]:
            story.append(_p(f'{policy["title"]} ({policy["reference"]})', _TOC_INDENT))
    story += [
        _p("Annexure A: Application Register", _TOC),
        _p("Annexure B: Roles and Responsibilities", _TOC),
        PageBreak(),
        _p("Corporate Information", _H1),
        _meta("Registered name", corporate["name"]),
        _meta("Corporate Identity Number", corporate["cin"]),
    ]
    for registration in corporate["registrations"]:
        story.append(_meta(f'SEBI registration ({registration["type"]})', registration["number"]))
    story += [
        _meta("Registered office", corporate["registered_office"]),
        _meta("Primary hosting", corporate["hosting"]),
        _meta("Business", corporate["business"]),
    ]

    for chapter_no, chapter in enumerate(company["chapters"], start=1):
        story += [PageBreak(), _p(f'Chapter {chapter_no}: {chapter["name"]}', _H1), _p(chapter["introduction"], _BODY)]
        for index, policy in enumerate(chapter["policies"]):
            if policy["owner_role"] not in roles:
                raise ValueError(f'Unknown policy owner role: {policy["owner_role"]}')
            if index > 0:
                story.append(PageBreak())
            story += [
                _p(policy["title"], _H2),
                _meta("Policy reference", policy["reference"]),
                _meta("Version", policy["version"]),
                _meta("Effective date", long_date(policy["effective_date"])),
                _meta("Review frequency", policy["review_frequency"]),
                _meta("Policy owner", policy["owner_role"]),
                _meta("Approved by", policy["approved_by"]),
            ]
            for section_no, title, text in policy["sections"]:
                story += [_p(f"{section_no} {title}", _H3), _p(text, _BODY)]

    applications = company["applications"]
    story += [
        PageBreak(),
        _p("Annexure A: Application Register", _H1),
        _p(APPLICATION_INVENTORY_HEADING, _H3),
        _table(
            APPLICATION_INVENTORY_COLUMNS,
            [[app["asset_id"], app["name"], app["category"], app["criticality"],
              "Yes" if app["stores_pii"] else "No", app["hosting"], app["owner_role"]] for app in applications],
            [64, 84, 70, 50, 46, 70, 91],
        ),
        _p(APPLICATION_DETAILS_HEADING, _H3),
        _table(
            APPLICATION_DETAILS_COLUMNS,
            [[app["asset_id"], app["description"], ", ".join(app["depends_on"]) or "None"] for app in applications],
            [64, 296, 115],
        ),
        PageBreak(),
        _p("Annexure B: Roles and Responsibilities", _H1),
        _table(
            ROLES_COLUMNS,
            [[owner["employee_id"], owner["name"], owner["role"], owner["department"], owner["email"]] for owner in company["owners"]],
            [58, 78, 125, 92, 122],
        ),
    ]

    footer = f'{corporate["name"]} | Policy Handbook | Version {control["version"]}'

    def draw_page_furniture(canvas, doc):
        if doc.page == 1:
            return
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0] - 60, A4[1] - 30, control["classification"])
        canvas.drawString(60, 25, footer)
        canvas.drawRightString(A4[0] - 60, 25, f"Page {doc.page}")
        canvas.restoreState()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=60,
        rightMargin=60,
        topMargin=55,
        bottomMargin=50,
        title=f'{corporate["name"]} Policy Handbook',
        author=corporate["name"],
    )
    document.build(story, onFirstPage=draw_page_furniture, onLaterPages=draw_page_furniture)
    return output_path


def render_control_register(company: dict, output_path: Path) -> Path:
    control_info = company["document_control"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = CONTROL_REGISTER_SHEET
    sheet.append(CONTROL_REGISTER_COLUMNS)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for control in company["controls"]:
        sheet.append([
            control["id"],
            control["title"],
            control["description"],
            control["type"],
            control["frequency"],
            "Yes" if control["key"] else "No",
            LIST_SEPARATOR.join(control["policy_refs"]),
            LIST_SEPARATOR.join(control["applications"]),
            control["owner_role"],
            date.fromisoformat(control["last_tested"]),
            control["status"],
        ])

    widths = [12, 38, 60, 12, 15, 11, 26, 34, 30, 13, 17]
    for column, width in zip("ABCDEFGHIJK", widths):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        row[9].number_format = "DD-MMM-YYYY"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    info = workbook.create_sheet(DOCUMENT_CONTROL_SHEET)
    info.append(["Field", "Value"])
    info["A1"].font = Font(bold=True)
    info["B1"].font = Font(bold=True)
    for field, value in [
        ("Document reference", control_info["control_register_reference"]),
        ("Version", control_info["version"]),
        ("Date of issue", long_date(control_info["date_of_issue"])),
        ("Organization", company["corporate"]["name"]),
        ("Related document", f'Policy Handbook ({control_info["reference"]})'),
        ("Classification", control_info["classification"]),
    ]:
        info.append([field, value])
    info.column_dimensions["A"].width = 22
    info.column_dimensions["B"].width = 48

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return output_path
