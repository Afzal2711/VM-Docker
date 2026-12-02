"""Environment parsing helpers."""

import pytest

import config


@pytest.mark.parametrize(("value", "expected"), [
    ("1", True), ("true", True), ("YES", True), (" on ", True),
    ("0", False), ("false", False), ("no", False), ("anything", False),
])
def test_flag_parses_switches(monkeypatch, value, expected):
    monkeypatch.setenv("AEGIS_TEST_FLAG", value)
    assert config._flag("AEGIS_TEST_FLAG", not expected) is expected


@pytest.mark.parametrize("value", [None, "", "   "])
def test_flag_falls_back_to_default(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("AEGIS_TEST_FLAG", raising=False)
    else:
        monkeypatch.setenv("AEGIS_TEST_FLAG", value)
    assert config._flag("AEGIS_TEST_FLAG", True) is True


def test_list_splits_and_trims(monkeypatch):
    monkeypatch.setenv("AEGIS_TEST_LIST", " https://a.example , ,https://b.example ")
    assert config._list("AEGIS_TEST_LIST", "") == ("https://a.example", "https://b.example")


def test_list_uses_default_when_unset(monkeypatch):
    monkeypatch.delenv("AEGIS_TEST_LIST", raising=False)
    assert config._list("AEGIS_TEST_LIST", "x,y") == ("x", "y")


def test_secure_defaults():
    assert "*" not in config.settings.cors_origins
    assert config.settings.enable_docs is False
    assert config.settings.max_upload_mb > 0
