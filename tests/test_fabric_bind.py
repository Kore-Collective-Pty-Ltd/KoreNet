"""Regression tests for the agent-side Fabric MCP session handshake."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "services" / "shared")
)

import fabric_bind


class _Response:
    def __init__(self, payload: dict | None, headers: dict[str, str] | None = None):
        self.headers = headers or {}
        self._body = json.dumps(payload).encode() if payload is not None else b""

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self._body


def test_rpc_negotiates_and_reuses_mcp_session_headers(monkeypatch):
    binding = fabric_bind.FabricBinding(
        url="https://fabric-proxy.test/mcp", source="benjii-prime"
    )
    correlation_id = "correlation-123"
    calls = []

    def fake_post(message, request_correlation_id):
        calls.append(
            {
                "message": message,
                "headers": binding._headers(request_correlation_id),
                "correlation_id": request_correlation_id,
            }
        )
        if message["method"] == "initialize":
            return _Response(
                {"result": {"protocolVersion": "2025-03-26"}},
                {"Mcp-Session-Id": "session-123"},
            )
        if message["method"] == "tools/call":
            return _Response(
                {
                    "result": {
                        "content": [
                            {"type": "text", "text": '{"accepted": true}'}
                        ]
                    }
                }
            )
        return _Response(None)

    monkeypatch.setattr(binding, "_raw_post", fake_post)

    result = binding._rpc("fabric.execute", {"operation": "test"}, correlation_id)

    assert result == {"accepted": True}
    assert [call["message"]["method"] for call in calls] == [
        "initialize",
        "notifications/initialized",
        "tools/call",
    ]
    assert calls[0]["message"]["params"]["protocolVersion"] == "2024-11-05"
    assert calls[1]["headers"]["Mcp-Session-Id"] == "session-123"
    assert calls[1]["headers"]["MCP-Protocol-Version"] == "2025-03-26"
    assert calls[2]["headers"]["Mcp-Session-Id"] == "session-123"
    assert calls[2]["headers"]["MCP-Protocol-Version"] == "2025-03-26"
    assert all(call["correlation_id"] == correlation_id for call in calls)
