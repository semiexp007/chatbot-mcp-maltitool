from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("wikipedia")
logger = logging.getLogger("mcp.wikipedia")
if not logger.handlers:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

_DEFAULT_UA = (
    "mcp-tool-assistant/0.1 (+https://example.com) — set WIKI_USER_AGENT in .env with your contact"
)


def _wiki_host() -> str:
    raw = os.getenv("WIKI_SITE_HOST", "en.wikipedia.org").strip()
    raw = raw.rstrip("/")
    if raw.startswith("http://"):
        raw = raw.removeprefix("http://")
    elif raw.startswith("https://"):
        raw = raw.removeprefix("https://")
    return raw.split("/")[0] if raw else "en.wikipedia.org"


def _user_agent() -> str:
    ua = os.getenv("WIKI_USER_AGENT", "").strip()
    return ua if ua else _DEFAULT_UA


def _client(timeout: float = 10.0) -> httpx.Client:
    return httpx.Client(
        timeout=timeout,
        headers={"User-Agent": _user_agent(), "Accept": "application/json"},
        follow_redirects=True,
    )


def _search_url(host: str) -> str:
    return f"https://{host}/w/rest.php/v1/search/title"


def _summary_path(host: str, page_title: str) -> str:
    safe = page_title.replace(" ", "_")
    encoded = quote(safe, safe="")
    return f"https://{host}/api/rest_v1/page/summary/{encoded}"


def _error_response(
    message: str,
    *,
    http_status: int | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "status": "error",
        "message": message,
    }
    if http_status is not None:
        out["http_status"] = http_status
    if detail is not None:
        out["detail"] = detail[:500] if len(detail) > 500 else detail
    return out


@mcp.tool()
def wiki_search(query: str) -> dict[str, Any]:
    """Search Wikipedia pages by query and return top matches."""
    host = _wiki_host()
    url = _search_url(host)
    try:
        with _client() as client:
            response = client.get(url, params={"q": query, "limit": 5})
    except httpx.TimeoutException:
        logger.warning("wiki_search timeout host=%s", host)
        return _error_response("Wikipedia search timed out. Try again later.")
    except httpx.RequestError as exc:
        logger.warning("wiki_search request error: %s", exc)
        return _error_response(f"Wikipedia search request failed: {exc}")

    if response.status_code >= 400:
        logger.error(
            "wiki_search HTTP %s host=%s body=%s",
            response.status_code,
            host,
            response.text[:200],
        )
        return _error_response(
            f"Wikipedia search returned HTTP {response.status_code}",
            http_status=response.status_code,
            detail=response.text,
        )

    try:
        payload = response.json()
    except ValueError:
        return _error_response("Wikipedia search returned invalid JSON", detail=response.text)

    pages = payload.get("pages", [])
    return {
        "query": query,
        "wiki_host": host,
        "results": [
            {"title": page.get("title"), "description": page.get("description")}
            for page in pages
        ],
    }


@mcp.tool()
def wiki_summary(page_title: str) -> dict[str, Any]:
    """Get a concise Wikipedia summary for a page title."""
    host = _wiki_host()
    path = _summary_path(host, page_title)
    try:
        with _client() as client:
            response = client.get(path)
    except httpx.TimeoutException:
        logger.warning("wiki_summary timeout host=%s title=%s", host, page_title)
        return _error_response("Wikipedia summary timed out. Try again later.")
    except httpx.RequestError as exc:
        logger.warning("wiki_summary request error: %s", exc)
        return _error_response(f"Wikipedia summary request failed: {exc}")

    if response.status_code == 404:
        return {"page_title": page_title, "found": False, "summary": ""}

    if response.status_code >= 400:
        logger.error(
            "wiki_summary HTTP %s host=%s title=%s body=%s",
            response.status_code,
            host,
            page_title,
            response.text[:200],
        )
        return _error_response(
            f"Wikipedia summary returned HTTP {response.status_code}",
            http_status=response.status_code,
            detail=response.text,
        )

    try:
        payload = response.json()
    except ValueError:
        return _error_response("Wikipedia summary returned invalid JSON", detail=response.text)

    return {
        "page_title": page_title,
        "found": True,
        "summary": payload.get("extract", ""),
        "canonical_url": payload.get("content_urls", {}).get("desktop", {}).get("page", ""),
        "wiki_host": host,
    }


if __name__ == "__main__":
    mcp.run()
