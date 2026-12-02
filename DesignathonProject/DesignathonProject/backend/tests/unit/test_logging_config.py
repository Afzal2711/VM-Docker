import json
import logging

import pytest

from config import settings
from utils.logging_config import (
    JsonFormatter,
    PrefixFilter,
    bind_request,
    bind_user,
    current_request_id,
    mask_email,
    sanitize,
    setup_logging,
)


@pytest.fixture
def log_dir(tmp_path):
    setup_logging(tmp_path, console=False)
    yield tmp_path
    setup_logging(settings.log_dir, console=False)


def test_sanitize_escapes_line_breaks_so_entries_cannot_be_forged():
    assert sanitize("ok\r\n2026-01-01 INFO forged") == "ok\\r\\n2026-01-01 INFO forged"


def test_sanitize_truncates_long_values():
    assert sanitize("x" * 50, limit=10) == "x" * 10 + "...[truncated]"


@pytest.mark.parametrize(
    ("email", "masked"),
    [("Ananya.Rao@Arthveda.in", "a***@arthveda.in"), ("not-an-email", "***")],
)
def test_mask_email_keeps_only_the_first_letter_and_domain(email, masked):
    assert mask_email(email) == masked


def test_prefix_filter_matches_the_logger_and_its_children_only():
    prefix_filter = PrefixFilter(("services.circulars",))
    record = lambda name: logging.LogRecord(name, logging.INFO, __file__, 1, "m", None, None)  # noqa: E731
    assert prefix_filter.filter(record("services.circulars"))
    assert prefix_filter.filter(record("services.circulars.pipeline"))
    assert not prefix_filter.filter(record("services.circularsx"))


def test_request_context_is_attached_to_log_lines(log_dir):
    bind_request("req-12345678")
    bind_user(42)
    logging.getLogger("services.circulars.pipeline").info("stage done")
    line = (log_dir / "pipeline.log").read_text(encoding="utf-8")
    assert "[req-12345678 user=42]" in line and "stage done" in line
    assert current_request_id() == "req-12345678"


def test_categories_are_routed_to_their_own_files(log_dir):
    logging.getLogger("aegis.security").warning("security event")
    logging.getLogger("sebi_circular_monitor").info("collector event")
    logging.getLogger("routers.something").info("general event")

    assert "security event" in (log_dir / "security.log").read_text(encoding="utf-8")
    assert "collector event" in (log_dir / "automation.log").read_text(encoding="utf-8")
    app_log = (log_dir / "app.log").read_text(encoding="utf-8")
    assert all(text in app_log for text in ("security event", "collector event", "general event"))
    assert "general event" not in (log_dir / "security.log").read_text(encoding="utf-8")
    assert "security event" in (log_dir / "error.log").read_text(encoding="utf-8")
    assert "general event" not in (log_dir / "error.log").read_text(encoding="utf-8")


def test_user_text_cannot_add_lines_to_a_log_file(log_dir):
    logging.getLogger("routers.x").info("value=%s", "evil\nFAKE ENTRY")
    lines = (log_dir / "app.log").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and "evil\\nFAKE ENTRY" in lines[0]


def test_json_formatter_writes_one_parseable_object():
    record = logging.LogRecord("aegis.access", logging.INFO, __file__, 7, "GET %s", ("/api",), None)
    record.request_id, record.user = "abc", "3"
    entry = json.loads(JsonFormatter().format(record))
    assert entry["message"] == "GET /api" and entry["request_id"] == "abc" and entry["level"] == "INFO"


def test_setup_logging_can_be_called_repeatedly_without_duplicate_handlers(log_dir):
    setup_logging(log_dir, console=False)
    setup_logging(log_dir, console=False)
    logging.getLogger("routers.x").info("once")
    assert (log_dir / "app.log").read_text(encoding="utf-8").count("once") == 1
