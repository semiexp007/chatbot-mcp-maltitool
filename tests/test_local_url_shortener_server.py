import tempfile
from pathlib import Path

import pytest

from mcp_servers.local_url_shortener_server import shorten_url


@pytest.fixture
def isolated_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        db_file = Path(tmp) / "test.db"
        monkeypatch.setenv("URL_SHORTENER_DB_PATH", str(db_file))
        monkeypatch.setenv("SHORTENER_PUBLIC_BASE_URL", "https://app.test")
        yield


def test_shorten_url_tool_success(isolated_db):
    out = shorten_url(url="https://example.com/long/path", alias="abc123")
    assert out["status"] == "success"
    assert out["short_url"] == "https://app.test/r/abc123"
    assert out["code"] == "abc123"


def test_shorten_url_tool_error_on_duplicate(isolated_db):
    shorten_url(url="https://a.com", alias="dupalias")
    out = shorten_url(url="https://b.com", alias="dupalias")
    assert out["status"] == "error"
    assert "taken" in out["message"].lower()
