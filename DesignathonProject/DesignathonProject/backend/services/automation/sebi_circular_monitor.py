"""Monitor SEBI circulars and save newly published circular PDFs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Event
from typing import Callable
from urllib.parse import parse_qs, urljoin, urlsplit

from playwright.sync_api import BrowserContext, Error as PlaywrightError, Page, sync_playwright


LISTING_URL = (
    "https://www.sebi.gov.in/sebiweb/home/HomeAction.do"
    "?doListing=yes&sid=1&ssid=7&smid=0"
)
DATE_CUTOFF = date(2026, 1, 1)
POLL_INTERVAL_SECONDS = 2 * 60 * 60
PROJECT_ROOT = Path(__file__).resolve().parents[3]
AUTOMATION_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = AUTOMATION_DIR / "docs"
LOG_DIR = AUTOMATION_DIR / "automationLogs"
LOG_PATH = LOG_DIR / "circulars.csv"
LEGACY_LOG_PATHS = (
    LOG_DIR / "sebi_circulars.csv",
    LOG_DIR / "rbi_circulars.csv",
)
MAX_DOWNLOAD_ATTEMPTS = 2
DOWNLOAD_RETRY_DELAY_MS = 2_000
CSV_FIELDS = (
    "Date",
    "Title",
    "timestamp",
    "location",
    "source",
    "url",
)
LOG_COLUMN_ALIASES = {
    "Date": ("Date", "publication_date"),
    "Title": ("Title", "title", "circular_number"),
    "timestamp": ("timestamp", "collected_at"),
    "location": ("location", "document_path"),
    "source": ("source", "Source"),
    "url": ("url", "source_url"),
}

logger = logging.getLogger("sebi_circular_monitor")


@dataclass(frozen=True)
class Circular:
    publication_date: date
    title: str
    source_url: str


def initialize_storage() -> set[str]:
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    source_paths = [path for path in (LOG_PATH, *LEGACY_LOG_PATHS) if path.exists()]
    rows: list[dict[str, str]] = []
    rewrite_log = not LOG_PATH.exists() or any(
        path.exists() for path in LEGACY_LOG_PATHS
    )
    for path in source_paths:
        with path.open("r", newline="", encoding="utf-8-sig") as log_file:
            reader = csv.DictReader(log_file)
            fields = reader.fieldnames
            if fields is None:
                raise ValueError(f"{path} is missing its CSV header")
            allowed_fields = {
                alias for aliases in LOG_COLUMN_ALIASES.values() for alias in aliases
            } | {"department", "subject", "meant_for"}
            if set(fields) - allowed_fields:
                raise ValueError(f"{path} contains unsupported columns")
            missing_fields = [
                column
                for column in ("Date", "Title", "timestamp", "location", "url")
                if not any(alias in fields for alias in LOG_COLUMN_ALIASES[column])
            ]
            if missing_fields:
                raise ValueError(f"{path} is missing required columns: {missing_fields}")

            if path == LOG_PATH and fields != list(CSV_FIELDS):
                rewrite_log = True
            default_source = "RBI" if "circular_number" in fields else "SEBI"
            for row in reader:
                normalized_row = {
                    column: next(
                        (
                            row.get(alias, "")
                            for alias in aliases
                            if row.get(alias, "")
                        ),
                        "",
                    )
                    for column, aliases in LOG_COLUMN_ALIASES.items()
                }
                if not normalized_row["source"]:
                    normalized_row["source"] = default_source
                rows.append(normalized_row)

    unique_rows: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for row in rows:
        url = row["url"]
        if url and url in seen_urls:
            continue
        if url:
            seen_urls.add(url)
        unique_rows.append(row)

    if rewrite_log:
        temporary_path = LOG_PATH.with_suffix(".csv.tmp")
        try:
            with temporary_path.open("w", newline="", encoding="utf-8") as log_file:
                writer = csv.DictWriter(log_file, fieldnames=CSV_FIELDS)
                writer.writeheader()
                writer.writerows(unique_rows)
            temporary_path.replace(LOG_PATH)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    for path in LEGACY_LOG_PATHS:
        if path.exists():
            path.unlink()

    return seen_urls


def read_listing_page(page: Page) -> list[Circular]:
    rows = page.locator("#sample_1 tbody tr")
    row_count = rows.count()
    if row_count == 0:
        raise ValueError("SEBI circular listing table did not contain any rows")

    circulars: list[Circular] = []
    for index in range(row_count):
        row = rows.nth(index)
        cells = row.locator("td")
        if cells.count() < 2:
            raise ValueError(f"Unexpected circular row structure at row {index + 1}")

        publication_date = datetime.strptime(
            cells.nth(0).inner_text().strip(), "%b %d, %Y"
        ).date()
        link = cells.nth(1).locator("a").first
        title = link.inner_text().strip()
        href = link.get_attribute("href")
        if not title or not href:
            raise ValueError(f"Circular row {index + 1} is missing its title or URL")

        source_url = urljoin(LISTING_URL, href)
        source_parts = urlsplit(source_url)
        if source_parts.scheme != "https" or source_parts.hostname != "www.sebi.gov.in":
            raise ValueError(f"Unexpected circular URL: {source_url}")

        circulars.append(Circular(publication_date, title, source_url))
    return circulars


def collect_eligible_circulars(page: Page, seen_urls: set[str]) -> list[Circular]:
    page.goto(LISTING_URL, wait_until="domcontentloaded", timeout=60_000)
    page.locator("#sample_1 tbody tr").first.wait_for(timeout=30_000)

    eligible: list[Circular] = []
    while True:
        circulars = read_listing_page(page)
        reached_boundary = False
        for circular in circulars:
            if (
                circular.publication_date < DATE_CUTOFF
                or circular.source_url in seen_urls
            ):
                reached_boundary = True
                break
            eligible.append(circular)

        # SEBI lists circulars newest first, so an already-recorded row is the boundary.
        if reached_boundary:
            break

        next_link = page.locator(".pagination_outer a[title='Next']").first
        if next_link.count() == 0:
            break

        pagination_text = page.locator(".pagination_inner p").first.inner_text().strip()
        next_link.click(timeout=30_000)
        page.wait_for_function(
            """previous => {
                const current = document.querySelector('.pagination_inner p');
                return current && current.textContent.trim() !== previous;
            }""",
            arg=pagination_text,
            timeout=30_000,
        )
        page.locator("#sample_1 tbody tr").first.wait_for(timeout=30_000)

    return eligible


def get_pdf_url(detail_page: Page, circular: Circular) -> str:
    detail_page.goto(circular.source_url, wait_until="domcontentloaded", timeout=60_000)
    pdf_iframe = detail_page.locator("iframe[src*='file=']").first
    pdf_iframe.wait_for(state="attached", timeout=30_000)
    iframe_source = pdf_iframe.get_attribute("src")
    if not iframe_source:
        raise ValueError(f"Circular detail page has no PDF iframe: {circular.source_url}")

    viewer_url = urljoin(circular.source_url, iframe_source)
    embedded_files = parse_qs(urlsplit(viewer_url).query).get("file")
    if not embedded_files:
        raise ValueError(f"Could not find the PDF URL for {circular.source_url}")

    pdf_url = embedded_files[0]
    pdf_parts = urlsplit(pdf_url)
    if (
        pdf_parts.scheme != "https"
        or pdf_parts.hostname != "www.sebi.gov.in"
        or not pdf_parts.path.lower().endswith(".pdf")
    ):
        raise ValueError(f"Unexpected PDF URL: {pdf_url}")

    iframe_handle = pdf_iframe.element_handle()
    if iframe_handle is None:
        raise ValueError(f"Could not access PDF viewer iframe: {circular.source_url}")
    viewer_frame = iframe_handle.content_frame()
    if viewer_frame is None:
        raise ValueError(f"Could not load PDF viewer frame: {circular.source_url}")
    viewer_frame.wait_for_load_state("load", timeout=60_000)
    viewer_frame.wait_for_function(
        """() => window.PDFViewerApplication
            && window.PDFViewerApplication.initialized === true""",
        timeout=60_000,
    )
    return pdf_url


def document_path_for(circular: Circular, pdf_url: str) -> Path:
    title_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", circular.title).strip("-")
    title_slug = title_slug[:80] or "circular"
    entry_id = re.search(r"_(\d+)\.html?$", urlsplit(circular.source_url).path)
    unique_id = (
        entry_id.group(1)
        if entry_id
        else hashlib.sha256(circular.source_url.encode("utf-8")).hexdigest()[:12]
    )
    extension = Path(urlsplit(pdf_url).path).suffix.lower() or ".pdf"
    if extension != ".pdf":
        extension = ".pdf"
    filename = (
        f"{circular.publication_date:%Y%m%d}_{title_slug}_{unique_id}{extension}"
    )
    return DOCUMENTS_DIR / filename


def download_document(
    detail_page: Page, circular: Circular
) -> Path:
    pdf_url = get_pdf_url(detail_page, circular)
    destination = document_path_for(circular, pdf_url)
    viewer = detail_page.frame_locator("iframe[src*='file=']")
    toolbar = viewer.locator("#secondaryToolbar")
    toolbar_classes = (toolbar.get_attribute("class") or "").split()
    if "hidden" in toolbar_classes:
        viewer.locator("#secondaryToolbarToggle").click(timeout=15_000)
    download_button = viewer.locator("#secondaryDownload")
    download_button.wait_for(state="visible", timeout=15_000)

    temporary_path = destination.with_suffix(".pdf.part")
    try:
        with detail_page.expect_download(timeout=60_000) as download_info:
            download_button.click(timeout=30_000)
        download_info.value.save_as(str(temporary_path))
        with temporary_path.open("rb") as downloaded_file:
            if downloaded_file.read(5) != b"%PDF-":
                raise ValueError(f"Download from {pdf_url} is not a PDF document")
        temporary_path.replace(destination)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return destination


def append_log(circular: Circular, document_path: Path) -> None:
    with LOG_PATH.open("a", newline="", encoding="utf-8") as log_file:
        writer = csv.DictWriter(log_file, fieldnames=CSV_FIELDS)
        writer.writerow(
            {
                "Date": circular.publication_date.isoformat(),
                "Title": circular.title,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "location": document_path.relative_to(PROJECT_ROOT).as_posix(),
                "source": "SEBI",
                "url": circular.source_url,
            }
        )


def poll_once(
    context: BrowserContext, seen_urls: set[str], stop_event: Event
) -> int:
    listing_page = context.new_page()
    detail_page = context.new_page()
    downloaded = 0
    try:
        circulars = collect_eligible_circulars(listing_page, seen_urls)
        new_circulars = [
            circular
            for circular in circulars
            if circular.source_url not in seen_urls
        ]
        logger.info(
            "Found %d qualifying circulars; %d have not been collected yet",
            len(circulars),
            len(new_circulars),
        )

        for circular in new_circulars:
            if stop_event.is_set():
                break
            for attempt in range(1, MAX_DOWNLOAD_ATTEMPTS + 1):
                try:
                    document_path = download_document(detail_page, circular)
                    append_log(circular, document_path)
                except (PlaywrightError, OSError, ValueError) as error:
                    if attempt == MAX_DOWNLOAD_ATTEMPTS:
                        logger.exception(
                            "Could not collect circular %s after %d attempts; "
                            "it will be retried next poll",
                            circular.source_url,
                            attempt,
                        )
                        break
                    logger.warning(
                        "Collection attempt %d/%d failed for %s: %s; retrying in %d ms",
                        attempt,
                        MAX_DOWNLOAD_ATTEMPTS,
                        circular.source_url,
                        error,
                        DOWNLOAD_RETRY_DELAY_MS,
                    )
                    detail_page.wait_for_timeout(DOWNLOAD_RETRY_DELAY_MS)
                    continue

                seen_urls.add(circular.source_url)
                downloaded += 1
                logger.info("Saved %s to %s", circular.title, document_path)
                break
    finally:
        listing_page.close()
        detail_page.close()

    return downloaded


def run_monitor(
    stop_event: Event,
    headless: bool = False,
    once: bool = False,
    after_poll: Callable[[BrowserContext, Event], None] | None = None,
) -> None:
    try:
        seen_urls = initialize_storage()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=headless)
            try:
                context = browser.new_context(
                    accept_downloads=True,
                    viewport={"width": 800, "height": 800},
                )
                try:
                    logger.info(
                        "SEBI circular monitor started (%s, every %d seconds)",
                        "headless" if headless else "headed",
                        POLL_INTERVAL_SECONDS,
                    )
                    while not stop_event.is_set():
                        try:
                            downloaded = poll_once(context, seen_urls, stop_event)
                            logger.info(
                                "Poll complete; downloaded %d new documents",
                                downloaded,
                            )
                        except (PlaywrightError, OSError):
                            logger.exception("Polling failed; the monitor will retry")

                        if after_poll is not None and not stop_event.is_set():
                            try:
                                after_poll(context, stop_event)
                            except (PlaywrightError, OSError, ValueError):
                                logger.exception(
                                    "Follow-up monitor poll failed; it will retry next cycle"
                                )

                        if once:
                            break
                        logger.info("Next check in %d seconds", POLL_INTERVAL_SECONDS)
                        if stop_event.wait(POLL_INTERVAL_SECONDS):
                            break
                finally:
                    context.close()
            finally:
                browser.close()
    except (PlaywrightError, OSError, ValueError):
        logger.exception("SEBI circular monitor could not start or has stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run Chromium without a visible browser window (headed by default).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Check the listing once and exit instead of polling continuously.",
    )
    args = parser.parse_args()

    from config import settings
    from services.automation.rbi_circular_monitor import poll_after_sebi
    from utils.logging_config import setup_logging

    setup_logging(settings.log_dir, level=settings.log_level, log_format=settings.log_format)
    run_monitor(Event(), headless=args.headless, once=args.once, after_poll=poll_after_sebi)


if __name__ == "__main__":
    main()
