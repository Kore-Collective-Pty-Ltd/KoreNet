"""Stateless, read-only MCP transport for the single Benjii Prime authority.

Authentication is enforced by the existing QUEST middleware and the route.
No dispatch, commit, approval, or execution is available here.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Callable

PROTOCOL = "2025-03-26"
READS = {
    "benjii_health": "Read live authority health; health is not completion evidence.",
    "benjii_status": "Read Prime alignment and instance status.",
    "benjii_autonomy_policy": "Read the existing autonomy and gate policy.",
    "benjii_mesh_stats": "Read memory-mesh aggregate counts, including quarantine.",
    "benjii_mail_evidence": "Read recipient-bound evidence counts for one original dispatch correlation; never certifies an ACK or execution.",
}


def gateway_principal(ctx: Any) -> bool:
    if not isinstance(ctx, dict) or not isinstance(ctx.get("claims"), dict):
        return False
    return (
        ctx.get("agent_id") == "mcp-sovereign-gateway"
        and ctx["claims"].get("sub") == "agent:mcp-sovereign-gateway"
    )


def _schema(name):
    props = (
        {"correlationId": {"type": "string", "format": "uuid"}}
        if name == "benjii_mail_evidence"
        else {}
    )
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def _error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def dispatch_rpc(body: Any, reads: dict[str, Callable[..., Any]]):
    """Return (HTTP status, JSON-RPC payload). Valid notifications yield HTTP 202."""
    if (
        not isinstance(body, dict)
        or body.get("jsonrpc") != "2.0"
        or not isinstance(body.get("method"), str)
    ):
        return 400, _error(None, -32600, "Invalid Request")
    rid = body.get("id")
    if "id" not in body:
        return 202, None
    if isinstance(rid, bool) or not isinstance(rid, (str, int)) and rid is not None:
        return 400, _error(None, -32600, "Invalid Request")
    method = body["method"]
    params = body.get("params", {})
    if not isinstance(params, dict):
        return 200, _error(rid, -32602, "Invalid params")
    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "benjii-prime", "version": "1.0.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {
            "tools": [
                {
                    "name": name,
                    "description": desc,
                    "inputSchema": _schema(name),
                    "annotations": {"readOnlyHint": True, "openWorldHint": False},
                }
                for name, desc in READS.items()
                if name in reads
            ]
        }
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in READS or name not in reads:
            return 200, _error(rid, -32602, "Unknown or unavailable read tool")
        if not isinstance(args, dict) or set(args) != set(_schema(name)["required"]):
            return 200, _error(rid, -32602, "Invalid arguments")
        if name == "benjii_mail_evidence":
            corr = args["correlationId"]
            try:
                if not isinstance(corr, str) or str(uuid.UUID(corr)) != corr:
                    raise ValueError
            except (ValueError, AttributeError):
                return 200, _error(rid, -32602, "Canonical correlation UUID required")
        try:
            value = reads[name](args["correlationId"]) if args else reads[name]()
            result = {
                "content": [
                    {"type": "text", "text": json.dumps(value, allow_nan=False)}
                ]
            }
        except Exception:
            # Never turn a failed read or absent recipient binding into an ACK.
            result = {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": "Read unavailable or unauthorized; evidence unknown.",
                    }
                ],
            }
    else:
        return 200, _error(rid, -32601, "Method not found")
    return 200, {"jsonrpc": "2.0", "id": rid, "result": result}
