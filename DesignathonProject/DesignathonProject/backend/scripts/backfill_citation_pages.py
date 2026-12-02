"""Pins obligations extracted earlier to their exact clause and page, without calling the LLM.

For every stored circular the PDF is read again (scanned pages with OCR) and each obligation's quote is searched in
the stored clauses: an obligation cited at a parent clause moves to the sub-clause that actually prints the quote,
and the page where the quote starts is saved.

Run from the backend folder:
    python -m scripts.backfill_citation_pages
"""

import asyncio
from pathlib import Path

from config import settings
from database import close_db, init_db
from database.models import Circular, CircularClause, Obligation
from repositories import circular_repository
from services.circulars.citation import page_texts, quote_page
from services.circulars.consolidator import most_specific_clause
from services.circulars.layout import read_layout
from services.circulars.ocr import build_ocr


async def _backfill(circular: Circular, ocr) -> tuple[int, int]:
    path = Path(circular.file_path)
    if not path.is_file():
        print(f"  PDF not found: {path}")
        return 0, 0
    layout = await asyncio.to_thread(read_layout, path, ocr)
    pages = page_texts(layout)
    clauses = await circular_repository.list_clauses(circular.id)
    by_ref = {clause.ref: clause for clause in clauses}

    moved = paged = 0
    for obligation in await Obligation.filter(circular_id=circular.id):
        ref = most_specific_clause(obligation.clause_ref, obligation.citation, clauses)
        if ref != obligation.clause_ref and ref in by_ref:
            obligation.clause_ref, obligation.clause = ref, by_ref[ref]
            moved += 1
        clause: CircularClause | None = by_ref.get(obligation.clause_ref)
        if clause is not None:
            obligation.citation_page = quote_page(obligation.citation, clause, pages)
            paged += 1
        await obligation.save(update_fields=["clause_ref", "clause_id", "citation_page", "updated_at"])
    return moved, paged


async def run() -> None:
    await init_db()
    ocr = build_ocr(
        settings.ocr_enabled, settings.ocr_language, settings.ocr_dpi, settings.ocr_min_page_chars,
        settings.ocr_tessdata_dir, settings.ocr_tesseract_path,
    )
    try:
        for circular in await circular_repository.list_all():
            print(f"[{circular.id}] {circular.file_name}")
            try:
                moved, paged = await _backfill(circular, ocr)
            except ValueError as error:
                print(f"  skipped: {error}")
                continue
            print(f"  {paged} obligations pinned to a page, {moved} moved to a more specific clause")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(run())
