"""Sovereign-signing MCP client for the signing portal.

Thin stdlib-only client for the ``mcp-sovereign-signing`` MCP Streamable-HTTP
gate (``korenet.tools/sovereign_signing``, fleet port 9124). It performs the
same initialize/session handshake as ``benjii_outbound.SqlMcpReader`` and
issues ``tools/call`` requests.

Env-gated and fail-open by contract: when ``SIGNING_MCP_URL`` is unset the
portal still works — envelopes are signed with the local SHA-256 attestation
and the sovereign stamp is simply reported as ``not_configured`` rather than
faked (NO_SILENT_FAILURES / fabricated-write guard).
"""

from __future__ import annotations

import json
import logging
import os
import ssl
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

log = logging.getLogger("signing-portal.mcp")

_MCP_PROTOCOL_VERSION = "2024-11-05"
_SSL_CTX = ssl.create_default_context()


class SigningMcpError(Exception):
    pass


class SigningMcpClient:
    """Calls the sovereign-signing MCP over Streamable-HTTP."""

    def __init__(
        self,
        url: Optional[str] = None,
        *,
        timeout: float = 12.0,
        source: str = "signing-portal",
    ) -> None:
        self.url = (url or os.getenv("SIGNING_MCP_URL") or "").strip()
        self.timeout = timeout
        self.source = source
        self._session_id: Optional[str] = None

    @property
    def configured(self) -> bool:
        return bool(self.url)

    # ------------------------------------------------------------- transport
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
            raise SigningMcpError(f"sovereign-signing MCP unreachable: {exc}") from exc
        if not sid:
            raise SigningMcpError("sovereign-signing MCP did not issue a session id")
        self._session_id = sid
        try:
            with self._raw_post(
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                correlation_id,
            ):
                pass
        except (urllib.error.URLError, OSError, TimeoutError):
            pass

    # ------------------------------------------------------------- tools
    def call_tool(
        self,
        tool: str,
        arguments: Dict[str, Any],
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not self.configured:
            raise SigningMcpError("SIGNING_MCP_URL not configured")
        cid = correlation_id or str(uuid.uuid4())
        call = {
            "jsonrpc": "2.0",
            "id": cid,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
        envelope: Optional[Dict[str, Any]] = None
        last_exc: Optional[Exception] = None
        for _attempt in range(2):
            if not self._session_id:
                self._open_session(cid)
            try:
                with self._raw_post(call, cid) as resp:
                    envelope = self._parse_body(resp)
                break
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code in (400, 404):
                    # stale/expired session — re-handshake once
                    self._session_id = None
                    continue
                raise SigningMcpError(f"signing MCP HTTP {exc.code}") from exc
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                raise SigningMcpError(f"signing MCP unreachable: {exc}") from exc
        if envelope is None:
            raise SigningMcpError(f"signing MCP returned no result ({last_exc})")
        if "error" in envelope:
            raise SigningMcpError(str(envelope["error"]))
        result = envelope.get("result") or {}
        # MCP tool-level errors arrive as result.isError=true with a text block —
        # treat them as failures, never as successful tool output.
        if result.get("isError"):
            detail = ""
            for block in result.get("content") or []:
                if block.get("type") == "text":
                    detail = block.get("text") or ""
                    break
            raise SigningMcpError(f"tool error: {detail or 'isError'}")
        # MCP tool results carry structured content in `structuredContent` or
        # a `content` array of {type: text, text: <json>} blocks.
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"]
        for block in result.get("content") or []:
            if block.get("type") == "text":
                try:
                    parsed = json.loads(block.get("text") or "")
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    return {"text": block.get("text")}
        return result

    def list_tools(self, *, correlation_id: Optional[str] = None) -> List[str]:
        """Best-effort tool discovery — empty list when unavailable."""
        if not self.configured:
            return []
        cid = correlation_id or str(uuid.uuid4())
        call = {
            "jsonrpc": "2.0",
            "id": cid,
            "method": "tools/list",
            "params": {},
        }
        try:
            if not self._session_id:
                self._open_session(cid)
            with self._raw_post(call, cid) as resp:
                envelope = self._parse_body(resp)
            tools = ((envelope or {}).get("result") or {}).get("tools") or []
            return [t.get("name", "") for t in tools if t.get("name")]
        except Exception as exc:  # noqa: BLE001 — discovery is best-effort
            log.warning("signing MCP tools/list failed: %s", exc)
            return []

    # ------------------------------------------------------------- domain
    def sovereign_sign(
        self,
        *,
        payload_sha256: str,
        signer_email: str,
        envelope_id: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Attach a sovereign (hybrid Ed25519) stamp to a signature event.

        Returns ``{"stamped": False, "reason": ...}`` when unconfigured or the
        tool is unavailable — the local signature digest remains authoritative.
        """
        if not self.configured:
            return {"stamped": False, "reason": "SIGNING_MCP_URL not configured"}
        # sign_hybrid/sign_lick schema: {payload: object, timestamp?, nonce?} —
        # the signature is bound to the payload object plus timestamp + nonce.
        args = {
            "payload": {
                "payloadSha256": payload_sha256,
                "subject": envelope_id,
                "signer": signer_email,
            },
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "nonce": str(uuid.uuid4()),
        }
        # sign_hybrid is the quantum-resistant signing op; fall back to
        # sign_lick if the server exposes only the LICK tool.
        for tool in ("sign_hybrid", "sign_lick"):
            try:
                out = self.call_tool(tool, args, correlation_id=correlation_id)
            except SigningMcpError as exc:
                log.warning("signing MCP %s failed: %s", tool, exc)
                continue
            # A stamp is real only when the tool returned signature material —
            # an MCP error body must never report stamped=True. The hybrid signer
            # nests signatures under `envelope`; sign_lick returns them flat.
            env = out.get("envelope") if isinstance(out, dict) else None
            if isinstance(out, dict) and (
                out.get("signatures")
                or out.get("signature")
                or (isinstance(env, dict) and env.get("signatures"))
            ):
                out.setdefault("stamped", True)
                out["tool"] = tool
                return out
            log.warning("signing MCP %s returned no signature material: %s", tool, str(out)[:200])
        return {"stamped": False, "reason": "no signing tool accepted the request"}

    def verify_signature(
        self,
        *,
        payload_sha256: str,
        signature: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not self.configured:
            return {"verified": False, "reason": "SIGNING_MCP_URL not configured"}
        for tool in ("verify_signature", "verify_hybrid", "verify_lick"):
            try:
                out = self.call_tool(
                    tool,
                    {"payloadSha256": payload_sha256, "signature": signature},
                    correlation_id=correlation_id,
                )
                out["tool"] = tool
                return out
            except SigningMcpError:
                continue
        return {"verified": False, "reason": "no verify tool accepted the request"}


_CLIENT: Optional[SigningMcpClient] = None


def client() -> SigningMcpClient:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = SigningMcpClient()
    return _CLIENT
