"""Application-wide logging: one rotating file per category in LOG_DIR, each line tagged with the request it belongs to.

Files written to LOG_DIR:
    app.log         everything at LOG_LEVEL and above
    error.log       warnings, errors and stack traces only
    access.log      one line per HTTP request and WebSocket session
    security.log    sign-ins, lockouts, denied requests, user administration, deletions
    pipeline.log    circular processing, gap analysis, action planning, the assistant and LLM calls
    automation.log  the Playwright SEBI/RBI circular collectors
    frontend.log    errors reported by the browser app
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

ACCESS_LOGGER = "aegis.access"
SECURITY_LOGGER = "aegis.security"
FRONTEND_LOGGER = "aegis.frontend"

# Each file collects the loggers whose names start with one of these prefixes.
CATEGORY_LOGGERS: dict[str, tuple[str, ...]] = {
    "access.log": (ACCESS_LOGGER,),
    "security.log": (SECURITY_LOGGER,),
    "pipeline.log": (
        "services.circulars",
        "services.gap_analysis",
        "services.action_plans",
        "services.assistant",
        "services.company_graph",
        "services.graph_ingestion_service",
        "services.task_registry",
        "utils.llm",
    ),
    "automation.log": ("services.automation", "sebi_circular_monitor", "rbi_circular_monitor"),
    "frontend.log": (FRONTEND_LOGGER,),
}

# Per-request details shared with every log line written while the request is handled. The dict is mutable so a
# dependency running in a copied context (sync dependencies run in a thread pool) can still record the user.
_request_context: ContextVar[dict | None] = ContextVar("aegis_request_context", default=None)

_HANDLER_MARK = "_aegis_handler"


def bind_request(request_id: str) -> dict:
    context = {"request_id": request_id, "user": "-"}
    _request_context.set(context)
    return context


def bind_user(user_id: int | str) -> None:
    context = _request_context.get()
    if context is not None:
        context["user"] = str(user_id)


def current_request_id() -> str:
    context = _request_context.get()
    return context["request_id"] if context else "-"


def sanitize(value: object, limit: int = 2000) -> str:
    """Neutralises CR/LF so user-supplied text cannot forge extra log lines (CWE-117), and caps its length."""
    text = str(value).replace("\r", "\\r").replace("\n", "\\n")
    return text if len(text) <= limit else f"{text[:limit]}...[truncated]"


def mask_email(email: str) -> str:
    """Keeps enough of an address to correlate attempts without writing the full personal data to disk."""
    local, _, domain = email.strip().lower().partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


class ContextFilter(logging.Filter):
    """Adds request_id and user to every record and escapes line breaks in the message."""

    def filter(self, record: logging.LogRecord) -> bool:
        context = _request_context.get()
        record.request_id = context["request_id"] if context else "-"
        record.user = context["user"] if context else "-"
        if not getattr(record, "_aegis_sanitized", False):
            try:
                message = record.getMessage()
            except (TypeError, ValueError):
                message = f"{record.msg} {record.args}"
            record.msg = sanitize(message, limit=8000)
            record.args = None
            record._aegis_sanitized = True
        return True


class PrefixFilter(logging.Filter):
    def __init__(self, prefixes: tuple[str, ...]):
        super().__init__()
        self.prefixes = prefixes

    def filter(self, record: logging.LogRecord) -> bool:
        return any(record.name == prefix or record.name.startswith(f"{prefix}.") for prefix in self.prefixes)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "user": getattr(record, "user", "-"),
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
            "thread": record.threadName,
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


TEXT_FORMAT = "%(asctime)s.%(msecs)03d %(levelname)-8s [%(request_id)s user=%(user)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _formatter(log_format: str) -> logging.Formatter:
    return JsonFormatter() if log_format == "json" else logging.Formatter(TEXT_FORMAT, DATE_FORMAT)


def setup_logging(
    log_dir: Path,
    level: str = "INFO",
    log_format: str = "text",
    max_mb: int = 10,
    backups: int = 10,
    console: bool = True,
) -> None:
    """Configures the root logger. Safe to call more than once: earlier Aegis handlers are replaced."""
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    for handler in [h for h in root.handlers if getattr(h, _HANDLER_MARK, False)]:
        root.removeHandler(handler)
        handler.close()

    numeric_level = logging.getLevelName(level) if isinstance(logging.getLevelName(level), int) else logging.INFO
    root.setLevel(numeric_level)
    formatter = _formatter(log_format)
    context_filter = ContextFilter()

    def add(handler: logging.Handler, handler_level: int, prefixes: tuple[str, ...] | None = None) -> None:
        handler.setLevel(handler_level)
        handler.setFormatter(formatter)
        handler.addFilter(context_filter)
        if prefixes:
            handler.addFilter(PrefixFilter(prefixes))
        setattr(handler, _HANDLER_MARK, True)
        root.addHandler(handler)

    def rotating(name: str) -> RotatingFileHandler:
        return RotatingFileHandler(
            log_dir / name, maxBytes=max_mb * 1024 * 1024, backupCount=backups, encoding="utf-8", delay=True
        )

    add(rotating("app.log"), numeric_level)
    add(rotating("error.log"), logging.WARNING)
    for file_name, prefixes in CATEGORY_LOGGERS.items():
        add(rotating(file_name), numeric_level, prefixes)
    if console:
        add(logging.StreamHandler(sys.stdout), numeric_level)

    # Uvicorn's own access lines are replaced by access.log; its server messages flow into app.log.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # Chatty libraries: keep their warnings, drop per-call noise.
    for name in ("httpx", "httpcore", "neo4j", "google_genai", "urllib3", "sentence_transformers", "aiosqlite",
                 "tortoise", "multipart", "asyncio"):
        logging.getLogger(name).setLevel(max(numeric_level, logging.WARNING))
