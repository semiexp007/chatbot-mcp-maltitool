import os
import tempfile
from pathlib import Path

import pytest

from providers import local_shortener_store as store


@pytest.fixture
def isolated_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "test.db"
        monkeypatch.setenv("URL_SHORTENER_DB_PATH", str(db_file))
        monkeypatch.setenv("SHORTENER_PUBLIC_BASE_URL", "https://example.test")
        yield db_file


def test_shorten_and_resolve_roundtrip(isolated_db):
    code, short_url = store.shorten("https://long.example/a/b", alias="mylink")
    assert code == "mylink"
    assert short_url == "https://example.test/r/mylink"
    assert store.resolve("mylink") == "https://long.example/a/b"


def test_shorten_rejects_invalid_alias(isolated_db):
    with pytest.raises(ValueError):
        store.shorten("https://x.com", alias="bad alias spaces")


def test_shorten_duplicate_alias(isolated_db):
    store.shorten("https://one.com", alias="dup")
    with pytest.raises(ValueError):
        store.shorten("https://two.com", alias="dup")
