"""OCR for scanned PDF pages, through the Tesseract engine built into PyMuPDF.

A page is treated as a scan when it has (almost) no text layer but is covered by a picture; those pages are
rendered and read with Tesseract, while pages with real text keep using the PDF's own text layer. Only the
language data (`<language>.traineddata`) has to be installed: set OCR_TESSDATA_DIR when it is not found
automatically.
"""

import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import pymupdf

logger = logging.getLogger(__name__)

# A page with less text than OCR_MIN_PAGE_CHARS is a scan when a picture covers at least this share of it.
SCAN_IMAGE_COVERAGE = 0.1
# A page with a little text (a printed letterhead, a stamp) is still a scan when a picture covers most of it.
SPARSE_TEXT_CHARS = 200
SPARSE_TEXT_IMAGE_COVERAGE = 0.5
# Text drawn as vector outlines has no text layer and no picture; many drawings on a textless page mean the same.
OUTLINED_TEXT_DRAWINGS = 20
# Lines with fewer letters or digits than this are recognition noise (specks, borders).
MIN_ALPHANUMERIC_CHARS = 2

_COMMON_TESSDATA_DIRS = (
    "C:/Program Files/Tesseract-OCR/tessdata",
    "C:/Program Files (x86)/Tesseract-OCR/tessdata",
    "/usr/share/tesseract-ocr/5/tessdata",
    "/usr/share/tesseract-ocr/4.00/tessdata",
    "/usr/share/tessdata",
    "/usr/local/share/tessdata",
    "/opt/homebrew/share/tessdata",
)


class OcrUnavailableError(RuntimeError):
    """OCR was needed but cannot run (switched off, or Tesseract language data was not found)."""


@dataclass(frozen=True)
class OcrLine:
    text: str
    y0: float
    y1: float


def _has_language_data(directory: Path, language: str) -> bool:
    return directory.is_dir() and all((directory / f"{part}.traineddata").is_file() for part in language.split("+"))


def _tessdata_candidates(configured_dir: str, tesseract_path: str) -> list[Path]:
    candidates: list[Path] = []
    if configured_dir:
        candidates.append(Path(configured_dir))
    environment = os.getenv("TESSDATA_PREFIX")
    if environment:
        candidates += [Path(environment), Path(environment) / "tessdata"]
    executable = tesseract_path or shutil.which("tesseract") or ""
    if executable:
        candidates.append(Path(executable).resolve().parent / "tessdata")
    candidates += [Path(directory) for directory in _COMMON_TESSDATA_DIRS]
    return candidates


def find_tessdata(language: str, configured_dir: str = "", tesseract_path: str = "") -> Path | None:
    """The first directory holding the traineddata files of every requested language, or None."""
    for candidate in _tessdata_candidates(configured_dir, tesseract_path):
        if _has_language_data(candidate, language):
            return candidate
    return None


def _image_coverage(page: pymupdf.Page) -> float:
    area = page.rect.width * page.rect.height
    if area <= 0:
        return 0.0
    covered = 0.0
    for image in page.get_image_info():
        visible = pymupdf.Rect(image["bbox"]) & page.rect
        covered += max(visible.width, 0) * max(visible.height, 0)
    return min(covered / area, 1.0)


def page_is_scan(page: pymupdf.Page, min_chars: int) -> bool:
    """True when the page has no usable text layer but shows a picture (or vector-drawn text) instead."""
    characters = len("".join(page.get_text("text").split()))
    if characters >= SPARSE_TEXT_CHARS:
        return False
    coverage = _image_coverage(page)
    if characters < min_chars:
        return coverage >= SCAN_IMAGE_COVERAGE or len(page.get_drawings()) >= OUTLINED_TEXT_DRAWINGS
    return coverage >= SPARSE_TEXT_IMAGE_COVERAGE


class TesseractOcr:
    def __init__(self, language: str, dpi: int, tessdata: Path, min_page_chars: int):
        self.language = language
        self.dpi = dpi
        self.tessdata = tessdata
        self.min_page_chars = min_page_chars

    def needs_ocr(self, page: pymupdf.Page) -> bool:
        return page_is_scan(page, self.min_page_chars)

    def read_page(self, page: pymupdf.Page) -> list[OcrLine]:
        textpage = page.get_textpage_ocr(language=self.language, dpi=self.dpi, full=True, tessdata=str(self.tessdata))
        lines: list[OcrLine] = []
        for block in page.get_text("dict", textpage=textpage)["blocks"]:
            if block.get("type") != 0:
                continue
            for raw_line in block["lines"]:
                text = " ".join("".join(span["text"] for span in raw_line["spans"]).split())
                if sum(char.isalnum() for char in text) < MIN_ALPHANUMERIC_CHARS:
                    continue
                lines.append(OcrLine(text=text, y0=raw_line["bbox"][1], y1=raw_line["bbox"][3]))
        return lines


class UnavailableOcr:
    """Stands in when OCR cannot run, so a scanned PDF fails with the reason instead of 'no extractable text'."""

    def __init__(self, reason: str, min_page_chars: int):
        self.reason = reason
        self.min_page_chars = min_page_chars

    def needs_ocr(self, page: pymupdf.Page) -> bool:
        return page_is_scan(page, self.min_page_chars)

    def read_page(self, page: pymupdf.Page) -> list[OcrLine]:
        raise OcrUnavailableError(self.reason)


def build_ocr(
    enabled: bool, language: str, dpi: int, min_page_chars: int, tessdata_dir: str = "", tesseract_path: str = ""
) -> TesseractOcr | UnavailableOcr:
    if not enabled:
        return UnavailableOcr("OCR is switched off (OCR_ENABLED=false)", min_page_chars)
    tessdata = find_tessdata(language, tessdata_dir, tesseract_path)
    if tessdata is None:
        return UnavailableOcr(
            f"Tesseract language data for '{language}' was not found; install Tesseract OCR "
            "(https://github.com/UB-Mannheim/tesseract/wiki) or set OCR_TESSDATA_DIR to its tessdata folder",
            min_page_chars,
        )
    logger.info("OCR for scanned PDFs uses Tesseract data in %s (language %s, %s dpi)", tessdata, language, dpi)
    return TesseractOcr(language, dpi, tessdata, min_page_chars)
