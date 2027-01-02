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

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


def _to_anthropic_messages(messages: list[AgentMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for msg in messages:
        if msg.role == "user":
            out.append({"role": "user", "content": msg.text})
        elif msg.role == "assistant":
            blocks: list[dict[str, Any]] = []
            if msg.text:
                blocks.append({"type": "text", "text": msg.text})
            for call in msg.tool_calls:
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": call.id,
                        "name": call.name,
                        "input": call.arguments,
                    }
                )
            if blocks:
                out.append({"role": "assistant", "content": blocks})
        elif msg.role == "tool":
            tool_result_block = {
                "type": "tool_result",
                "tool_use_id": msg.tool_call_id or "",
                "content": json.dumps(msg.tool_result or {}),
            }
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(tool_result_block)
            else:
                out.append({"role": "user", "content": [tool_result_block]})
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
    return f"Anthropic API returned HTTP {response.status_code}."


class AnthropicProvider:
    provider_name: AIProviderName = "anthropic"
    default_model: str = DEFAULT_MODELS["anthropic"]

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
            "max_tokens": 1024,
            "messages": _to_anthropic_messages(messages),
        }
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            payload["tools"] = [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.parameters_schema,
                }
                for tool in tools
            ]

        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }

        try:
            if self._client is not None:
                response = self._client.post(
                    ANTHROPIC_API_URL, json=payload, headers=headers, timeout=timeout_s
                )
            else:
                with httpx.Client(timeout=timeout_s) as client:
                    response = client.post(ANTHROPIC_API_URL, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise AIProviderError("Anthropic request timed out.", status_code=504) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                f"Could not reach Anthropic API: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "Anthropic API key was rejected. Check your key in Settings.",
                status_code=401,
            )
        if response.status_code == 429:
            raise AIProviderError(
                "Anthropic API rate limit or quota exceeded.",
                status_code=429,
            )
        if response.status_code >= 400:
            raise AIProviderError(_extract_error_message(response), status_code=502)

        try:
            data = response.json()
        except ValueError as exc:
            raise AIProviderError("Anthropic returned invalid JSON.", status_code=502) from exc

        content = data.get("content") or []
        text_chunks: list[str] = []
        tool_calls: list[ToolCall] = []

        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text" and isinstance(block.get("text"), str):
                text_chunks.append(block["text"])
            elif btype == "tool_use" and isinstance(block.get("name"), str):
                raw_input = block.get("input")
                args = raw_input if isinstance(raw_input, dict) else {}
                tool_calls.append(
                    ToolCall(
                        id=str(block.get("id") or ""),
                        name=block["name"],
                        arguments=args,
                    )
                )

        usage_meta = data.get("usage") or {}
        usage: dict[str, int] = {}
        if isinstance(usage_meta.get("input_tokens"), int):
            usage["input_tokens"] = usage_meta["input_tokens"]
        if isinstance(usage_meta.get("output_tokens"), int):
            usage["output_tokens"] = usage_meta["output_tokens"]

        return ProviderResponse(
            text="".join(text_chunks).strip(),
            tool_calls=tool_calls,
            usage=usage,
        )
