"""Minimal MCP client for the runbook-executor's streamable-HTTP transport
(sessionless). Replicates the invokeRunbook.ts flow: initialize →
notifications/initialized → tools/call runbooks_execute."""
import json
import logging
from typing import Any

import httpx

log = logging.getLogger("finalisation-orchestrator.executor")

MCP_PROTOCOL_VERSION = "2025-03-26"
_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


class ExecutorError(Exception):
    def __init__(self, message: str, body: Any = None):
        super().__init__(message)
        self.body = body


def _parse_response_body(resp: httpx.Response) -> dict:
    """Streamable HTTP may answer with plain JSON or an SSE frame."""
    ctype = resp.headers.get("content-type", "")
    if "text/event-stream" in ctype:
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        raise ExecutorError("SSE response contained no data frame")
    return resp.json()


def _rpc(client: httpx.Client, endpoint: str, method: str, params: dict | None) -> dict | None:
    if method.startswith("notifications/"):
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        resp = client.post(endpoint, json=payload, headers=_HEADERS)
        resp.raise_for_status()
        return None
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    headers = dict(_HEADERS)
    headers["MCP-Protocol-Version"] = MCP_PROTOCOL_VERSION
    resp = client.post(endpoint, json=payload, headers=headers)
    resp.raise_for_status()
    body = _parse_response_body(resp)
    if "error" in body:
        raise ExecutorError(body["error"].get("message", "MCP error"), body["error"])
    return body.get("result")


def _first_text(result: dict) -> str | None:
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
            return item["text"]
    return None


def call_runbooks_execute(
    endpoint: str,
    *,
    runbook_id: str,
    parameters: dict,
    correlation_id: str,
    severity: str,
    approval_envelope: dict,
    timeout_s: int = 120,
) -> dict:
    """Invoke runbooks_execute and return the parsed tool payload.
    Raises ExecutorError on transport or tool-level failure."""
    with httpx.Client(timeout=timeout_s) as client:
        _rpc(client, endpoint, "initialize", {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "finalisation-orchestrator", "version": "1.0.0"},
        })
        _rpc(client, endpoint, "notifications/initialized", None)
        result = _rpc(client, endpoint, "tools/call", {
            "name": "runbooks_execute",
            "arguments": {
                "runbookId": runbook_id,
                "parameters": parameters,
                "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
                "correlationId": correlation_id,
                "severity": severity,
                "approvalEnvelope": approval_envelope,
            },
        })
    if result is None:
        raise ExecutorError("tools/call returned no result")
    if result.get("isError"):
        text = _first_text(result)
        body = None
        if text:
            try:
                body = json.loads(text)
            except (json.JSONDecodeError, TypeError):
                body = text
        raise ExecutorError(
            (body.get("message") if isinstance(body, dict) else text) or "runbooks_execute refused",
            body,
        )
    text = _first_text(result)
    if text is None:
        return result
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {"raw": text}
