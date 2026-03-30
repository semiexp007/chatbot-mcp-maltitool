from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPToolClient:
    def __init__(self, command: str, args: list[str], name: str) -> None:
        self.name = name
        self._server_params = StdioServerParameters(command=command, args=args)
        self._stdio_cm = None
        self._session_cm = None
        self.session: ClientSession | None = None

    async def connect(self) -> None:
        self._stdio_cm = stdio_client(self._server_params)
        read_stream, write_stream = await self._stdio_cm.__aenter__()
        self._session_cm = ClientSession(read_stream, write_stream)
        self.session = await self._session_cm.__aenter__()
        await self.session.initialize()

    async def close(self) -> None:
        if self._session_cm is not None:
            await self._session_cm.__aexit__(None, None, None)
        if self._stdio_cm is not None:
            await self._stdio_cm.__aexit__(None, None, None)

    async def list_openai_tools(self) -> list[dict[str, Any]]:
        if self.session is None:
            raise RuntimeError(f"MCP client {self.name} is not connected")
        listed = await self.session.list_tools()
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or f"Tool from {self.name} MCP server",
                    "parameters": tool.inputSchema or {"type": "object", "properties": {}},
                },
            }
            for tool in listed.tools
        ]

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self.session is None:
            raise RuntimeError(f"MCP client {self.name} is not connected")
        result = await self.session.call_tool(tool_name, arguments)
        structured = getattr(result, "structuredContent", None)
        if structured is not None:
            return structured
        content = getattr(result, "content", None)
        if isinstance(content, list):
            text_chunks: list[str] = []
            for item in content:
                txt = getattr(item, "text", None)
                if txt:
                    text_chunks.append(txt)
            if len(text_chunks) == 1:
                try:
                    return json.loads(text_chunks[0])
                except json.JSONDecodeError:
                    return {"text": text_chunks[0]}
            if text_chunks:
                return {"text": "\n".join(text_chunks)}
        return {"result": str(result)}


def default_mcp_clients() -> list[MCPToolClient]:
    base = Path(__file__).resolve().parents[1]
    calc = str(base / "mcp_servers" / "calculator_server.py")
    wiki = str(base / "mcp_servers" / "wiki_server.py")
    shortener = str(base / "mcp_servers" / "local_url_shortener_server.py")
    return [
        MCPToolClient("python", [calc], "calculator"),
        MCPToolClient("python", [wiki], "wikipedia"),
        MCPToolClient("python", [shortener], "url_shortener"),
    ]
