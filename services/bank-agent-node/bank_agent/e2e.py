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
- ``matrix``: consult the global bank handover matrix
  (``EDGE_HANDOVER_MATRIX_PATH`` / ``HANDOVER_MATRIX_PATH`` →
  ``korenet.bank-handover-matrix.v1``) and try the target's declared
  transports in order (``direct`` first, then ``qsm`` by default — the
  QSM mandate is out-of-band routing when the terrestrial route fails).
  A target absent from the matrix, or a member whose transports list is
  empty (owner-disabled), fails closed. A transport hop that did not
  return 2xx is unacknowledged; the same signed envelope — same body,
  same correlationId — is then handed to the next declared transport.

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


def _matrix_path() -> str:
    return (
        os.environ.get("EDGE_HANDOVER_MATRIX_PATH")
        or os.environ.get("HANDOVER_MATRIX_PATH")
        or ""
    ).strip()


def _load_matrix() -> Dict[str, Any]:
    path = _matrix_path()
    if not path:
        raise EdgeToEdgeUnavailable(
            "EDGE_TO_EDGE_TRANSPORT=matrix but EDGE_HANDOVER_MATRIX_PATH "
            "is unset"
        )
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            doc = json.load(handle)
    except Exception as exc:
        raise EdgeToEdgeUnavailable(f"handover matrix unreadable: {exc}")
    if not isinstance(doc, dict) or doc.get("schema") != (
        "korenet.bank-handover-matrix.v1"
    ) or not isinstance(doc.get("members"), list):
        raise EdgeToEdgeUnavailable(
            f"handover matrix at {path} is not a "
            "korenet.bank-handover-matrix.v1 document"
        )
    return doc


def _matrix_row(doc: Dict[str, Any], target_bic: str,
                target_slug: str) -> Dict[str, Any]:
    """Resolve the matrix row for a target. BIC is the primary key; the
    bank node id / edge slug is the fallback. No fuzzy matching — an
    unknown target is simply absent and the caller fails closed."""
    bic = (target_bic or "").strip().upper()
    slug = (target_slug or bic).strip().lower()
    for row in doc["members"]:
        if not isinstance(row, dict):
            continue
        if bic and str(row.get("bic") or "").upper() == bic:
            return row
    for row in doc["members"]:
        if not isinstance(row, dict):
            continue
        if slug and slug in (
            str(row.get("bankNodeId") or "").lower(),
            str(row.get("edgeSlug") or "").lower(),
        ):
            return row
    raise EdgeToEdgeUnavailable(
        f"target {target_bic or target_slug} is not in the handover matrix"
    )


def _deliver_via_matrix(doc: Dict[str, Any], target_bic: str,
                        target_slug: str) -> Dict[str, Any]:
    row = _matrix_row(_load_matrix(), target_bic, target_slug)
    handover = row.get("handover") if isinstance(row.get("handover"), dict) else {}
    transports = handover.get("transports")
    if not isinstance(transports, list) or not transports:
        raise EdgeToEdgeUnavailable(
            f"edge handover to {row.get('bankNodeId') or target_bic} is "
            "disabled — no transports declared"
        )
    slug = str(row.get("edgeSlug") or target_slug or target_bic)
    attempts = []
    for mode in transports:
        try:
            if mode == "direct":
                url = peer_url_for(target_bic, slug)
            elif mode == "qsm":
                url = mesh_endpoint() + MESH_RELAY_PATH
            else:
                attempts.append({"transport": mode, "error": "unknown"})
                continue
            result = _post(url, doc)
            result["transport"] = mode
        except EdgeToEdgeUnavailable as exc:
            attempts.append({"transport": mode, "error": str(exc)})
            continue
        if result["delivered"]:
            result["attempts"] = attempts
            result["matrixRow"] = row.get("bankNodeId")
            return result
        attempts.append(
            {
                "transport": mode,
                "error": f"HTTP {result['httpStatus']} "
                         f"{result['response'][:120]}",
            }
        )
    raise EdgeToEdgeUnavailable(
        f"all handover transports failed for {target_bic}: "
        + json.dumps(attempts)
    )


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
    elif mode == "matrix":
        return _deliver_via_matrix(doc, target_bic, target_slug)
    else:
        raise EdgeToEdgeUnavailable(f"unknown EDGE_TO_EDGE_TRANSPORT '{mode}'")
    if not result["delivered"]:
        raise EdgeToEdgeUnavailable(
            f"peer {target_bic} rejected e2e envelope: "
            f"HTTP {result['httpStatus']} {result['response'][:120]}")
    return result
