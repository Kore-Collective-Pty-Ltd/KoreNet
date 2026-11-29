"""Outbound integration channels for the Benjii Prime control plane.

Three stdlib-only (urllib) clients that give the Benjii Prime *module* real,
non-faked outbound capability. Each is env-gated and fail-open (best-effort):
a channel that is not configured, or a transient failure, never blocks the
primary path — it is reported to the event sink instead (NO_SILENT_FAILURES).

- ``TeamsWebhookNotifier``  -> posts an Adaptive Card to ``TEAMS_WEBHOOK_URL``
  (Teams Workflows incoming-webhook schema).
- ``EventGridPublisher``    -> POSTs Event Grid schema events to
  ``EVENTGRID_ENDPOINT`` authenticated with ``aeg-sas-key`` (``EVENTGRID_KEY``).
- ``SqlMcpReader``          -> read-only parameterised SELECT/WITH via the
  ``sql-mcp`` MCP Streamable-HTTP gate (``SQL_MCP_URL``); reuses the
  same session handshake as the fabric-proxy client.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

_MCP_PROTOCOL_VERSION = "2024-11-05"
_SSL_CTX = ssl.create_default_context()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# Microsoft Teams (outbound Adaptive Card via Workflows webhook)              #
# --------------------------------------------------------------------------- #
class TeamsWebhookNotifier:
    """Posts an Adaptive Card to the Teams Workflows incoming webhook."""

    def __init__(self, url: Optional[str] = None, *, timeout: float = 8.0) -> None:
        self.url = (url or os.getenv("TEAMS_WEBHOOK_URL") or "").strip()
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.url)

    def notify(
        self, title: str, fields: Dict[str, Any], *, correlation_id: str = ""
    ) -> Dict[str, Any]:
        if not self.configured:
            return {"sent": False, "reason": "TEAMS_WEBHOOK_URL not configured"}
        body: List[Dict[str, Any]] = [
            {
                "type": "TextBlock",
                "text": str(title),
                "weight": "bolder",
                "size": "medium",
            }
        ]
        for k, v in fields.items():
            body.append({"type": "TextBlock", "text": f"{k}: {v}", "wrap": True})
        if correlation_id:
            body.append(
                {
                    "type": "TextBlock",
                    "text": f"correlationId: {correlation_id}",
                    "isSubtle": True,
                    "spacing": "small",
                }
            )
        payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": body,
                    },
                }
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(
                req, timeout=self.timeout, context=_SSL_CTX
            ) as resp:
                return {"sent": True, "status": resp.status}
        except urllib.error.HTTPError as exc:
            return {"sent": False, "status": exc.code, "reason": exc.reason}
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            return {"sent": False, "reason": str(exc)}


# --------------------------------------------------------------------------- #
# Azure Event Grid (outbound domain events)                                   #
# --------------------------------------------------------------------------- #
class EventGridPublisher:
    """Publishes Event Grid schema events to a custom topic (aeg-sas-key auth)."""

    def __init__(
        self,
        endpoint: Optional[str] = None,
        key: Optional[str] = None,
        *,
        timeout: float = 8.0,
    ) -> None:
        self.endpoint = (
            endpoint
            or os.getenv("EVENTGRID_ENDPOINT")
            or os.getenv("EVENTGRID_TOPIC_ENDPOINT")
            or ""
        ).strip()
        self.key = (key or os.getenv("EVENTGRID_KEY") or "").strip()
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.endpoint and self.key)

    def publish(
        self,
        event_type: str,
        subject: str,
        data: Dict[str, Any],
        *,
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        if not self.configured:
            return {"sent": False, "reason": "EVENTGRID_ENDPOINT/KEY not configured"}
        event = [
            {
                "id": correlation_id or str(uuid.uuid4()),
                "eventType": event_type,
                "subject": subject,
                "eventTime": _utcnow(),
                "dataVersion": "1.0",
                "data": data,
            }
        ]
        payload = json.dumps(event).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json", "aeg-sas-key": self.key},
        )
        try:
            with urllib.request.urlopen(
                req, timeout=self.timeout, context=_SSL_CTX
            ) as resp:
                return {"sent": True, "status": resp.status}
        except urllib.error.HTTPError as exc:
            return {"sent": False, "status": exc.code, "reason": exc.reason}
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            return {"sent": False, "reason": str(exc)}


# --------------------------------------------------------------------------- #
# sql-mcp (read-only SELECT/WITH via MCP Streamable-HTTP)                 #
# --------------------------------------------------------------------------- #
class SqlMcpError(RuntimeError):
    """Raised when a sql-mcp read cannot be completed."""


# sql-mcp deployments expose the read-only query tool under different names;
# query() walks these candidates when the requested name is unknown.
_SQL_MCP_TOOL_CANDIDATES = ("postgres_query", "sql_query")


def _is_unknown_tool(exc: "SqlMcpError") -> bool:
    msg = str(exc).lower()
    return "not found" in msg or "-32602" in msg


class SqlMcpReader:
    """Minimal MCP Streamable-HTTP client for the read-only sql-mcp gate.

    Establishes an MCP session (initialize -> Mcp-Session-Id ->
    notifications/initialized), issues ``tools/call`` for the ``query`` tool,
    and parses ``application/json`` or ``text/event-stream`` (SSE) responses.
    Read-only by construction: sql-mcp rejects anything but SELECT/WITH.
    """

    def __init__(
        self,
        url: Optional[str] = None,
        *,
        timeout: float = 15.0,
        source: str = "benjii-prime",
    ) -> None:
        self.url = (
            url
            or os.getenv("SQL_MCP_URL")
            or os.getenv("POSTGRES_MCP_URL")
            or ""
        ).strip()
        self.timeout = timeout
        self.source = source
        self._session_id: Optional[str] = None

    @property
    def configured(self) -> bool:
        return bool(self.url)

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-Correlation-Id": correlation_id,
            "X-Kore-Source": self.source,
        }
        if self._session_id:
            h["Mcp-Session-Id"] = self._session_id
        return h

    def _raw_post(self, message: Dict[str, Any], correlation_id: str):
        body = json.dumps(message).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=body, method="POST", headers=self._headers(correlation_id)
        )
        return urllib.request.urlopen(req, timeout=self.timeout, context=_SSL_CTX)

    @staticmethod
    def _parse_body(resp) -> Optional[Dict[str, Any]]:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        raw = resp.read().decode("utf-8")
        if not raw.strip():
            return None
        if "text/event-stream" in ctype:
            envelope: Optional[Dict[str, Any]] = None
            for line in raw.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    data = line[len("data:") :].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        envelope = json.loads(data)
                    except json.JSONDecodeError:
                        continue
            return envelope
        return json.loads(raw)

    def _open_session(self, correlation_id: str) -> None:
        self._session_id = None
        init = {
            "jsonrpc": "2.0",
            "id": correlation_id,
            "method": "initialize",
            "params": {
                "protocolVersion": _MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": self.source, "version": "1.0"},
            },
        }
        try:
            with self._raw_post(init, correlation_id) as resp:
                sid = resp.headers.get("Mcp-Session-Id")
                self._parse_body(resp)
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise SqlMcpError(f"sql-mcp unreachable: {exc}") from exc
        if not sid:
            raise SqlMcpError("sql-mcp did not issue an MCP session id")
        self._session_id = sid
        try:
            with self._raw_post(
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                correlation_id,
            ):
                pass
        except (urllib.error.URLError, OSError, TimeoutError):
            pass

    def query(
        self,
        sql: str,
        params: Optional[List[Any]] = None,
        *,
        max_rows: int = 100,
        correlation_id: Optional[str] = None,
        tool: Optional[str] = None,
    ) -> Any:
        """Run a read-only SELECT/WITH via sql-mcp and return the payload.

        sql-mcp deployments name the query tool differently (``postgres_query``
        vs ``sql_query``); when the requested tool is unknown the call is
        retried once against each known alias before failing.
        """
        if not self.configured:
            raise SqlMcpError("SQL_MCP_URL not configured")
        base = tool or os.getenv("SQL_MCP_TOOL") or _SQL_MCP_TOOL_CANDIDATES[0]
        candidates = [base] + [t for t in _SQL_MCP_TOOL_CANDIDATES if t != base]
        last_exc: Optional[SqlMcpError] = None
        for name in candidates:
            try:
                return self._query_with_tool(
                    name, sql, params, max_rows=max_rows, correlation_id=correlation_id
                )
            except SqlMcpError as exc:
                last_exc = exc
                if not _is_unknown_tool(exc):
                    raise
        raise last_exc if last_exc else SqlMcpError("sql-mcp query failed")

    def _query_with_tool(
        self,
        tool: str,
        sql: str,
        params: Optional[List[Any]],
        *,
        max_rows: int,
        correlation_id: Optional[str],
    ) -> Any:
        cid = correlation_id or str(uuid.uuid4())
        call = {
            "jsonrpc": "2.0",
            "id": cid,
            "method": "tools/call",
            "params": {
                "name": tool,
                "arguments": {"sql": sql, "params": params or [], "maxRows": max_rows},
            },
        }
        envelope: Optional[Dict[str, Any]] = None
        for attempt in range(4):
            if not self._session_id:
                self._open_session(cid)
            try:
                with self._raw_post(call, cid) as resp:
                    envelope = self._parse_body(resp)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    # mcp-sql binds the MCP session asynchronously: the first
                    # tools/call on a fresh session can 404 "Session not found"
                    # once, then succeed on the SAME session. Retry the same
                    # session first; only rotate to a fresh session if it
                    # keeps failing.
                    if attempt % 2 == 1:
                        self._session_id = None
                    continue
                raise SqlMcpError(
                    f"sql-mcp HTTP {exc.code}: {exc.reason}"
                ) from exc
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                raise SqlMcpError(f"sql-mcp unreachable: {exc}") from exc

        if not isinstance(envelope, dict):
            raise SqlMcpError("sql-mcp returned no JSON-RPC envelope")
        if envelope.get("error"):
            raise SqlMcpError(f"sql-mcp tool error: {envelope['error']}")
        result = envelope.get("result")
        if not isinstance(result, dict):
            raise SqlMcpError("sql-mcp returned no result")
        if result.get("isError"):
            raise SqlMcpError(f"sql-mcp query error: {_text_of(result)}")
        return _unwrap_tool_result(result)

    def ping(self, *, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        """Read-only liveness read: ``SELECT 1``. Returns {ok, result} or raises."""
        res = self.query("SELECT 1 AS ok", correlation_id=correlation_id, max_rows=1)
        return {"ok": True, "result": res}


def _text_of(result: Dict[str, Any]) -> str:
    content = result.get("content")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                return str(item.get("text", ""))
    return json.dumps(result)[:300]


def _unwrap_tool_result(result: Dict[str, Any]) -> Any:
    text = _text_of(result)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {"raw": text}

# Back-compat aliases for the pre-rename (PostgreSQL-era) names.
PostgresMcpError = SqlMcpError
PostgresMcpReader = SqlMcpReader
