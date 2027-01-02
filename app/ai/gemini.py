import uuid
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

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _to_gemini_contents(messages: list[AgentMessage]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    for msg in messages:
        if msg.role == "user":
            contents.append({"role": "user", "parts": [{"text": msg.text}]})
        elif msg.role == "assistant":
            parts: list[dict[str, Any]] = []
            if msg.text:
                parts.append({"text": msg.text})
            for call in msg.tool_calls:
                part: dict[str, Any] = {
                    "functionCall": {
                        "name": call.name,
                        "args": call.arguments,
                    }
                }
                if call.thought_signature:
                    part["thoughtSignature"] = call.thought_signature
                parts.append(part)
            if parts:
                contents.append({"role": "model", "parts": parts})
        elif msg.role == "tool":
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "name": msg.tool_name or "tool",
                                "response": msg.tool_result or {},
                            }
                        }
                    ],
                }
            )
    return contents


def _extract_error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict) and isinstance(err.get("message"), str):
                return err["message"][:300]
    except ValueError:
        pass
    return f"Gemini API returned HTTP {response.status_code}."


class GeminiProvider:
    provider_name: AIProviderName = "gemini"
    default_model: str = DEFAULT_MODELS["gemini"]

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
        url = f"{GEMINI_API_BASE}/{target_model}:generateContent"

        payload: dict[str, Any] = {
            "contents": _to_gemini_contents(messages),
            "generationConfig": {
                "temperature": 0.1,
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        if tools:
            payload["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.parameters_schema,
                        }
                        for tool in tools
                    ]
                }
            ]

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

        try:
            if self._client is not None:
                response = self._client.post(url, json=payload, headers=headers, timeout=timeout_s)
            else:
                with httpx.Client(timeout=timeout_s) as client:
                    response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise AIProviderError("Gemini request timed out.", status_code=504) from exc
        except httpx.RequestError as exc:
            raise AIProviderError(
                f"Could not reach Gemini API: {exc.__class__.__name__}.",
                status_code=502,
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "Gemini API key was rejected. Check your key in Settings.",
                status_code=401,
            )
        if response.status_code == 429:
            raise AIProviderError(
                "Gemini API rate limit or quota exceeded.",
                status_code=429,
            )
        if response.status_code >= 400:
            raise AIProviderError(_extract_error_message(response), status_code=502)

        try:
            data = response.json()
        except ValueError as exc:
            raise AIProviderError("Gemini returned invalid JSON.", status_code=502) from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise AIProviderError("Gemini returned no candidates.", status_code=502)

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text_chunks: list[str] = []
        tool_calls: list[ToolCall] = []

        for part in parts:
            if not isinstance(part, dict):
                continue
            if isinstance(part.get("text"), str):
                text_chunks.append(part["text"])
            fc = part.get("functionCall")
            if isinstance(fc, dict) and isinstance(fc.get("name"), str):
                raw_args = fc.get("args")
                args = raw_args if isinstance(raw_args, dict) else {}
                raw_sig = part.get("thoughtSignature")
                sig = raw_sig if isinstance(raw_sig, str) else None
                tool_calls.append(
                    ToolCall(
                        id=str(uuid.uuid7()),
                        name=fc["name"],
                        arguments=args,
                        thought_signature=sig,
                    )
                )

        usage_meta = data.get("usageMetadata") or {}
        usage: dict[str, int] = {}
        if isinstance(usage_meta.get("promptTokenCount"), int):
            usage["input_tokens"] = usage_meta["promptTokenCount"]
        if isinstance(usage_meta.get("candidatesTokenCount"), int):
            usage["output_tokens"] = usage_meta["candidatesTokenCount"]

        return ProviderResponse(
            text="".join(text_chunks).strip(),
            tool_calls=tool_calls,
            usage=usage,
        )
