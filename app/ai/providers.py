from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from app.schemas import AIProviderName

DEFAULT_MODELS: dict[AIProviderName, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "anthropic": "claude-haiku-5-5",
    "openai": "gpt-6-luna",
}

SUPPORTED_PROVIDERS: tuple[AIProviderName, ...] = ("gemini", "anthropic", "openai")


class AIProviderError(RuntimeError):
    """Normalized error raised by AI provider adapters (never includes raw secrets)."""

    def __init__(self, message: str, *, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    thought_signature: str | None = None


@dataclass(frozen=True)
class AgentMessage:
    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    tool_name: str | None = None
    tool_result: dict[str, Any] | None = None


@dataclass(frozen=True)
class ProviderResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)


class AIProvider(Protocol):
    provider_name: AIProviderName
    default_model: str

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[AgentMessage],
        tools: list[ToolDefinition],
        api_key: str,
        model: str | None = None,
        timeout_s: float = 20.0,
    ) -> ProviderResponse: ...
