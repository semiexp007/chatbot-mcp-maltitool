from __future__ import annotations

import os
import re
import secrets
import sqlite3
from pathlib import Path


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def db_path() -> Path:
    raw = os.getenv("URL_SHORTENER_DB_PATH", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (_project_root() / "data" / "url_shortener.db").resolve()


def public_base_url() -> str:
    return os.getenv("SHORTENER_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def _connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS short_links (
            code TEXT PRIMARY KEY,
            target_url TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()
    return conn


_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{3,32}$")


def _random_code() -> str:
    return secrets.token_urlsafe(6)[:8].replace("-", "x")


def shorten(
    target_url: str,
    alias: str | None = None,
    description: str | None = None,
) -> tuple[str, str]:
    """Insert mapping; return (code, full_short_url)."""
    code = (alias or "").strip() or _random_code()
    if not _CODE_RE.match(code):
        raise ValueError(
            "alias must be 3-32 chars: letters, digits, underscore, hyphen only"
        )

    conn = _connect()
    try:
        try:
            conn.execute(
                "INSERT INTO short_links (code, target_url, description) VALUES (?, ?, ?)",
                (code, target_url, description),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"code or alias already taken: {code}") from exc
    finally:
        conn.close()

    base = public_base_url()
    return code, f"{base}/r/{code}"


def resolve(code: str) -> str | None:
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT target_url FROM short_links WHERE code = ?", (code,)
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()
