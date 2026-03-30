from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from domain.models import ChatMessage
from host.mcp_client import MCPToolClient, default_mcp_clients

SYSTEM_PROMPT = (
    "You are an MCP assistant. Use calculator, wikipedia, and the local url shortener "
    "tool when needed. Do not fabricate tool outputs. Cite wiki page title when sharing facts. "
    "For numbers and arithmetic, write plain text only (e.g. 97 + 84978 + 84985 = 170060). "
    "Never use LaTeX or math delimiters such as \\( \\), \\[ \\], $$, or single-dollar math."
)


def sanitize_assistant_plain_text(text: str) -> str:
    """Strip LaTeX-style math wrappers models often emit so chat UI shows normal text."""
    if not text:
        return text
    out = text
    out = re.sub(r"\\\((.+?)\\\)", r"\1", out, flags=re.DOTALL)
    out = re.sub(r"\\\[(.+?)\\\]", r"\1", out, flags=re.DOTALL)
    out = re.sub(r"\$\$(.+?)\$\$", r"\1", out, flags=re.DOTALL)
    return re.sub(r"[ \t]{2,}", " ", out).strip()


class LLMOrchestrator:
    def __init__(
        self,
        mcp_clients: list[MCPToolClient] | None = None,
    ) -> None:
        load_dotenv()
        self.mcp_clients = mcp_clients or default_mcp_clients()
        self._tool_owner: dict[str, MCPToolClient] = {}
        self._tools_cache: list[dict[str, Any]] = []
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key) if api_key else None

    async def start(self) -> None:
        for client in self.mcp_clients:
            await client.connect()
        self._tools_cache = []
        self._tool_owner = {}
        for client in self.mcp_clients:
            tools = await client.list_openai_tools()
            self._tools_cache.extend(tools)
            for tool in tools:
                self._tool_owner[tool["function"]["name"]] = client

    async def stop(self) -> None:
        for client in self.mcp_clients:
            await client.close()

    def _all_tools(self) -> list[dict[str, Any]]:
        return self._tools_cache

    async def _execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        owner = self._tool_owner.get(tool_name)
        if owner is None:
            raise ValueError(f"Unknown tool: {tool_name}")
        return await owner.call_tool(tool_name, arguments)

    def _safe_json_load(self, text: str) -> dict[str, Any]:
        if not text:
            return {}
        return json.loads(text)

    def _extract_shorten_url_intent(self, user_message: str) -> str | None:
        text = user_message.lower()
        if not any(word in text for word in ("short", "shorten")):
            return None
        match = re.search(r"https?://\S+", user_message)
        if not match:
            return None
        return match.group(0).rstrip(".,)")

    async def chat(self, user_message: str, history: list[ChatMessage] | None = None) -> str:
        intent_url = self._extract_shorten_url_intent(user_message)
        if intent_url and "shorten_url" in self._tool_owner:
            result = await self._execute_tool("shorten_url", {"url": intent_url})
            if result.get("status") == "success":
                short_url = result.get("short_url") or result.get("tiny_url")
                warning = result.get("warning")
                if warning:
                    return f"{short_url}\nNote: {warning}."
                return str(short_url)
            return result.get("message") or f"URL shortener failed: {result}"

        if self.client is None:
            return (
                "OPENAI_API_KEY is not configured. Set it in .env to enable "
                "OpenAI tool-calling with MCP servers."
            )

        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            messages.extend([m.model_dump() for m in history])
        messages.append({"role": "user", "content": user_message})

        for _ in range(6):
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self._all_tools(),
                tool_choice="auto",
            )
            message = completion.choices[0].message
            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": message.content or "",
            }
            if message.tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in message.tool_calls
                ]
            messages.append(assistant_message)

            if not message.tool_calls:
                return sanitize_assistant_plain_text((message.content or "").strip())

            for tool_call in message.tool_calls:
                args = self._safe_json_load(tool_call.function.arguments or "{}")
                result = await self._execute_tool(tool_call.function.name, args)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result),
                    }
                )

        return "I could not complete your request in time. Please try again."
