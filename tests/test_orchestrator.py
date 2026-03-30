import json

from host.orchestrator import LLMOrchestrator, sanitize_assistant_plain_text


class FakeFunction:
    def __init__(self, name: str, arguments: str) -> None:
        self.name = name
        self.arguments = arguments


class FakeToolCall:
    def __init__(self, call_id: str, name: str, arguments: dict) -> None:
        self.id = call_id
        self.function = FakeFunction(name=name, arguments=json.dumps(arguments))


class FakeMessage:
    def __init__(self, content: str = "", tool_calls=None) -> None:
        self.content = content
        self.tool_calls = tool_calls or []


class FakeChoice:
    def __init__(self, message: FakeMessage) -> None:
        self.message = message


class FakeCompletion:
    def __init__(self, message: FakeMessage) -> None:
        self.choices = [FakeChoice(message)]


def test_orchestrator_runs_tool_then_returns_final_text(monkeypatch) -> None:
    class FakeMCPClient:
        async def connect(self):
            return None

        async def close(self):
            return None

        async def list_openai_tools(self):
            return [
                {
                    "type": "function",
                    "function": {
                        "name": "calculate",
                        "description": "Calc",
                        "parameters": {
                            "type": "object",
                            "properties": {"expression": {"type": "string"}},
                            "required": ["expression"],
                        },
                    },
                }
            ]

        async def call_tool(self, tool_name, arguments):
            assert tool_name == "calculate"
            return {"expression": arguments["expression"], "result": 42}

    orchestrator = LLMOrchestrator(mcp_clients=[FakeMCPClient()])

    calls = [
        FakeCompletion(
            FakeMessage(
                tool_calls=[
                    FakeToolCall(
                        "call-1",
                        "calculate",
                        {
                            "expression": "40+2",
                        },
                    )
                ]
            )
        ),
        FakeCompletion(FakeMessage(content="The answer is 42.")),
    ]

    class FakeClient:
        class Chat:
            class Completions:
                def __init__(self, scripted_calls):
                    self.scripted_calls = scripted_calls
                    self.i = 0

                def create(self, **kwargs):
                    value = self.scripted_calls[self.i]
                    self.i += 1
                    return value

            def __init__(self, scripted_calls):
                self.completions = self.Completions(scripted_calls)

        def __init__(self, scripted_calls):
            self.chat = self.Chat(scripted_calls)

    orchestrator.client = FakeClient(calls)

    import asyncio

    asyncio.run(orchestrator.start())
    result = asyncio.run(orchestrator.chat("What is 40+2?"))
    asyncio.run(orchestrator.stop())
    assert "42" in result


def test_orchestrator_shorten_url_intent_bypasses_llm() -> None:
    class FakeMCPClient:
        async def connect(self):
            return None

        async def close(self):
            return None

        async def list_openai_tools(self):
            return [
                {
                    "type": "function",
                    "function": {
                        "name": "shorten_url",
                        "description": "Shorten a URL",
                        "parameters": {
                            "type": "object",
                            "properties": {"url": {"type": "string"}},
                            "required": ["url"],
                        },
                    },
                }
            ]

        async def call_tool(self, tool_name, arguments):
            assert tool_name == "shorten_url"
            assert arguments["url"].startswith("https://leetcode.com/")
            return {"status": "success", "short_url": "https://tinyurl.com/abc123"}

    orchestrator = LLMOrchestrator(mcp_clients=[FakeMCPClient()])

    import asyncio

    asyncio.run(orchestrator.start())
    result = asyncio.run(
        orchestrator.chat(
            "https://leetcode.com/problems/4sum/description/?envType=problem-list-v2&envId=array short this"
        )
    )
    asyncio.run(orchestrator.stop())
    assert result == "https://tinyurl.com/abc123"


def test_sanitize_strips_latex_inline_math() -> None:
    raw = r"The result of \( 97 + 84978 + 84985 \) is \( 170060 \)."
    out = sanitize_assistant_plain_text(raw)
    assert "\\(" not in out
    assert "\\)" not in out
    assert "97 + 84978 + 84985" in out
    assert "170060" in out


def test_sanitize_strips_display_math_and_double_dollar() -> None:
    assert "\\[" not in sanitize_assistant_plain_text(r"So \[x=1\] ok")
    assert "$$" not in sanitize_assistant_plain_text("Eq $$a+b$$ done")
