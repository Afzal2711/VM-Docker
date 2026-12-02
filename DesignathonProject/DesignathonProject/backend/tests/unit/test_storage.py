"""Uploaded file names and content-addressed storage."""

from types import SimpleNamespace

import pytest

from services.circulars import storage


@pytest.mark.parametrize(("raw", "expected"), [
    ("SEBI circular.pdf", "SEBI circular.pdf"),
    ("../../etc/passwd", "passwd"),
    ("..\\..\\windows\\system32\\evil.pdf", "evil.pdf"),
    ("/abs/path/report.pdf", "report.pdf"),
    ('quote"<script>.pdf', "quotescript.pdf"),
    ("tab\tand\nnewline.pdf", "tabandnewline.pdf"),
    ("...", "circular.pdf"),
    ("", "circular.pdf"),
    (None, "circular.pdf"),
])
def test_safe_file_name(raw, expected):
    assert storage.safe_file_name(raw) == expected


def test_safe_file_name_is_length_capped():
    assert len(storage.safe_file_name("a" * 500 + ".pdf")) == 200


def test_files_are_stored_by_hash_with_a_fixed_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "settings", SimpleNamespace(uploads_dir=tmp_path))
    data = b"%PDF-1.4 test"
    digest = storage.compute_source_hash(data)
    path = storage.save_source_file(data, digest)
    assert path == tmp_path / f"{digest}.pdf"
    assert path.read_bytes() == data
    assert storage.save_source_file(data, digest) == path


def test_hash_is_sha256_hex():
    assert storage.compute_source_hash(b"") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
