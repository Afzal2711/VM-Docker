"""Start-up check that the SQLite file is readable, so a damaged database stops the server with one clear message
instead of failing request after request with "database disk image is malformed"."""

import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_REPORTED_PROBLEMS = 5


class DatabaseCorruptError(RuntimeError):
    pass


def check_database_file(path: Path) -> None:
    """Raises DatabaseCorruptError when the existing database file fails SQLite's quick integrity check."""
    if not path.is_file():
        return
    try:
        connection = sqlite3.connect(path, timeout=10)
        try:
            problems = [row[0] for row in connection.execute("PRAGMA quick_check").fetchall() if row[0] != "ok"]
        finally:
            connection.close()
    except sqlite3.DatabaseError as error:
        problems = [str(error)]
    if problems:
        shown = "; ".join(problems[:MAX_REPORTED_PROBLEMS])
        raise DatabaseCorruptError(
            f"The SQLite database {path} is damaged ({shown}). Stop every process using it, move db.sqlite3, "
            f"db.sqlite3-wal and db.sqlite3-shm out of the way (or restore a backup of all three), then start the "
            f"server again; it re-creates the schema and seed data on an empty database."
        )
    logger.info("SQLite database %s passed the integrity check", path)
