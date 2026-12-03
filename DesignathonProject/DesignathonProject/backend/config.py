import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


def _flag(name: str, default: bool) -> bool:
    """Reads a true/false switch from the environment: 1, true, yes and on mean true; anything else means false."""
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str, default: str) -> tuple[str, ...]:
    """Reads a comma-separated list from the environment, ignoring blanks."""
    return tuple(item.strip() for item in (os.getenv(name) or default).split(",") if item.strip())


def _allowed_hosts() -> tuple[str, ...]:
    hosts = _list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
    render_hostname = (os.getenv("RENDER_EXTERNAL_HOSTNAME") or "").strip()
    if render_hostname and "*" not in hosts and render_hostname not in hosts:
        hosts += (render_hostname,)
    return hosts


def _embedding_model_path() -> str:
    model_path = (BASE_DIR / (os.getenv("EMBED_MODEL_PATH") or "../Embedding_model")).resolve()
    nested_model_path = model_path / "Embedding_model"
    if not (model_path / "modules.json").is_file() and (nested_model_path / "modules.json").is_file():
        model_path = nested_model_path
    return str(model_path)


def _auth_secret() -> str:
    """The key that signs sign-in tokens. AUTH_SECRET wins; otherwise one is generated once and kept in
    backend/.auth_secret so sessions survive a server restart."""
    configured = (os.getenv("AUTH_SECRET") or "").strip()
    if configured:
        return configured
    stored = BASE_DIR / ".auth_secret"
    if stored.is_file() and stored.read_text(encoding="utf-8").strip():
        return stored.read_text(encoding="utf-8").strip()
    generated = secrets.token_hex(32)
    stored.write_text(generated, encoding="utf-8")
    return generated


@dataclass(frozen=True)
class Settings:
    # true: the company graph (policies, controls, systems, owners) lives in Neo4j.
    # false: it is ingested into and read from SQLite, and Neo4j is not needed.
    neo4j_flag: bool = _flag("NEO4J_FLAG", True)
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user: str = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "")
    neo4j_database: str = os.getenv("NEO4J_DATABASE", "regulatory-monitor")
    embed_model_path: str = _embedding_model_path()
    use_cloud_embed: bool = _flag("USE_CLOUD_EMBED", False)

    # Sign-in for compliance officers, action owners and administrators. Seeded and invited accounts use
    # SEED_USER_PASSWORD, so change it (or the password hashes) outside of demos.
    auth_secret: str = _auth_secret()
    auth_token_hours: int = int(os.getenv("AUTH_TOKEN_HOURS") or 12)
    seed_user_password: str = os.getenv("SEED_USER_PASSWORD") or "aegis-access"

    # HTTP hardening. Only the listed browser origins may call the API; list the deployed frontend URL here.
    cors_origins: tuple[str, ...] = _list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    # Host headers the API answers to (Host header attack protection); "*" accepts any.
    allowed_hosts: tuple[str, ...] = _allowed_hosts()
    # The interactive API docs (/docs, /redoc, /openapi.json) are off unless switched on, so production does not
    # publish the API surface.
    enable_docs: bool = _flag("ENABLE_API_DOCS", False)
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB") or 25)
    # Failed sign-ins allowed per email and client address within the window before further attempts are refused.
    login_max_failures: int = int(os.getenv("LOGIN_MAX_FAILURES") or 5)
    login_window_seconds: int = int(os.getenv("LOGIN_WINDOW_SECONDS") or 900)
    # Assistant questions each person may ask per minute; every question costs LLM calls.
    assistant_per_minute: int = int(os.getenv("ASSISTANT_PER_MINUTE") or 20)
    # Browser error reports accepted per client address per minute (they need no sign-in).
    client_logs_per_minute: int = int(os.getenv("CLIENT_LOGS_PER_MINUTE") or 30)

    # Logging. Every category gets its own rotating file in LOG_DIR; LOG_FORMAT=json writes one JSON object per line
    # for log shippers (ELK, Splunk, Loki).
    log_dir: Path = Path(os.getenv("LOG_DIR") or BASE_DIR.parent / "logs")
    log_level: str = (os.getenv("LOG_LEVEL") or "INFO").upper()
    log_format: str = (os.getenv("LOG_FORMAT") or "text").lower()
    log_max_mb: int = int(os.getenv("LOG_MAX_MB") or 10)
    log_backups: int = int(os.getenv("LOG_BACKUPS") or 10)
    log_to_console: bool = _flag("LOG_TO_CONSOLE", True)

    # Playwright-based SEBI/RBI circular collectors. They are OFF unless CIRCULAR_MONITOR_ENABLED=true; when on,
    # they open a visible browser window unless CIRCULAR_MONITOR_HEADLESS=true.
    circular_monitor_enabled: bool = _flag("CIRCULAR_MONITOR_ENABLED", False)
    circular_monitor_headless: bool = _flag("CIRCULAR_MONITOR_HEADLESS", False)

    # OCR for scanned PDFs (pages with no text layer), through Tesseract. OCR_TESSDATA_DIR and OCR_TESSERACT_PATH
    # are only needed when Tesseract is not on PATH or its language data is somewhere unusual.
    ocr_enabled: bool = _flag("OCR_ENABLED", True)
    ocr_language: str = os.getenv("OCR_LANGUAGE") or "eng"
    ocr_dpi: int = int(os.getenv("OCR_DPI") or 300)
    ocr_tesseract_path: str = os.getenv("OCR_TESSERACT_PATH") or ""
    ocr_tessdata_dir: str = os.getenv("OCR_TESSDATA_DIR") or ""
    # A page with fewer extractable characters than this is treated as a scan and read with OCR.
    ocr_min_page_chars: int = int(os.getenv("OCR_MIN_PAGE_CHARS") or 25)

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    gemini_temperature: float = float(os.getenv("GEMINI_TEMPERATURE") or 0.2)

    chunks_per_batch: int = int(os.getenv("CHUNKS_PER_BATCH") or 3)
    obligations_per_batch: int = int(os.getenv("OBLIGATIONS_PER_BATCH") or 3)
    action_due_buffer_days: int = int(os.getenv("ACTION_DUE_BUFFER_DAYS") or 7)
    extraction_concurrency: int = int(os.getenv("EXTRACTION_CONCURRENCY") or 2)
    duplicate_similarity: float = float(os.getenv("DUPLICATE_SIMILARITY") or 0.92)
    applicability_vector_threshold: float = float(os.getenv("APPLICABILITY_VECTOR_THRESHOLD") or 0.85)

    documents_dir: Path = BASE_DIR / "documents"
    data_dir: Path = BASE_DIR / "data"
    schemas_dir: Path = BASE_DIR / "schemas"
    uploads_dir: Path = Path(os.getenv("UPLOADS_DIR") or BASE_DIR / "uploads" / "circulars")
    extracted_dir: Path = Path(os.getenv("EXTRACTED_DIR") or BASE_DIR / "extracted")
    sqlite_path: Path = Path(os.getenv("SQLITE_PATH") or BASE_DIR / "db.sqlite3")

    handbook_pdf_name: str = "Arthveda_Securities_Policy_Handbook.pdf"
    control_register_name: str = "Arthveda_Control_Register.xlsx"
    extracted_graph_name: str = "arthveda_org_graph.extracted.json"
    graph_schema_name: str = "graph_schema.json"

    @property
    def handbook_pdf_path(self) -> Path:
        return self.documents_dir / self.handbook_pdf_name

    @property
    def control_register_path(self) -> Path:
        return self.documents_dir / self.control_register_name

    @property
    def extracted_graph_path(self) -> Path:
        return self.data_dir / self.extracted_graph_name

    @property
    def graph_schema_path(self) -> Path:
        return self.schemas_dir / self.graph_schema_name


settings = Settings()
