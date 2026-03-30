from __future__ import annotations

import logging
import os
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

from providers.local_shortener_store import shorten

mcp = FastMCP("local_url_shortener")
logger = logging.getLogger("mcp.local_url_shortener")
if not logger.handlers:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


@mcp.tool()
def shorten_url(
    url: str,
    alias: str | None = None,
    tags: str | list[str] | None = None,
    expires_at: str | None = None,
    description: str | None = None,
    domain: str | None = None,
) -> dict[str, Any]:
    """
    Shorten a URL using this project's own shortener (stored locally).
    tags, expires_at, and domain are ignored (kept for compatibility with older prompts).
    """
    if not url or not url.strip():
        raise ValueError("url is required")
    if tags or expires_at or domain:
        logger.info(
            "Ignoring unsupported fields tags=%s expires_at=%s domain=%s",
            bool(tags),
            bool(expires_at),
            bool(domain),
        )
    try:
        code, short_url = shorten(url.strip(), alias=alias, description=description)
    except ValueError as exc:
        logger.warning("shorten failed: %s", exc)
        return {"status": "error", "message": str(exc)}
    logger.info("shortened code=%s", code)
    return {
        "status": "success",
        "short_url": short_url,
        "code": code,
        "target_url": url.strip(),
        "provider": "local",
    }


if __name__ == "__main__":
    mcp.run()
