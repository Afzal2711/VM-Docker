"""Generates the company policy handbook PDF and control register XLSX.

Run from the backend folder: python -m scripts.generate_company_documents
"""

from config import settings
from scripts.company_content import COMPANY
from services.company_document_generator import render_control_register, render_handbook_pdf


def main() -> None:
    pdf_path = render_handbook_pdf(COMPANY, settings.handbook_pdf_path)
    xlsx_path = render_control_register(COMPANY, settings.control_register_path)
    print(f"Wrote {pdf_path}")
    print(f"Wrote {xlsx_path}")


if __name__ == "__main__":
    main()
