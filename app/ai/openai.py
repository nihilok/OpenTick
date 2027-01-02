import json
from typing import Any

import httpx

from app.ai.providers import (
    DEFAULT_MODELS,
    AgentMessage,
    AIProviderError,
    ProviderResponse,
    ToolCall,
    ToolDefinition,
)
from app.schemas import AIProviderName

OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"


def _to_openai_messages(system_prompt: str, messages: list[AgentMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if system_prompt:
        out.append({"role": "system", "content": system_prompt})
    for msg in messages:
        if msg.role == "user":
            out.append({"role": "user", "content": msg.text})
        elif msg.role == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": msg.text or ""}
            if msg.tool_calls:
                item["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments),
                        },
                    }
                    for call in msg.tool_calls
                ]
            out.append(item)
        elif msg.role == "tool":
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": msg.tool_call_id or "",
                    "content": json.dumps(msg.tool_result or {}),
                }
            )
    return out


def _extract_error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict) and isinstance(err.get("message"), str):
                return err["message"][:300]
    except ValueError:
        pass
    return f"OpenAI API returned HTTP {response.status_code}."


class OpenAIProvider:
    provider_name: AIProviderName = "openai"
    default_model: str = DEFAULT_MODELS["openai"]

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client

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
        target_model = (model or self.default_model).strip() or self.default_model
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": _to_openai_messages(system_prompt, messages),
        }
        if tools:
            payload["reasoning_effort"] = "none"
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters_schema,
                    },
                }
                for tool in tools
            ]

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }

        try:
            if self._client is not None:
                response = self._client.post(
                    OPENAI_API_URL, json=payload, headers=headers, timeout=timeout_s
                )
            else:
                with httpx.Client(timeout=timeout_s) as client:
                    response = client.post(OPENAI_API_URL, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise AIProviderError("OpenAI request timed out.", status_code=504) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                f"Could not reach OpenAI API: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "OpenAI API key was rejected. Check your key in Settings.",
                status_code=401,
            )
        if response.status_code == 429:
            raise AIProviderError(
                "OpenAI API rate limit or quota exceeded.",
                status_code=429,
            )
        if response.status_code >= 400:
            raise AIProviderError(_extract_error_message(response), status_code=502)

        try:
            data = response.json()
        except ValueError as exc:
            raise AIProviderError("OpenAI returned invalid JSON.", status_code=502) from exc

        choices = data.get("choices") or []
        if not choices:
            raise AIProviderError("OpenAI returned no choices.", status_code=502)

        message = choices[0].get("message") or {}
        text = message.get("content") if isinstance(message.get("content"), str) else ""
        tool_calls: list[ToolCall] = []

        for tc in message.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            fn = tc.get("function") or {}
            name = fn.get("name")
            if not isinstance(name, str):
                continue
            raw_args = fn.get("arguments")
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else {}
            except ValueError:
                args = {}
            if not isinstance(args, dict):
                args = {}
            tool_calls.append(
                ToolCall(
                    id=str(tc.get("id") or ""),
                    name=name,
                    arguments=args,
                )
            )

        usage_meta = data.get("usage") or {}
        usage: dict[str, int] = {}
        if isinstance(usage_meta.get("prompt_tokens"), int):
            usage["input_tokens"] = usage_meta["prompt_tokens"]
        if isinstance(usage_meta.get("completion_tokens"), int):
            usage["output_tokens"] = usage_meta["completion_tokens"]

        return ProviderResponse(
            text=(text or "").strip(),
            tool_calls=tool_calls,
            usage=usage,
        )
