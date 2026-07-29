"""LLM chat client.

<<<<<<< HEAD
Primary model: **Claude Opus 4.8** via the Anthropic Messages API (when
=======
Primary model: **Claude Opus 5** via the Anthropic Messages API (when
>>>>>>> origin/main
``ANTHROPIC_API_KEY`` is provisioned). Fallback: Azure OpenAI chat completions
(Entra / api-key auth) so the gateway never fails closed on a missing key.

Both providers support streaming (async token generator) and a buffered
completion. The agent's system prompt is sourced from its ``.agent.md`` persona
so each agent answers in-character with its real KoreNet mandate.
"""
from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx

from .azure_auth import azure_auth_mode, azure_openai_headers
from .config import Settings
from .logging_utils import get_logger, log

_LOG = get_logger("llm")

MAX_OUTPUT_TOKENS = 16_384


@dataclass
class ChatMessage:
    role: str  # 'user' | 'assistant' | 'system'
    content: str


@dataclass
class ChatResult:
    content: str
    model: str
    provider: str
    usage: dict


class LlmClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    # --- provider selection ------------------------------------------------
    def active_provider(self) -> str:
        return "anthropic" if self._settings.anthropic_configured else "azure-openai"

    def status(self) -> dict:
        s = self._settings
        return {
            "primary": {
                "provider": "anthropic",
                "model": s.anthropic_model,
                "configured": s.anthropic_configured,
            },
            "fallback": {
                "provider": "azure-openai",
                "model": s.azure_chat_deployment,
                "configured": s.azure_openai_configured,
                "authMode": azure_auth_mode(s),
            },
            "active": self.active_provider(),
        }

    # --- public API --------------------------------------------------------
    async def complete(
        self,
        client: httpx.AsyncClient,
        system: str,
        messages: list[ChatMessage],
        model_override: str | None = None,
    ) -> ChatResult:
        buffer: list[str] = []
        result_holder: dict = {}
        async for chunk in self.stream(client, system, messages, model_override, _result=result_holder):
            buffer.append(chunk)
        return ChatResult(
            content="".join(buffer),
            model=result_holder.get("model", ""),
            provider=result_holder.get("provider", ""),
            usage=result_holder.get("usage", {}),
        )

    async def stream(
        self,
        client: httpx.AsyncClient,
        system: str,
        messages: list[ChatMessage],
        model_override: str | None = None,
        *,
        _result: dict | None = None,
    ) -> AsyncIterator[str]:
<<<<<<< HEAD
        """Yield text deltas. Prefers Anthropic Opus 4.8, falls back to Azure."""
=======
        """Yield text deltas. Prefers Anthropic Opus 5, falls back to Azure."""
>>>>>>> origin/main
        s = self._settings
        if s.anthropic_configured:
            try:
                async for delta in self._stream_anthropic(client, system, messages, model_override, _result):
                    yield delta
                return
            except (httpx.HTTPError, RuntimeError) as exc:
                log(_LOG, logging.WARNING, "anthropic stream failed, falling back to azure", error=str(exc))
        async for delta in self._stream_azure(client, system, messages, model_override, _result):
            yield delta

<<<<<<< HEAD
    # --- Anthropic (Claude Opus 4.8) --------------------------------------
=======
    # --- Anthropic (Claude Opus 5) -----------------------------------------
>>>>>>> origin/main
    async def _stream_anthropic(
        self,
        client: httpx.AsyncClient,
        system: str,
        messages: list[ChatMessage],
        model_override: str | None,
        result: dict | None,
    ) -> AsyncIterator[str]:
        s = self._settings
        model = model_override or s.anthropic_model
        url = f"{s.anthropic_base_url}/v1/messages"
        headers = {
            "x-api-key": s.anthropic_api_key,
            "anthropic-version": s.anthropic_version,
            "content-type": "application/json",
        }
        body = {
            "model": model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "system": system,
            "stream": True,
            "messages": [
                {"role": m.role, "content": m.content}
                for m in messages
                if m.role in ("user", "assistant")
            ],
        }
        usage = {"input_tokens": 0, "output_tokens": 0}
        async with client.stream("POST", url, headers=headers, json=body, timeout=120.0) as resp:
            if resp.status_code >= 400:
                detail = (await resp.aread()).decode("utf-8", "replace")[:400]
                raise RuntimeError(f"Anthropic HTTP {resp.status_code}: {detail}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if not data or data == "[DONE]":
                    continue
                try:
                    evt = json.loads(data)
                except json.JSONDecodeError:
                    continue
                etype = evt.get("type")
                if etype == "content_block_delta":
                    delta = evt.get("delta", {})
                    text = delta.get("text")
                    if text:
                        yield text
                elif etype == "message_start":
                    usage["input_tokens"] = evt.get("message", {}).get("usage", {}).get("input_tokens", 0)
                elif etype == "message_delta":
                    usage["output_tokens"] = evt.get("usage", {}).get("output_tokens", usage["output_tokens"])
        if result is not None:
            result["model"] = model
            result["provider"] = "anthropic"
            result["usage"] = {
                "promptTokens": usage["input_tokens"],
                "completionTokens": usage["output_tokens"],
                "totalTokens": usage["input_tokens"] + usage["output_tokens"],
            }

    # --- Azure OpenAI fallback --------------------------------------------
    async def _stream_azure(
        self,
        client: httpx.AsyncClient,
        system: str,
        messages: list[ChatMessage],
        model_override: str | None,
        result: dict | None,
    ) -> AsyncIterator[str]:
        s = self._settings
        chain = [model_override] if model_override else [s.azure_chat_deployment, *s.azure_fallback_deployments]
        chain = list(dict.fromkeys([m for m in chain if m]))  # dedupe, drop empties
        last_error: Exception | None = None
        for deployment in chain:
            try:
                async for delta in self._call_azure_deployment(client, deployment, system, messages, result):
                    yield delta
                return
            except (httpx.HTTPError, RuntimeError) as exc:
                last_error = exc
                log(_LOG, logging.WARNING, "azure deployment failed, trying next", deployment=deployment, error=str(exc))
        raise RuntimeError(f"All Azure OpenAI deployments failed: {last_error}")

    async def _call_azure_deployment(
        self,
        client: httpx.AsyncClient,
        deployment: str,
        system: str,
        messages: list[ChatMessage],
        result: dict | None,
    ) -> AsyncIterator[str]:
        s = self._settings
        url = (
            f"{s.azure_openai_endpoint}/openai/deployments/{deployment}"
            f"/chat/completions?api-version={s.azure_openai_api_version}"
        )
        headers = {**azure_openai_headers(s), "Content-Type": "application/json"}
        payload = {
            "messages": [
                {"role": "system", "content": system},
                *[{"role": m.role, "content": m.content} for m in messages if m.role in ("user", "assistant")],
            ],
            "max_completion_tokens": MAX_OUTPUT_TOKENS,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        usage: dict = {}
        async with client.stream("POST", url, headers=headers, json=payload, timeout=120.0) as resp:
            if resp.status_code >= 400:
                detail = (await resp.aread()).decode("utf-8", "replace")[:400]
                raise RuntimeError(f"Azure OpenAI HTTP {resp.status_code}: {detail}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if not data or data == "[DONE]":
                    continue
                try:
                    evt = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if evt.get("usage"):
                    u = evt["usage"]
                    usage = {
                        "promptTokens": u.get("prompt_tokens", 0),
                        "completionTokens": u.get("completion_tokens", 0),
                        "totalTokens": u.get("total_tokens", 0),
                    }
                for choice in evt.get("choices", []):
                    text = (choice.get("delta") or {}).get("content")
                    if text:
                        yield text
        if result is not None:
            result["model"] = deployment
            result["provider"] = "azure-openai"
            result["usage"] = usage
