"""Fabric write-through binding for the Benjii Prime control plane.

Routes authoritative writes through the KoreNet **fabric-proxy-mcp** - the
mandatory write/execute gate that funnels all mutations through the Fabric
internal API (doctrine: "Routes writes through Fabric with full audit trail").

The fabric-proxy exposes its tools over the MCP **Streamable HTTP** transport at
``FABRIC_PROXY_URL`` (the in-cluster gate
``http://mcp-fabric-proxy.korenet-copilot.svc.cluster.local:8080/mcp``):
``fabric.execute``, ``fabric.confirmRoute``, ``fabric.query``,
``fabric.sqlExecute``. Every ``fabric.execute`` is PNR-preflight gated at
the proxy, so writes remain fail-closed under the sovereign go-live gate.

This client is stdlib-only (urllib). It performs the MCP session handshake
(``initialize`` -> ``Mcp-Session-Id`` -> ``notifications/initialized``), issues
``tools/call``, and parses either ``application/json`` or ``text/event-stream``
(SSE) responses. It carries a ``correlationId`` on every call and is
**fail-closed for required writes**: if the proxy is unreachable/errors and the
write is required, it raises ``FabricBindingError`` rather than silently dropping
the mutation. Mirror (best-effort) writes return a structured error dict.
"""

from __future__ import annotations

import http.cookiejar
import json
import os
import ssl
import threading
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional

_MCP_PROTOCOL_VERSION = "2024-11-05"


class FabricBindingError(RuntimeError):
    """Raised when a REQUIRED Fabric write cannot be routed through the proxy."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class FabricBinding:
    """Minimal MCP JSON-RPC 2.0 client for the KoreNet fabric-proxy write gate."""

    def __init__(
        self,
        url: Optional[str] = None,
        *,
        timeout: float = 20.0,
        source: str = "benjii-prime",
    ) -> None:
        self.url = (url or os.getenv("FABRIC_PROXY_URL") or "").strip()
        self.timeout = timeout
        self.source = source
        self._session_id: Optional[str] = None
        self._protocol_version: Optional[str] = None
        self._opener: Optional[urllib.request.OpenerDirector] = None
        self._session_lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(self.url)

    # -- MCP Streamable-HTTP transport helpers --------------------------------

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-Correlation-Id": correlation_id,
            "X-Kore-Source": self.source,
        }
        if self._session_id:
            h["Mcp-Session-Id"] = self._session_id
        if self._protocol_version:
            h["MCP-Protocol-Version"] = self._protocol_version
        return h

    def _raw_post(self, message: Dict[str, Any], correlation_id: str):
        body = json.dumps(message).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=body, method="POST", headers=self._headers(correlation_id)
        )
        assert self._opener is not None
        return self._opener.open(req, timeout=self.timeout)

    @staticmethod
    def _parse_body(resp) -> Optional[Dict[str, Any]]:
        """Return the JSON-RPC envelope from a JSON or SSE (event-stream) body."""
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
        """initialize -> capture Mcp-Session-Id -> notifications/initialized."""
        self._session_id = None
        self._protocol_version = None
        cert = os.getenv("FABRIC_PROXY_CLIENT_CERT_FILE")
        key = os.getenv("FABRIC_PROXY_CLIENT_KEY_FILE")
        # Preserve the ingress affinity cookie throughout the MCP session.
        handlers: list[urllib.request.BaseHandler] = [
            _NoRedirect(),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        ]
        if cert or key:
            if not cert or not key or not self.url.startswith("https://"):
                raise FabricBindingError(
                    "Fabric proxy mTLS requires HTTPS and both client credential files"
                )
            try:
                context = ssl.create_default_context()
                context.load_cert_chain(cert, key)
            except (OSError, ValueError) as exc:
                raise FabricBindingError(
                    "Fabric proxy client certificate or key could not be loaded"
                ) from exc
            handlers.append(urllib.request.HTTPSHandler(context=context))
        self._opener = urllib.request.build_opener(*handlers)
        init = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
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
                envelope = self._parse_body(resp)
            result = envelope.get("result") if isinstance(envelope, dict) else None
            version = (
                result.get("protocolVersion") if isinstance(result, dict) else None
            )
            if not sid or not isinstance(version, str) or not version:
                raise FabricBindingError(
                    "fabric-proxy returned an incomplete MCP initialize response"
                )
            self._session_id = sid
            self._protocol_version = version
            with self._raw_post(
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                correlation_id,
            ):
                pass
        except (urllib.error.URLError, OSError, ValueError) as exc:
            self._session_id = None
            self._protocol_version = None
            raise FabricBindingError(
                f"fabric-proxy MCP handshake failed: {exc}"
            ) from exc

    def _rpc(
        self, tool: str, arguments: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        """Issue a single MCP tools/call and return the parsed tool payload.

        Establishes an MCP session on first use and re-initializes once on
        session expiry (HTTP 404). Raises FabricBindingError on any transport,
        protocol, or tool error so callers can enforce fail-closed semantics for
        required writes.
        """
        if not self.configured:
            raise FabricBindingError("FABRIC_PROXY_URL not configured")

        call = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }

        envelope: Optional[Dict[str, Any]] = None
        for attempt in range(2):
            if not self._session_id:
                self._open_session(correlation_id)
            try:
                with self._raw_post(call, correlation_id) as resp:
                    envelope = self._parse_body(resp)
                break
            except urllib.error.HTTPError as exc:
                # Session expired -> drop it and retry once with a fresh session.
                if exc.code == 404 and attempt == 0:
                    self._session_id = None
                    continue
                raise FabricBindingError(
                    f"fabric-proxy HTTP {exc.code}: {exc.reason}"
                ) from exc
            except (urllib.error.URLError, OSError, ValueError) as exc:
                raise FabricBindingError(
                    f"fabric-proxy MCP call failed: {exc}"
                ) from exc

        if not isinstance(envelope, dict):
            raise FabricBindingError("fabric-proxy returned no JSON-RPC envelope")
        if envelope.get("error"):
            raise FabricBindingError(f"fabric-proxy tool error: {envelope['error']}")
        result = envelope.get("result")
        if not isinstance(result, dict):
            raise FabricBindingError("fabric-proxy returned no result")
        if result.get("isError"):
            raise FabricBindingError(f"fabric tool reported error: {_text_of(result)}")
        return _unwrap_tool_result(result)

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
        try:
            proxy_cid = str(uuid.UUID(cid))
        except ValueError:
            # Prime also generates COR-... IDs. Keep the original trace header
            # and supply a stable UUID to the proxy's tool schema.
            proxy_cid = str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"urn:korenet:correlation:{cid}")
            )
        args = {
            "operation": operation,
            "entityId": entity,
            "payload": payload,
            "agentId": self.source,
            "correlationId": proxy_cid,
        }
        try:
            with self._session_lock:
                result = self._rpc("fabric.execute", args, cid)
            return {"ok": True, "correlationId": cid, "result": result}
        except FabricBindingError as exc:
            if required:
                raise
            return {"ok": False, "correlationId": cid, "error": str(exc)}

    # Upsert (MERGE) against the orchestration-evidence mirror table. The
    # execution plane wires only ``sql.execute``  legacy entity operations such
    # as ``upsert`` are not implemented upstream  so mirror persistence routes
    # a single parameterized MERGE through ``fabric.sqlExecute``. Parameters are
    # positional ``$1..$N`` per the execution-plane contract. DDL never passes
    # this path; the table is provisioned out-of-band.
    _MIRROR_SQL = (
        "MERGE fabric.benjii_orchestration_mirror AS target "
        "USING (SELECT $1 AS EntityKind, $2 AS EntityId) AS src "
        "ON target.EntityKind = src.EntityKind AND target.EntityId = src.EntityId "
        "WHEN MATCHED THEN UPDATE SET PayloadJson=$3, CorrelationId=$4, "
        "UpdatedAtUtc=SYSUTCDATETIME() "
        "WHEN NOT MATCHED THEN INSERT (EntityKind, EntityId, PayloadJson, "
        "CorrelationId, SourceAgent) VALUES ($1, $2, $3, $4, 'benjii-prime');"
    )

    def mirror_write(
        self,
        entity_kind: str,
        entity_id: str,
        payload: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
        required: bool = False,
    ) -> Dict[str, Any]:
        """Mirror authoritative evidence into fabric.benjii_orchestration_mirror.

        Same fail-closed/best-effort semantics as ``execute``: required writes
        raise FabricBindingError, mirror writes return a structured error dict.
        """
        cid = correlation_id or str(uuid.uuid4())
        try:
            proxy_cid = str(uuid.UUID(cid))
        except ValueError:
            proxy_cid = str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"urn:korenet:correlation:{cid}")
            )
        args = {
            "sql": self._MIRROR_SQL,
            "parameters": [
                entity_kind[:64],
                entity_id[:128],
                json.dumps(payload, separators=(",", ":"), default=str),
                cid[:128],
            ],
            "agentId": self.source,
            "correlationId": proxy_cid,
        }
        try:
            with self._session_lock:
                result = self._rpc("fabric.sqlExecute", args, cid)
            return {"ok": True, "correlationId": cid, "result": result}
        except FabricBindingError as exc:
            if required:
                raise
            return {"ok": False, "correlationId": cid, "error": str(exc)}

    def write_delivery_receipt(
        self,
        principal_hash: str,
        message_hash: str,
        recipient: str,
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Insert an immutable receipt; never treat transport success as delivery proof."""
        import hashlib
        import re

        if any(
            not re.fullmatch(r"[0-9a-f]{64}", h) for h in (principal_hash, message_hash)
        ):
            raise ValueError("Expected canonical SHA-256 hex digests")
        if not recipient or len(recipient) > 256 or recipient in ("*", "fleet"):
            raise ValueError("Explicit recipient required")
        if not correlation_id or len(correlation_id) > 128:
            raise ValueError("Invalid correlation identifier")
        receipt_id = hashlib.sha256(
            json.dumps(
                [principal_hash, message_hash, recipient, correlation_id],
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        sql = (
            "MERGE fabric.agent_mail_delivery_receipts WITH (HOLDLOCK) AS target "
            "USING (SELECT CONVERT(binary(32), $1, 2) AS ReceiptId) AS src "
            "ON target.ReceiptId = src.ReceiptId "
            "WHEN NOT MATCHED THEN INSERT "
            "(ReceiptId, PrincipalHash, MessageHash, Recipient, CorrelationId) "
            "VALUES (src.ReceiptId, CONVERT(binary(32), $2, 2), "
            "CONVERT(binary(32), $3, 2), $4, $5);"
        )
        proxy_cid = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"urn:korenet:receipt:{receipt_id}")
        )
        with self._session_lock:
            result = self._rpc(
                "fabric.sqlExecute",
                {
                    "sql": sql,
                    "parameters": [
                        receipt_id,
                        principal_hash,
                        message_hash,
                        recipient,
                        correlation_id,
                    ],
                    "agentId": self.source,
                    "correlationId": proxy_cid,
                },
                correlation_id,
            )
        # The deployed SQL result contract must be independently verified before
        # an ACK endpoint can interpret this response as durable receipt proof.
        return {
            "receiptId": receipt_id,
            "status": "WRITE_RESPONSE_UNVERIFIED",
            "result": result,
        }


def _text_of(result: Dict[str, Any]) -> str:
    """Extract the first text content block from an MCP tool result."""
    content = result.get("content")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                return str(item.get("text", ""))
    return json.dumps(result)[:300]


def _unwrap_tool_result(result: Dict[str, Any]) -> Any:
    """Return the tool's structured payload (parse first text content as JSON)."""
    text = _text_of(result)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {"raw": text}
