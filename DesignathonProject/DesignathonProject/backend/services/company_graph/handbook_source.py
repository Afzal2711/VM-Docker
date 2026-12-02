import re
from pathlib import Path

import pymupdf


def handbook_section_page(path: Path, section_no: str | None, title: str | None) -> int | None:
    heading = " ".join(part.strip() for part in (section_no, title) if part and part.strip())
    title = (title or "").strip()
    if not heading and not title:
        return None

    heading = re.sub(r"\s+", " ", heading).casefold()
    title = re.sub(r"\s+", " ", title).casefold()
    exact_matches = []
    title_matches = []

    with pymupdf.open(path) as document:
        for page_number, page in enumerate(document, start=1):
            page_text = re.sub(r"\s+", " ", page.get_text()).casefold()
            if heading and heading in page_text:
                exact_matches.append(page_number)
            elif title and title in page_text:
                title_matches.append(page_number)

    matches = exact_matches or title_matches
    return matches[-1] if matches else None
