"""Edge-to-edge envelope delivery between bank nodes.

Two transports, both fail-closed — a transport that cannot resolve a peer
raises ``EdgeToEdgeUnavailable`` and the caller surfaces the failure; nothing
is ever reported delivered that was not:

- ``direct``: POST the envelope to the peer edge's ingress
  (``EDGE_PEER_PATTERN`` rendered with ``{bic}`` / ``{slug}``, e.g.
  ``https://{slug}.edge.korenet.cloud``). Cross-cluster by design — bank
  edges live on their own regional clusters.
- ``qsm``: POST ``{targetBic, envelope}`` to the Quantum Satellite Mesh relay
  (``QSM_MESH_ENDPOINT`` → ``/api/v1/mesh/relay``), which forwards to the
  peer. The out-of-band path when the direct ingress is down.

Both transports sign the raw body with ICI_WEBHOOK_SECRET
(``X-Postman-Signature``/``X-KoreNet-E2E-Signature`` HMAC-SHA256 hex) so the
receiving node can verify peer provenance before it processes anything.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict

import httpx

logger = logging.getLogger("bank-agent.e2e")

E2E_PATH = "/api/v1/e2e/envelope"
MESH_RELAY_PATH = "/api/v1/mesh/relay"
_TIMEOUT = float(os.environ.get("EDGE_TO_EDGE_TIMEOUT_S", "10"))


class EdgeToEdgeUnavailable(RuntimeError):
    """Raised when the configured transport cannot resolve/reach a peer."""


def _secret() -> str:
    return os.environ.get("ICI_WEBHOOK_SECRET", "")


def sign_body(body: bytes) -> str:
    return hmac.new(_secret().encode(), body, hashlib.sha256).hexdigest()


def verify_body(body: bytes, signature: str) -> bool:
    if not _secret() or not signature:
        return False
    return hmac.compare_digest(sign_body(body), signature)


def transport() -> str:
    return os.environ.get("EDGE_TO_EDGE_TRANSPORT", "off").strip().lower()


def peer_url_for(bic: str, slug: str = "") -> str:
    pattern = os.environ.get("EDGE_PEER_PATTERN", "").strip()
    if not pattern:
        raise EdgeToEdgeUnavailable(
            "EDGE_TO_EDGE_TRANSPORT=direct but EDGE_PEER_PATTERN is unset"
        )
    return pattern.replace("{bic}", bic.lower()).replace(
        "{slug}", (slug or bic).lower()) + E2E_PATH


def mesh_endpoint() -> str:
    ep = os.environ.get("QSM_MESH_ENDPOINT", "").strip().rstrip("/")
    if not ep:
        raise EdgeToEdgeUnavailable(
            "EDGE_TO_EDGE_TRANSPORT=qsm but QSM_MESH_ENDPOINT is unset"
        )
    return ep


def build_e2e_envelope(envelope: Dict[str, Any], source_node: str,
                       source_bic: str, target_bic: str,
                       target_slug: str = "") -> Dict[str, Any]:
    return {
        "schema": "korenet.edge-to-edge.v1",
        "sentAt": datetime.now(timezone.utc).isoformat(),
        "sourceNode": source_node,
        "sourceBic": source_bic,
        "targetBic": target_bic,
        "targetSlug": target_slug,
        "correlationId": envelope.get("correlationId"),
        "envelope": envelope,
    }


def _post(url: str, doc: Dict[str, Any]) -> Dict[str, Any]:
    body = json.dumps(doc, separators=(",", ":")).encode()
    headers = {
        "Content-Type": "application/json",
        "X-KoreNet-E2E-Signature": sign_body(body),
    }
    cid = doc.get("correlationId")
    if cid:
        headers["X-Correlation-Id"] = str(cid)
    try:
        resp = httpx.post(url, content=body, headers=headers, timeout=_TIMEOUT)
    except Exception as exc:
        raise EdgeToEdgeUnavailable(f"{url}: {exc}") from exc
    return {
        "httpStatus": resp.status_code,
        "delivered": 200 <= resp.status_code < 300,
        "response": resp.text[:400],
        "url": url.split(E2E_PATH)[0].split(MESH_RELAY_PATH)[0],
    }


def deliver(envelope: Dict[str, Any], target_bic: str, source_node: str,
            source_bic: str, target_slug: str = "") -> Dict[str, Any]:
    """Deliver an instruction/evidence envelope to a peer edge. Raises
    EdgeToEdgeUnavailable when the configured transport cannot deliver."""
    mode = transport()
    if mode in ("off", "", "none"):
        raise EdgeToEdgeUnavailable("edge-to-edge transport disabled")
    doc = build_e2e_envelope(envelope, source_node, source_bic, target_bic,
                             target_slug)
    if mode == "direct":
        result = _post(peer_url_for(target_bic, target_slug), doc)
        result["transport"] = "direct"
    elif mode == "qsm":
        result = _post(mesh_endpoint() + MESH_RELAY_PATH, doc)
        result["transport"] = "qsm"
    else:
        raise EdgeToEdgeUnavailable(f"unknown EDGE_TO_EDGE_TRANSPORT '{mode}'")
    if not result["delivered"]:
        raise EdgeToEdgeUnavailable(
            f"peer {target_bic} rejected e2e envelope: "
            f"HTTP {result['httpStatus']} {result['response'][:120]}")
    return result
