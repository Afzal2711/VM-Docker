"""The server refuses to start on a damaged SQLite file and explains how to recover."""

import sqlite3

import pytest

from database.integrity import DatabaseCorruptError, check_database_file


def test_missing_file_is_fine(tmp_path):
    check_database_file(tmp_path / "absent.sqlite3")


def test_healthy_database_passes(tmp_path):
    path = tmp_path / "ok.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE item (id INTEGER PRIMARY KEY, name TEXT)")
    connection.commit()
    connection.close()
    check_database_file(path)


def test_damaged_file_is_reported_with_recovery_steps(tmp_path):
    path = tmp_path / "bad.sqlite3"
    path.write_bytes(b"this is not a sqlite database" * 200)
    with pytest.raises(DatabaseCorruptError) as error:
        check_database_file(path)
    assert "damaged" in str(error.value)
    assert "restore a backup" in str(error.value)
