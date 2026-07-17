"""Fabric write-through binding for the Benjii Prime control plane.

Routes authoritative writes through the KoreNet **fabric-proxy-mcp** - the
mandatory write/execute gate that funnels all mutations through the Fabric
internal API (doctrine: "Routes writes through Fabric with full audit trail").

The fabric-proxy exposes MCP tools over JSON-RPC 2.0 at ``FABRIC_PROXY_URL``
(default the in-pod sidecar ``http://127.0.0.1:9101/mcp``): ``fabric.execute``,
``fabric.confirmRoute``, ``fabric.query``, ``fabric.postgresExecute``.

This client is stdlib-only (urllib) so it adds no dependency, carries a
``correlationId`` on every call, and is **fail-closed for required writes**: if
the proxy is unreachable/errors and the write is required, it raises
``FabricBindingError`` rather than silently dropping the mutation. Mirror
(best-effort) writes return a structured error dict instead of raising.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional


class FabricBindingError(RuntimeError):
    """Raised when a REQUIRED Fabric write cannot be routed through the proxy."""


class FabricBinding:
    """Minimal MCP JSON-RPC 2.0 client for the KoreNet fabric-proxy write gate."""

    def __init__(
        self,
        url: Optional[str] = None,
        *,
        timeout: float = 8.0,
        source: str = "benjii-prime",
    ) -> None:
        self.url = (url or os.getenv("FABRIC_PROXY_URL") or "").strip()
        self.timeout = timeout
        self.source = source

    @property
    def configured(self) -> bool:
        return bool(self.url)

    def _rpc(
        self, tool: str, arguments: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        """Issue a single MCP tools/call and return the parsed tool result.

        Raises FabricBindingError on any transport, protocol, or tool error so
        callers can enforce fail-closed semantics for required writes.
        """
        if not self.configured:
            raise FabricBindingError("FABRIC_PROXY_URL not configured")

        body = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": correlation_id,
                "method": "tools/call",
                "params": {"name": tool, "arguments": arguments},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Correlation-Id": correlation_id,
                "X-Kore-Source": self.source,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise FabricBindingError(f"fabric-proxy unreachable: {exc}") from exc

        try:
            envelope = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise FabricBindingError(f"fabric-proxy returned non-JSON: {exc}") from exc

        if isinstance(envelope, dict) and envelope.get("error"):
            raise FabricBindingError(f"fabric-proxy tool error: {envelope['error']}")
        result = envelope.get("result") if isinstance(envelope, dict) else None
        if result is None:
            raise FabricBindingError("fabric-proxy returned no result")
        return result

    def execute(
        self,
        entity: str,
        operation: str,
        payload: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
        required: bool = False,
    ) -> Dict[str, Any]:
        """Route an authoritative write through Fabric (fabric.execute).

        ``required=True`` => fail-closed (raise) if the proxy cannot confirm the
        write. ``required=False`` (mirror) => return ``{"ok": False, "error": ...}``
        on failure so the caller's primary path (VectorMesh/KoreChain) is never
        blocked by a Fabric-plane hiccup.
        """
        cid = correlation_id or str(uuid.uuid4())
        args = {
            "entity": entity,
            "operation": operation,
            "payload": payload,
            "correlationId": cid,
            "source": self.source,
        }
        try:
            result = self._rpc("fabric.execute", args, cid)
            return {"ok": True, "correlationId": cid, "result": result}
        except FabricBindingError as exc:
            if required:
                raise
            return {"ok": False, "correlationId": cid, "error": str(exc)}
