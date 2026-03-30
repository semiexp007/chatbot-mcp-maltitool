from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel

from host.orchestrator import LLMOrchestrator
from providers.local_shortener_store import resolve

orchestrator = LLMOrchestrator()
app = FastAPI(title="MCP Tool Assistant")
WEB_DIR = Path(__file__).resolve().parents[1] / "web"


class ChatRequest(BaseModel):
    message: str


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/app.js")
def app_js() -> FileResponse:
    return FileResponse(WEB_DIR / "app.js")


@app.get("/r/{code}")
def redirect_short_link(code: str) -> RedirectResponse:
    target = resolve(code)
    if not target:
        raise HTTPException(status_code=404, detail="Unknown short code")
    return RedirectResponse(url=target, status_code=307)


@app.post("/chat")
async def chat(payload: ChatRequest) -> dict[str, str]:
    answer = await orchestrator.chat(payload.message)
    return {"answer": answer}


@app.on_event("startup")
async def startup_event() -> None:
    await orchestrator.start()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    await orchestrator.stop()
