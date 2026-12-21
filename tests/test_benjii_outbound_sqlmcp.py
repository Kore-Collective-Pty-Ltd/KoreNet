"""SqlMcpReader: env fallback + sql-mcp tool-name auto-fallback."""

from __future__ import annotations

import io
import json
import os
import sys
from unittest.mock import Mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import benjii_outbound as bo  # noqa: E402


def _sse(payload: dict) -> bytes:
    return f"event: message\ndata: {json.dumps(payload)}\n\n".encode()


class _Resp:
    def __init__(self, body: bytes, sid: str = "sid-1"):
        self._body = io.BytesIO(body)
        self.headers = {"Content-Type": "text/event-stream", "Mcp-Session-Id": sid}

    def read(self):
        return self._body.read()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _reader_with_responses(monkeypatch, responses):
    reader = bo.SqlMcpReader(url="http://mcp-sql.test/mcp")
    calls = []

    def fake_post(message, correlation_id):
        calls.append(message)
        idx = min(
            len([c for c in calls if c.get("method") == "tools/call"]) - 1,
            len(responses) - 1,
        )
        if message.get("method") == "initialize":
            return _Resp(_sse({"result": {"protocolVersion": "2025-03-26"}}))
        if message.get("method") == "tools/call":
            body = responses[min(idx, len(responses) - 1)]
            return _Resp(_sse(body) if isinstance(body, dict) else body)
        return _Resp(b"")

    monkeypatch.setattr(reader, "_raw_post", fake_post)
    return reader, calls


def _tool_error(name: str):
    return {"error": {"code": -32602, "message": f"Tool {name} not found"}}


def _ok_result():
    return {"result": {"content": [{"type": "text", "text": '{"rows": [{"ok": 1}]}'}]}}


def test_tool_fallback_on_unknown_tool(monkeypatch):
    reader, calls = _reader_with_responses(
        monkeypatch, [_tool_error("postgres_query"), _ok_result()]
    )
    out = reader.query("SELECT 1 AS ok", max_rows=1)
    assert out == {"rows": [{"ok": 1}]}
    tool_names = [c["params"]["name"] for c in calls if c.get("method") == "tools/call"]
    assert tool_names == ["postgres_query", "sql_query"]


def test_explicit_tool_no_fallback_on_real_error(monkeypatch):
    reader, calls = _reader_with_responses(
        monkeypatch,
        [
            {
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": "syntax error"}],
                }
            }
        ],
    )
    try:
        reader.query("BAD SQL", tool="sql_query")
        assert False, "expected SqlMcpError"
    except bo.SqlMcpError as exc:
        assert "syntax error" in str(exc) or "query error" in str(exc)
    tool_names = [c["params"]["name"] for c in calls if c.get("method") == "tools/call"]
    assert tool_names == ["sql_query"]


def test_postgres_mcp_url_env_fallback(monkeypatch):
    monkeypatch.delenv("SQL_MCP_URL", raising=False)
    monkeypatch.setenv("POSTGRES_MCP_URL", "http://legacy.test/mcp")
    reader = bo.SqlMcpReader()
    assert reader.url == ""
    assert not reader.configured


def test_sql_mcp_url_preferred(monkeypatch):
    monkeypatch.setenv("SQL_MCP_URL", "http://new.test/mcp")
    monkeypatch.setenv("POSTGRES_MCP_URL", "http://legacy.test/mcp")
    reader = bo.SqlMcpReader()
    assert reader.url == "http://new.test/mcp"


def test_404_retries_same_session_then_succeeds(monkeypatch):
    """mcp-sql 404s the first tools/call on a fresh session, then accepts it."""
    import urllib.error

    reader = bo.SqlMcpReader(url="http://mcp-sql.test/mcp")
    state = {"tool_calls": 0}

    def fake_post(message, correlation_id):
        if message.get("method") == "initialize":
            return _Resp(_sse({"result": {"protocolVersion": "2025-03-26"}}))
        if message.get("method") == "tools/call":
            state["tool_calls"] += 1
            if state["tool_calls"] == 1:
                raise urllib.error.HTTPError(
                    "http://x",
                    404,
                    "Not Found",
                    {},
                    io.BytesIO(
                        b'{"error":{"code":-32001,"message":"Session not found"}}'
                    ),
                )
            return _Resp(_sse(_ok_result()))
        return _Resp(b"")

    monkeypatch.setattr(reader, "_raw_post", fake_post)
    out = reader.query("SELECT 1 AS ok", max_rows=1, tool="sql_query")
    assert out == {"rows": [{"ok": 1}]}
    assert state["tool_calls"] == 2
