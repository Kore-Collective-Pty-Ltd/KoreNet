from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.config import Settings  # noqa: E402
from app.llm import ChatMessage, LlmClient, resolve_model_request  # noqa: E402


@pytest.mark.parametrize(
    ("requested", "agent_model", "expected"),
    [
        (None, "", None),
        ("auto", "auto", None),
        ("AUTO", "", None),
        ("", "auto", None),
        (None, "claude-opus-5-5", "claude-opus-5-5"),
        ("gpt-6-astra", "claude-opus-5-5", "gpt-6-astra"),
        ("auto", "claude-fable-5-1", "claude-fable-5-1"),
    ],
)
def test_resolve_model_request_precedence(requested, agent_model, expected):
    assert resolve_model_request(requested, agent_model) == expected


def _settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> Settings:
    for key in (
        "ANTHROPIC_MODEL",
        "CHAT_GATEWAY_ANTHROPIC_CHAIN",
        "AZURE_OPENAI_DEPLOYMENT",
        "CHAT_GATEWAY_AZURE_FALLBACKS",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_BASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings()


def test_default_chains_are_fable_opus_then_router_astra(
    monkeypatch: pytest.MonkeyPatch,
):
    client = LlmClient(_settings(monkeypatch))
    assert client._anthropic_chain(None) == ("claude-fable-5-1", "claude-opus-5-5")
    assert client._azure_chain(None) == (
        "model-router",
        "gpt-6.1-sol",
        "gpt-6-astra",
        "gpt-5.5",
    )
    assert client.status()["selection"] == "auto"
    assert client.status()["primary"]["chain"] == [
        "claude-fable-5-1",
        "claude-opus-5-5",
    ]
    assert "korehubservices" in client._settings.anthropic_base_url


def test_pinned_model_collapses_both_chains(monkeypatch: pytest.MonkeyPatch):
    client = LlmClient(_settings(monkeypatch))
    assert client._anthropic_chain("claude-opus-5-5") == ("claude-opus-5-5",)
    assert client._azure_chain("gpt-6-astra") == ("gpt-6-astra",)


def test_stream_walks_anthropic_chain_then_azure(monkeypatch: pytest.MonkeyPatch):
    client = LlmClient(_settings(monkeypatch, ANTHROPIC_API_KEY="k"))
    attempts: list[str] = []

    async def failing_anthropic(_c, _s, _m, model, _r) -> AsyncIterator[str]:
        attempts.append(f"anthropic:{model}")
        raise RuntimeError("Anthropic HTTP 404: model not deployed")
        yield  # pragma: no cover - makes this an async generator

    async def azure(_c, _s, _m, override, result) -> AsyncIterator[str]:
        attempts.append(f"azure:{override}")
        if result is not None:
            result["model"] = "model-router"
            result["provider"] = "azure-openai"
        yield "OK"

    monkeypatch.setattr(client, "_stream_anthropic", failing_anthropic)
    monkeypatch.setattr(client, "_stream_azure", azure)

    result = asyncio.run(
        client.complete(
            None,
            "sys",
            [
                ChatMessage("user", "hi"),
            ],
            "auto",
        )
    )

    assert attempts == [
        "anthropic:claude-fable-5-1",
        "anthropic:claude-opus-5-5",
        "azure:None",
    ]
    assert result.content == "OK"
    assert result.provider == "azure-openai"
