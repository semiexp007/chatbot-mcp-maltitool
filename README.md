# MCP Tool Assistant

Web chat assistant that uses real MCP servers to:
- calculate arithmetic expressions
- retrieve information from Wikipedia
- shorten long URLs with a **built-in** shortener (SQLite + FastAPI redirect)
- answer users through an OpenAI tool-calling orchestrator

## Architecture
- **Web client**: static HTML/JS chat UI
- **Host**: FastAPI API (`/chat`, `/r/{code}` redirect) and orchestration
- **MCP servers**:
  - calculator server (`calculate`)
  - wikipedia server (`wiki_search`, `wiki_summary`)
  - local URL shortener MCP server (`shorten_url`)

Short links look like `{SHORTENER_PUBLIC_BASE_URL}/r/{code}` and resolve via the same FastAPI app that serves chat.

## Setup
1. Create virtual environment and install:
   - `pip install -e .[dev]`
2. Copy env:
   - `copy .env.example .env` (Windows)
3. Set in `.env`:
   - `OPENAI_API_KEY=...`
   - `SHORTENER_PUBLIC_BASE_URL=http://127.0.0.1:8000` (or your public URL when deployed)
   - `WIKI_USER_AGENT=mcp-tool-assistant/0.1 (you@example.com)` — Wikimedia asks for a descriptive User-Agent with contact info
   - Optional: `WIKI_SITE_HOST=en.wikipedia.org` — hostname only (switch language wikis, e.g. `fr.wikipedia.org`)

## Run
- `uvicorn host.app:app --app-dir src --reload`
- Open `http://127.0.0.1:8000`

## Docker

Prerequisites: [Docker](https://docs.docker.com/get-docker/) and Docker Compose v2.

1. From the project root, create `.env` (see [Setup](#setup)) with at least `OPENAI_API_KEY`, `WIKI_USER_AGENT`, and optionally `OPENAI_MODEL`.

2. Build and run:

   ```bash
   docker compose up --build
   ```

3. Open `http://localhost:8000` (or the host/port you mapped).

Compose sets `URL_SHORTENER_DB_PATH=/app/data/url_shortener.db` and mounts a named volume so short links survive container restarts.

**Short link URLs in Docker:** set `SHORTENER_PUBLIC_BASE_URL` in `.env` to the URL users use in the browser (e.g. `http://localhost:8000`, or `https://yourdomain.com` behind a reverse proxy). If you publish a different host port, e.g. `8080:8000`, use `SHORTENER_PUBLIC_BASE_URL=http://localhost:8080`.

**Image only (no Compose):**

   ```bash
   docker build -t mcp-tool-assistant .
   docker run --rm -p 8000:8000 --env-file .env \
     -e SHORTENER_PUBLIC_BASE_URL=http://localhost:8000 \
     -e URL_SHORTENER_DB_PATH=/app/data/url_shortener.db \
     -v mcp-assistant-data:/app/data \
     mcp-tool-assistant
   ```

## Sample prompts
- `Calculate (24*7)+10/2`
- `What is 1250 / (5 + 5)?`
- `Tell me about Paris from Wikipedia`
- `https://example.com/very/long/path short this`

## Deploy notes
- Point `SHORTENER_PUBLIC_BASE_URL` at the **public origin** of this app (e.g. `https://your-service.example.com`) so generated short URLs work for users.
- Optionally set `URL_SHORTENER_DB_PATH` to a persistent volume path so links survive restarts.

## Test
- `pytest`

## Notes
- MCP servers are launched via stdio by the host at startup.
- Wikipedia MCP tools (`wiki_search`, `wiki_summary`) call the official REST API for the wiki host in `WIKI_SITE_HOST`. On HTTP errors or timeouts they return `{ "status": "error", ... }` instead of crashing the tool process.
- Wikipedia may rate-limit; use a clear `WIKI_USER_AGENT` and avoid hammering the API.
- URL data lives in SQLite (default: `data/url_shortener.db` under the project root).
