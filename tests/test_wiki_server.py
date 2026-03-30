from mcp_servers import wiki_server as wiki


class FakeResponse:
    def __init__(self, status_code: int, json_data=None, text: str = ""):
        self.status_code = status_code
        self._json = json_data
        self.text = text or (str(json_data) if json_data is not None else "")

    def json(self):
        if self._json is None:
            raise ValueError("not json")
        return self._json


class FakeClient:
    def __init__(self, handler):
        self._handler = handler
        self.last_headers = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def get(self, url, params=None):
        return self._handler(url, params)


def test_wiki_search_success(monkeypatch):
    monkeypatch.setenv("WIKI_SITE_HOST", "en.wikipedia.org")
    monkeypatch.setenv("WIKI_USER_AGENT", "test-agent/1.0")

    def handler(url, params):
        assert "en.wikipedia.org" in url
        assert params["q"] == "Paris"
        assert params["limit"] == 5
        return FakeResponse(
            200,
            {
                "pages": [
                    {"title": "Paris", "description": "Capital city"},
                ]
            },
        )

    monkeypatch.setattr(wiki, "_client", lambda timeout=10.0: FakeClient(handler))

    out = wiki.wiki_search("Paris")
    assert "results" in out
    assert out["query"] == "Paris"
    assert out["wiki_host"] == "en.wikipedia.org"
    assert out["results"][0]["title"] == "Paris"


def test_wiki_search_http_error(monkeypatch):
    monkeypatch.setenv("WIKI_SITE_HOST", "en.wikipedia.org")
    monkeypatch.setenv("WIKI_USER_AGENT", "test-agent/1.0")

    def handler(url, params):
        return FakeResponse(429, text="slow down")

    monkeypatch.setattr(wiki, "_client", lambda timeout=10.0: FakeClient(handler))
    out = wiki.wiki_search("x")
    assert out["status"] == "error"
    assert out["http_status"] == 429


def test_wiki_summary_not_found(monkeypatch):
    monkeypatch.setenv("WIKI_SITE_HOST", "en.wikipedia.org")
    monkeypatch.setenv("WIKI_USER_AGENT", "test-agent/1.0")

    def handler(url, params):
        assert params is None
        return FakeResponse(404, text="not found")

    monkeypatch.setattr(wiki, "_client", lambda timeout=10.0: FakeClient(handler))
    out = wiki.wiki_summary("NonexistentPageXYZ123")
    assert out["found"] is False
    assert out["summary"] == ""


def test_wiki_summary_success(monkeypatch):
    monkeypatch.setenv("WIKI_SITE_HOST", "en.wikipedia.org")
    monkeypatch.setenv("WIKI_USER_AGENT", "test-agent/1.0")

    def handler(url, params):
        assert "page/summary" in url
        return FakeResponse(
            200,
            {
                "extract": "Summary text",
                "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Paris"}},
            },
        )

    monkeypatch.setattr(wiki, "_client", lambda timeout=10.0: FakeClient(handler))
    out = wiki.wiki_summary("Paris")
    assert out["found"] is True
    assert out["summary"] == "Summary text"
    assert "paris" in out["canonical_url"].lower()


def test_wiki_host_strips_scheme(monkeypatch):
    monkeypatch.setenv("WIKI_SITE_HOST", "https://fr.wikipedia.org")
    monkeypatch.setenv("WIKI_USER_AGENT", "test-agent/1.0")
    assert wiki._wiki_host() == "fr.wikipedia.org"


def test_client_sends_user_agent(monkeypatch):
    monkeypatch.setenv("WIKI_USER_AGENT", "MyBot/1.0 (a@b.c)")
    client = wiki._client()
    try:
        assert client.headers["User-Agent"] == "MyBot/1.0 (a@b.c)"
        assert "application/json" in client.headers.get("Accept", "")
    finally:
        client.close()
