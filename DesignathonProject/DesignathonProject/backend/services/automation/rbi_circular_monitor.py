"""Monitor RBI circulars from January 2026 onward and save their PDF documents."""

from __future__ import annotations

import csv
import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Event
from urllib.parse import parse_qs, urljoin, urlsplit

from playwright.sync_api import (
    BrowserContext,
    Dialog,
    Error as PlaywrightError,
    Page,
    Route,
)

from .sebi_circular_monitor import (
    CSV_FIELDS,
    DOCUMENTS_DIR,
    LOG_PATH,
    PROJECT_ROOT,
    initialize_storage,
)


LISTING_URL = "https://www.rbi.org.in/scripts/BS_CircularIndexDisplay.aspx"
DATE_CUTOFF = date(2026, 1, 1)
MAX_DOWNLOAD_ATTEMPTS = 2
DOWNLOAD_RETRY_DELAY_MS = 2_000

logger = logging.getLogger("rbi_circular_monitor")


@dataclass(frozen=True)
class Circular:
    circular_number: str
    publication_date: date
    department: str
    subject: str
    meant_for: str
    source_url: str


def iter_archive_months(year: int, month: int) -> list[tuple[int, int]]:
    months: list[tuple[int, int]] = []
    while (year, month) >= (DATE_CUTOFF.year, DATE_CUTOFF.month):
        months.append((year, month))
        if month == 1:
            year -= 1
            month = 12
        else:
            month -= 1
    return months


def current_archive_month(page: Page) -> tuple[int, int]:
    heading = page.locator("#pnlDetails h2").first.inner_text().strip()
    match = re.search(
        r"\bRBI Circulars\s+([A-Za-z]+)\s*-\s*(\d{4})\b",
        heading,
        re.IGNORECASE,
    )
    if not match:
        raise ValueError(f"Could not determine the current RBI archive month: {heading}")

    month_name, year_text = match.groups()
    try:
        month = datetime.strptime(month_name, "%B").month
    except ValueError as error:
        raise ValueError(f"Unexpected RBI archive month: {month_name}") from error
    return int(year_text), month


def select_archive_month(page: Page, year: int, month: int) -> None:
    year_panel = page.locator(f"[id='{year}']")
    if year_panel.count() == 0:
        raise ValueError(f"RBI archive does not contain year {year}")
    if not year_panel.is_visible():
        year_toggle = page.locator(f"[id='btn{year}']")
        year_toggle.wait_for(state="visible", timeout=15_000)
        year_toggle.click(timeout=15_000)
        year_panel.wait_for(state="visible", timeout=15_000)

    month_link = page.locator(f"a[id='{year}{month}']")
    month_link.wait_for(state="visible", timeout=15_000)
    month_link.click(timeout=30_000)
    page.wait_for_function(
        """expected => {
            const selectedYear = document.querySelector('#hdnYear');
            const selectedMonth = document.querySelector('#hdnMonth');
            return selectedYear && selectedMonth
                && selectedYear.value === expected[0]
                && selectedMonth.value === expected[1];
        }""",
        arg=[str(year), str(month)],
        timeout=30_000,
    )
    expected_heading = (
        f"rbi circulars {datetime(year, month, 1):%B} - {year}".lower()
    )
    page.wait_for_function(
        """expected => {
            const heading = document.querySelector('#pnlDetails h2');
            return heading
                && heading.textContent.trim().toLowerCase() === expected;
        }""",
        arg=expected_heading,
        timeout=30_000,
    )
    page.locator("table.tablebg tr").first.wait_for(timeout=30_000)


def read_listing_month(page: Page) -> list[Circular]:
    rows = page.locator("table.tablebg tr")
    row_count = rows.count()
    if row_count == 0:
        raise ValueError("RBI circular listing table did not contain any rows")

    circulars: list[Circular] = []
    for index in range(1, row_count):
        row = rows.nth(index)
        link = row.locator("a.link2").first
        if link.count() == 0:
            continue

        cells = row.locator("td")
        if cells.count() < 5:
            raise ValueError(f"Unexpected RBI circular row structure at row {index + 1}")

        circular_number = re.sub(r"\s+", " ", cells.nth(0).inner_text()).strip()
        href = link.get_attribute("href")
        if not circular_number or not href:
            raise ValueError(f"RBI circular row {index + 1} is missing its number or URL")

        try:
            publication_date = datetime.strptime(
                cells.nth(1).inner_text().strip(), "%d.%m.%Y"
            ).date()
        except ValueError as error:
            raise ValueError(
                f"Unexpected RBI issue date in row {index + 1}: "
                f"{cells.nth(1).inner_text().strip()}"
            ) from error

        source_url = urljoin(LISTING_URL, href)
        source_parts = urlsplit(source_url)
        if (
            source_parts.scheme != "https"
            or source_parts.hostname != "www.rbi.org.in"
            or source_parts.path.lower() != "/scripts/bs_circularindexdisplay.aspx"
        ):
            raise ValueError(f"Unexpected RBI circular URL: {source_url}")

        circulars.append(
            Circular(
                circular_number=circular_number,
                publication_date=publication_date,
                department=cells.nth(2).inner_text().strip(),
                subject=cells.nth(3).inner_text().strip(),
                meant_for=cells.nth(4).inner_text().strip(),
                source_url=source_url,
            )
        )
    return circulars


def collect_eligible_circulars(
    page: Page, seen_urls: set[str], stop_event: Event
) -> list[Circular]:
    page.goto(LISTING_URL, wait_until="domcontentloaded", timeout=60_000)
    page.locator("table.tablebg tr").first.wait_for(timeout=30_000)

    start_year, start_month = current_archive_month(page)
    eligible: list[Circular] = []
    months = iter_archive_months(start_year, start_month)
    for index, (year, month) in enumerate(months):
        if stop_event.is_set():
            break
        if index:
            select_archive_month(page, year, month)

        for circular in read_listing_month(page):
            if circular.publication_date < DATE_CUTOFF or circular.source_url in seen_urls:
                # RBI archive months and rows are listed newest first.
                return eligible
            eligible.append(circular)
    return eligible


def get_pdf_url(detail_page: Page, circular: Circular) -> str:
    detail_page.goto(circular.source_url, wait_until="domcontentloaded", timeout=60_000)
    pdf_link = detail_page.locator("a[id^='APDF_']").first
    pdf_link.wait_for(state="attached", timeout=30_000)
    href = pdf_link.get_attribute("href")
    if not href:
        raise ValueError(f"RBI circular has no PDF URL: {circular.source_url}")

    pdf_url = urljoin(circular.source_url, href)
    pdf_parts = urlsplit(pdf_url)
    if (
        pdf_parts.scheme != "https"
        or pdf_parts.hostname != "rbidocs.rbi.org.in"
        or not pdf_parts.path.lower().endswith(".pdf")
    ):
        raise ValueError(f"Unexpected RBI PDF URL: {pdf_url}")
    return pdf_url


def document_path_for(circular: Circular, pdf_url: str) -> Path:
    subject_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", circular.subject).strip("-")
    subject_slug = subject_slug[:80] or "circular"
    circular_id = parse_qs(urlsplit(circular.source_url).query).get("Id", [""])[0]
    unique_id = circular_id or hashlib.sha256(
        circular.source_url.encode("utf-8")
    ).hexdigest()[:12]
    extension = Path(urlsplit(pdf_url).path).suffix.lower()
    filename = f"{circular.publication_date:%Y%m%d}_{subject_slug}_{unique_id}{extension}"
    return DOCUMENTS_DIR / filename


def download_document(
    context: BrowserContext, detail_page: Page, circular: Circular
) -> Path:
    pdf_url = get_pdf_url(detail_page, circular)
    pdf_page: Page | None = None
    captured_response: list[tuple[int, str, bytes]] = []

    def accept_pdf_confirmation(dialog: Dialog) -> None:
        dialog.accept()

    def capture_pdf_response(route: Route) -> None:
        if captured_response:
            route.continue_()
            return
        response = route.fetch(timeout=60_000)
        captured_response.append(
            (
                response.status,
                response.headers.get("content-type", "unknown"),
                response.body(),
            )
        )
        route.fulfill(response=response)

    context.route(pdf_url, capture_pdf_response)
    detail_page.on("dialog", accept_pdf_confirmation)
    try:
        with context.expect_event(
            "response",
            predicate=lambda response: response.url == pdf_url,
            timeout=60_000,
        ) as response_info:
            with detail_page.expect_popup(timeout=30_000) as popup_info:
                detail_page.locator("a[id^='APDF_']").first.click(timeout=30_000)
            pdf_page = popup_info.value

        if not captured_response:
            response = response_info.value
            raise ValueError(
                f"RBI PDF response could not be captured (HTTP {response.status}): "
                f"{pdf_url}"
            )

        status, content_type, body = captured_response[0]
        if status != 200:
            raise ValueError(f"RBI PDF request returned HTTP {status}: {pdf_url}")
        if not body.startswith(b"%PDF-"):
            raise ValueError(
                f"RBI PDF URL returned non-PDF content ({content_type}): {pdf_url}"
            )

        destination = document_path_for(circular, pdf_url)
        temporary_path = destination.with_suffix(".pdf.part")
        try:
            temporary_path.write_bytes(body)
            temporary_path.replace(destination)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
    finally:
        detail_page.remove_listener("dialog", accept_pdf_confirmation)
        context.unroute(pdf_url, capture_pdf_response)
        if pdf_page is not None and not pdf_page.is_closed():
            pdf_page.close()
    return destination


def append_log(circular: Circular, document_path: Path) -> None:
    with LOG_PATH.open("a", newline="", encoding="utf-8") as log_file:
        writer = csv.DictWriter(log_file, fieldnames=CSV_FIELDS)
        writer.writerow(
            {
                "Date": circular.publication_date.isoformat(),
                "Title": circular.subject,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "location": document_path.relative_to(PROJECT_ROOT).as_posix(),
                "source": "RBI",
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
        circulars = collect_eligible_circulars(listing_page, seen_urls, stop_event)
        new_circulars = [
            circular for circular in circulars if circular.source_url not in seen_urls
        ]
        logger.info(
            "Found %d qualifying RBI circulars; %d have not been collected yet",
            len(circulars),
            len(new_circulars),
        )

        for circular in new_circulars:
            if stop_event.is_set():
                break
            for attempt in range(1, MAX_DOWNLOAD_ATTEMPTS + 1):
                try:
                    document_path = download_document(context, detail_page, circular)
                    append_log(circular, document_path)
                except (PlaywrightError, OSError, ValueError) as error:
                    if attempt == MAX_DOWNLOAD_ATTEMPTS:
                        logger.exception(
                            "Could not collect RBI circular %s after %d attempts; "
                            "it will be retried next poll",
                            circular.source_url,
                            attempt,
                        )
                        break
                    logger.warning(
                        "RBI collection attempt %d/%d failed for %s: %s; "
                        "retrying in %d ms",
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
                logger.info("Saved RBI circular %s to %s", circular.subject, document_path)
                break
    finally:
        listing_page.close()
        detail_page.close()

    return downloaded


def poll_after_sebi(context: BrowserContext, stop_event: Event) -> None:
    if stop_event.is_set():
        return
    seen_urls = initialize_storage()
    downloaded = poll_once(context, seen_urls, stop_event)
    logger.info("RBI poll complete; downloaded %d new documents", downloaded)


