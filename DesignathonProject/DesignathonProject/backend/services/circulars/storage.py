"""Content-addressed storage for uploaded circular files."""

import hashlib
from pathlib import Path

from config import settings


def compute_source_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_file_name(file_name: str | None, default: str = "circular.pdf", max_length: int = 200) -> str:
    """The client's file name reduced to a display-safe base name: no directories, control characters or quotes."""
    base = Path((file_name or "").replace("\\", "/")).name
    cleaned = "".join(char for char in base if char.isprintable() and char not in '"<>|*?:').strip(" .")
    return cleaned[:max_length] or default


def save_source_file(data: bytes, source_hash: str) -> Path:
    """Stores the file under its content hash; only verified PDFs reach here, so the extension is fixed."""
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    path = settings.uploads_dir / f"{source_hash}.pdf"
    if not path.exists():
        path.write_bytes(data)
    return path
