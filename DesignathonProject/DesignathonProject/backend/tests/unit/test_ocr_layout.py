"""Scanned PDFs: detection of pages without a text layer and reading them with OCR."""

import pymupdf
import pytest

from services.circulars.layout import read_layout
from services.circulars.ocr import build_ocr, find_tessdata, page_is_scan

BODY = [
    "1. Every stock broker shall report a cyber security incident to the Board.",
    "2. The report must be sent within six hours of noticing the incident.",
    "3. Records of each incident shall be retained for five years.",
]
TESSDATA = find_tessdata("eng")
needs_tesseract = pytest.mark.skipif(TESSDATA is None, reason="Tesseract language data is not installed")


def _text_page(document: pymupdf.Document) -> None:
    page = document.new_page()
    for number, line in enumerate(BODY):
        page.insert_text((72, 100 + number * 30), line, fontsize=14)


def _scan_page(document: pymupdf.Document) -> None:
    """A page that holds only a picture of the text, like a scanner produces."""
    source = pymupdf.open()
    _text_page(source)
    picture = source[0].get_pixmap(dpi=200)
    page = document.new_page()
    page.insert_image(page.rect, pixmap=picture)


def _pdf(tmp_path, *kinds: str):
    document = pymupdf.open()
    for kind in kinds:
        (_scan_page if kind == "scan" else _text_page)(document)
    path = tmp_path / "document.pdf"
    document.save(path)
    document.close()
    return path


def _ocr():
    return build_ocr(enabled=True, language="eng", dpi=300, min_page_chars=25)


def test_text_page_is_not_a_scan_and_picture_page_is(tmp_path):
    with pymupdf.open(_pdf(tmp_path, "text", "scan")) as document:
        text_page, scan_page = document[0], document[1]
        assert not page_is_scan(text_page, 25)
        assert page_is_scan(scan_page, 25)


def test_blank_page_is_not_a_scan(tmp_path):
    document = pymupdf.open()
    document.new_page()
    with document:
        assert not page_is_scan(document[0], 25)


def test_text_pdf_is_read_without_ocr(tmp_path):
    layout = read_layout(_pdf(tmp_path, "text"), _ocr())
    assert layout.ocr_pages == []
    assert layout.body_lines[0].text.startswith("1. Every stock broker shall")


def test_scanned_pdf_without_ocr_names_the_reason(tmp_path):
    unavailable = build_ocr(enabled=False, language="eng", dpi=300, min_page_chars=25)
    with pytest.raises(ValueError) as error:
        read_layout(_pdf(tmp_path, "scan"), unavailable)
    assert "scanned" in str(error.value)
    assert "OCR_ENABLED=false" in str(error.value)


def test_scanned_pdf_with_missing_language_data_says_how_to_fix_it(tmp_path):
    unavailable = build_ocr(enabled=True, language="no-such-language", dpi=300, min_page_chars=25)
    with pytest.raises(ValueError) as error:
        read_layout(_pdf(tmp_path, "scan"), unavailable)
    assert "OCR_TESSDATA_DIR" in str(error.value)


def test_pdf_without_any_text_and_no_ocr_asked_still_fails_clearly(tmp_path):
    with pytest.raises(ValueError, match="no extractable text"):
        read_layout(_pdf(tmp_path, "scan"))


@needs_tesseract
def test_scanned_pdf_is_read_with_ocr(tmp_path):
    progress: list[tuple[int, int]] = []
    layout = read_layout(_pdf(tmp_path, "scan"), _ocr(), lambda done, total: progress.append((done, total)))

    assert layout.ocr_pages == [1]
    assert progress == [(0, 1), (1, 1)]
    text = " ".join(line.text for line in layout.body_lines).lower()
    assert "stock broker" in text
    assert "six hours" in text
    assert all(line.ocr and not line.bold for line in layout.lines)
    assert not [line for line in layout.lines if line.role == "footnote"]


@needs_tesseract
def test_mixed_pdf_keeps_text_pages_and_reads_scans_in_order(tmp_path):
    layout = read_layout(_pdf(tmp_path, "text", "scan"), _ocr())

    assert layout.ocr_pages == [2]
    assert {line.page for line in layout.lines} == {1, 2}
    assert not any(line.ocr for line in layout.lines if line.page == 1)
    assert all(line.ocr for line in layout.lines if line.page == 2)
    assert [line.id for line in layout.lines] == list(range(len(layout.lines)))
