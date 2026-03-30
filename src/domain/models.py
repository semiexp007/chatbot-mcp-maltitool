from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: str
    content: str


class ToolCallResult(BaseModel):
    tool: str
    output: dict[str, Any]
