import datetime as dt
import json
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from app.ai.agent import run_capture_agent
from app.ai.gemini import GeminiProvider
from app.ai.providers import (
    AgentMessage,
    AIProviderError,
    ProviderResponse,
    ToolCall,
    ToolDefinition,
)
from app.ai.tools import _resolve_list, _resolve_tracker
from app.deps import RequestContext
from app.models import TaskList, TimeTracker
from app.schemas import AIProviderName
from app.security import (
    EncryptionConfigError,
    decrypt_secret,
    encrypt_secret,
    generate_encryption_key,
    mask_secret_hint,
)


def test_fernet_roundtrip_and_errors() -> None:
    key = generate_encryption_key()
    secret = "AIzaSyExampleSecretKey9876"
    ct = encrypt_secret(secret, key)
    assert ct != secret.encode("utf-8")
    assert decrypt_secret(ct, key) == secret

    assert mask_secret_hint(secret) == "...9876"
    assert mask_secret_hint("abc") == "••••"

    with pytest.raises(EncryptionConfigError):
        encrypt_secret(secret, "")

    with pytest.raises(EncryptionConfigError):
        encrypt_secret(secret, "not-a-valid-key")

    other_key = generate_encryption_key()
    with pytest.raises(EncryptionConfigError):
        decrypt_secret(ct, other_key)


def test_gemini_provider_serializes_tools_and_parses_function_call() -> None:
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "create_task",
                                        "args": {"title": "Buy milk", "urgency": True},
                                    },
                                    "thoughtSignature": "sig-abc-123",
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 18},
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = GeminiProvider(client=client)
    res = provider.generate(
        system_prompt="You are helpful.",
        messages=[AgentMessage(role="user", text="Remind me to buy milk urgently")],
        tools=[
            ToolDefinition(
                name="create_task",
                description="Create a task",
                parameters_schema={
                    "type": "object",
                    "properties": {"title": {"type": "string"}},
                    "required": ["title"],
                },
            )
        ],
        api_key="test-key-123",
    )

    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert req.headers["x-goog-api-key"] == "test-key-123"
    assert "gemini-3.5-flash-lite:generateContent" in str(req.url)
    body = json.loads(req.content)
    assert body["systemInstruction"]["parts"][0]["text"] == "You are helpful."
    assert body["tools"][0]["functionDeclarations"][0]["name"] == "create_task"

    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].name == "create_task"
    assert res.tool_calls[0].arguments == {"title": "Buy milk", "urgency": True}
    assert res.tool_calls[0].thought_signature == "sig-abc-123"
    assert res.usage == {"input_tokens": 120, "output_tokens": 18}


def test_gemini_provider_maps_http_errors() -> None:
    def handler_401(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "API key invalid"}})

    provider = GeminiProvider(client=httpx.Client(transport=httpx.MockTransport(handler_401)))
    with pytest.raises(AIProviderError) as exc_info:
        provider.generate(
            system_prompt="",
            messages=[AgentMessage(role="user", text="hi")],
            tools=[],
            api_key="bad-key",
        )
    assert exc_info.value.status_code == 401
    assert "bad-key" not in str(exc_info.value)

    def handler_429(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "Quota exceeded"}})

    provider_429 = GeminiProvider(client=httpx.Client(transport=httpx.MockTransport(handler_429)))
    with pytest.raises(AIProviderError) as exc_429:
        provider_429.generate(
            system_prompt="",
            messages=[AgentMessage(role="user", text="hi")],
            tools=[],
            api_key="k",
        )
    assert exc_429.value.status_code == 429


def test_tool_definitions_use_string_enums_only() -> None:
    from app.ai.tools import TOOL_DEFINITIONS

    for tool in TOOL_DEFINITIONS:
        props = tool.parameters_schema.get("properties", {})
        for prop_name, prop_schema in props.items():
            if "enum" in prop_schema:
                assert all(isinstance(v, str) for v in prop_schema["enum"]), (
                    f"{tool.name}.{prop_name} enum must contain strings only for Gemini compat"
                )


def test_resolve_list_and_tracker_helpers() -> None:
    inbox = TaskList(
        id=uuid.uuid7(),
        household_id=uuid.uuid7(),
        owner_id=uuid.uuid7(),
        visibility="household",
        name="Inbox",
    )
    groceries = TaskList(
        id=uuid.uuid7(),
        household_id=inbox.household_id,
        owner_id=inbox.owner_id,
        visibility="household",
        name="Groceries",
    )
    assert _resolve_list([groceries, inbox], None) is inbox
    assert _resolve_list([groceries, inbox], "grocery") is None
    assert _resolve_list([groceries, inbox], "grocer") is groceries

    t1 = TimeTracker(
        id=uuid.uuid7(),
        household_id=inbox.household_id,
        owner_id=inbox.owner_id,
        visibility="private",
        name="Overtime Work",
        unit="h",
    )
    t2 = TimeTracker(
        id=uuid.uuid7(),
        household_id=inbox.household_id,
        owner_id=inbox.owner_id,
        visibility="private",
        name="Freelance Work",
        unit="h",
    )
    found, err = _resolve_tracker([t1, t2], "overtime")
    assert found is t1 and err is None

    ambig, ambig_err = _resolve_tracker([t1, t2], "work")
    assert ambig is None and ambig_err is not None and "Multiple trackers" in ambig_err

    missing, missing_err = _resolve_tracker([t1, t2], "gardening")
    assert missing is None and missing_err is not None and "No time tracker" in missing_err


class _FakeProvider:
    provider_name: AIProviderName = "gemini"
    default_model: str = "gemini-3.5-flash-lite"

    def __init__(self, responses: list[ProviderResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[AgentMessage]] = []

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[AgentMessage],
        tools: list[ToolDefinition],
        api_key: str,
        model: str | None = None,
        timeout_s: float = 20.0,
    ) -> ProviderResponse:
        self.calls.append(list(messages))
        return self._responses.pop(0)


def test_run_capture_agent_loops_tool_calls_and_returns_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hh_id = uuid.uuid7()
    user_id = uuid.uuid7()
    ctx = RequestContext(
        user_id=user_id,
        household_id=hh_id,
        role="owner",
    )

    fake_db = MagicMock()
    fake_db.get.side_effect = lambda model, _id: SimpleNamespace(
        timezone="Europe/London", display_name="Alex"
    )
    fake_db.execute.return_value.scalars.return_value.all.return_value = []
    fake_db.execute.return_value.all.return_value = [(user_id, "Alex")]

    monkeypatch.setattr("app.ai.agent._visible_lists", lambda _db, _ctx: [])
    monkeypatch.setattr("app.ai.agent._visible_trackers", lambda _db, _ctx: [])
    monkeypatch.setattr("app.ai.agent._household_members", lambda _db, _ctx: [(user_id, "Alex")])

    receipt_id = uuid.uuid7()

    def fake_exec(_db: object, _ctx: object, name: str, args: dict[str, object]):
        assert name == "create_habit"
        assert args["reminder_times"] == ["09:00", "14:00"]
        from app.schemas import AIActionReceipt

        return (
            {"ok": True, "habit_id": str(receipt_id)},
            AIActionReceipt(
                action="create_habit",
                summary='"Stretch" · daily · 09:00, 14:00',
                entity_id=receipt_id,
                entry_date=dt.date.today(),
            ),
        )

    monkeypatch.setattr("app.ai.agent.execute_tool", fake_exec)

    fake_provider = _FakeProvider(
        [
            ProviderResponse(
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="create_habit",
                        arguments={
                            "name": "Stretch",
                            "frequency_type": "daily",
                            "reminder_times": ["09:00", "14:00"],
                        },
                    )
                ]
            ),
            ProviderResponse(text="Created habit Stretch with reminders at 09:00 and 14:00."),
        ]
    )

    reply, receipts, needs_clarification = run_capture_agent(
        db=fake_db,
        ctx=ctx,
        provider=fake_provider,
        api_key="fake",
        model=None,
        text="Add a daily habit to stretch, remind me in the morning and afternoon",
    )

    assert "Stretch" in reply
    assert len(receipts) == 1
    assert receipts[0].action == "create_habit"
    assert not needs_clarification
    assert len(fake_provider.calls) == 2


def test_anthropic_provider_serializes_and_parses_tool_use() -> None:
    from app.ai.anthropic import AnthropicProvider

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_123",
                        "name": "list_today_tasks",
                        "input": {"include_upcoming": True},
                    }
                ],
                "usage": {"input_tokens": 90, "output_tokens": 14},
            },
        )

    provider = AnthropicProvider(client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = provider.generate(
        system_prompt="Concise assistant.",
        messages=[AgentMessage(role="user", text="What tasks do I have?")],
        tools=[
            ToolDefinition(
                name="list_today_tasks",
                description="List tasks",
                parameters_schema={"type": "object", "properties": {}},
            )
        ],
        api_key="sk-ant-test",
    )

    assert len(captured) == 1
    assert captured[0].headers["x-api-key"] == "sk-ant-test"
    body = json.loads(captured[0].content)
    assert body["model"] == "claude-haiku-5-5"
    assert body["tools"][0]["input_schema"]["type"] == "object"
    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].id == "toolu_123"
    assert res.tool_calls[0].name == "list_today_tasks"
    assert res.tool_calls[0].arguments == {"include_upcoming": True}
    assert res.usage == {"input_tokens": 90, "output_tokens": 14}


def test_openai_provider_serializes_and_parses_tool_calls() -> None:
    from app.ai.openai import OpenAIProvider

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_456",
                                    "type": "function",
                                    "function": {
                                        "name": "get_time_summary",
                                        "arguments": json.dumps({"month": "2027-01"}),
                                    },
                                }
                            ],
                        }
                    }
                ],
                "usage": {"prompt_tokens": 80, "completion_tokens": 12},
            },
        )

    provider = OpenAIProvider(client=httpx.Client(transport=httpx.MockTransport(handler)))
    res = provider.generate(
        system_prompt="Concise assistant.",
        messages=[AgentMessage(role="user", text="How many hours this month?")],
        tools=[
            ToolDefinition(
                name="get_time_summary",
                description="Time summary",
                parameters_schema={"type": "object", "properties": {}},
            )
        ],
        api_key="sk-openai-test",
    )

    assert len(captured) == 1
    assert captured[0].headers["authorization"] == "Bearer sk-openai-test"
    body = json.loads(captured[0].content)
    assert body["model"] == "gpt-6-luna"
    assert body["reasoning_effort"] == "none"
    assert body["tools"][0]["type"] == "function"
    assert len(res.tool_calls) == 1
    assert res.tool_calls[0].id == "call_456"
    assert res.tool_calls[0].name == "get_time_summary"
    assert res.tool_calls[0].arguments == {"month": "2027-01"}
    assert res.usage == {"input_tokens": 80, "output_tokens": 12}
