"""KoreNet QSM Relay — Quantum Satellite Mesh edge-to-edge transport hop.

The out-of-band leg of the edge delivery plane: a bank edge (or postman)
POSTs a ``korenet.edge-to-edge.v1`` envelope here when
``EDGE_TO_EDGE_TRANSPORT=qsm``; the relay resolves the target bank's edge
from ``EDGE_PEER_PATTERN`` and forwards the **exact raw body** so the
ICI_WEBHOOK_SECRET HMAC signature remains verifiable end-to-end.

Doctrine: a conduit, never a fabricator — the relay never alters, signs,
or acknowledges an envelope itself. Delivery is only what the peer edge
confirmed with a 2xx. An unresolvable peer is a 502, not a retry-until-luck.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from qsm_relay import __version__

try:
    import agent_self_heartbeat as _agent_self_heartbeat
except ImportError:  # pragma: no cover - copied into the production image
    _agent_self_heartbeat = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("qsm-relay")

E2E_PATH = "/api/v1/e2e/envelope"
_TIMEOUT = float(os.environ.get("EDGE_TO_EDGE_TIMEOUT_S", "10"))

app = FastAPI(title="KoreNet QSM Relay", version=__version__)

if _agent_self_heartbeat is not None:
    _agent_self_heartbeat.start_agent_self_heartbeat(
        "quantum-satellite-mesh", logger=logger
    )


class _State:
    def __init__(self) -> None:
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.relays_ok = 0
        self.relays_failed = 0
        self.rejected = 0
        self.last_error: Optional[str] = None


_state = _State()


def _secret() -> str:
    return os.environ.get("ICI_WEBHOOK_SECRET", "")


def _verify(body: bytes, signature: str) -> bool:
    if not _secret() or not signature:
        return False
    expected = hmac.new(_secret().encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def _matrix_path() -> str:
    return os.environ.get("HANDOVER_MATRIX_PATH", "").strip()


_matrix_cache: Dict[str, Any] = {"path": None, "mtime": None, "doc": None}


def _load_matrix() -> Optional[Dict[str, Any]]:
    """Load the global bank handover matrix when HANDOVER_MATRIX_PATH is
    configured. Returns None when unconfigured; raises when configured but
    unreadable/malformed — a configured authority that cannot be read is a
    fault, not a reason to guess."""
    path = _matrix_path()
    if not path:
        return None
    try:
        mtime = os.path.getmtime(path)
    except OSError as exc:
        raise RuntimeError(f"handover matrix unreadable: {exc}")
    if _matrix_cache["path"] == path and _matrix_cache["mtime"] == mtime:
        return _matrix_cache["doc"]
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            doc = json.load(handle)
    except Exception as exc:
        raise RuntimeError(f"handover matrix unreadable: {exc}")
    if not isinstance(doc, dict) or doc.get("schema") != (
        "korenet.bank-handover-matrix.v1"
    ) or not isinstance(doc.get("members"), list):
        raise RuntimeError(
            f"handover matrix at {path} is not a "
            "korenet.bank-handover-matrix.v1 document"
        )
    _matrix_cache.update({"path": path, "mtime": mtime, "doc": doc})
    return doc


def _matrix_row(doc: Dict[str, Any], bic: str, slug: str) -> Optional[Dict[str, Any]]:
    want_bic = (bic or "").strip().upper()
    want_slug = (slug or "").strip().lower()
    for row in doc.get("members", []):
        if not isinstance(row, dict):
            continue
        if want_bic and str(row.get("bic") or "").upper() == want_bic:
            return row
    for row in doc.get("members", []):
        if not isinstance(row, dict):
            continue
        if want_slug and want_slug in (
            str(row.get("bankNodeId") or "").lower(),
            str(row.get("edgeSlug") or "").lower(),
        ):
            return row
    return None


def _peer_urls(bic: str, slug: str) -> list:
    """Peer candidates in try-order. EDGE_PEER_PATTERNS is a ';'-separated
    list (in-cluster service first, public mTLS ingress as the cross-cluster
    fallback); EDGE_PEER_PATTERN alone still works."""
    raw = os.environ.get("EDGE_PEER_PATTERNS") or os.environ.get(
        "EDGE_PEER_PATTERN", ""
    )
    patterns = [p.strip() for p in raw.split(";") if p.strip()]
    if not patterns:
        raise RuntimeError("EDGE_PEER_PATTERN(S) unset — cannot resolve peers")
    return [
        p.replace("{bic}", bic.lower()).replace("{slug}", (slug or bic).lower())
        + E2E_PATH
        for p in patterns
    ]


@app.get("/health")
@app.get("/ready")
def health() -> Dict[str, Any]:
    # The relay cannot verify a single envelope without the HMAC secret and
    # cannot reach a peer without a pattern — either missing means not ready.
    hmac_ok = bool(_secret())
    peers_ok = bool(
        os.environ.get("EDGE_PEER_PATTERNS") or os.environ.get("EDGE_PEER_PATTERN")
    )
    # A configured handover matrix that cannot be read is a fault: the
    # operator declared it authoritative, so report not ready rather than
    # silently falling back to guessing peers.
    matrix_error = None
    if _matrix_path():
        try:
            _load_matrix()
        except RuntimeError as exc:
            matrix_error = str(exc)
    if not (hmac_ok and peers_ok) or matrix_error:
        return JSONResponse(
            {
                "status": "not_ready",
                "service": "qsm-relay",
                "hmacConfigured": hmac_ok,
                "peerPattern": peers_ok,
                "matrixConfigured": bool(_matrix_path()),
                "matrixError": matrix_error,
            },
            status_code=503,
        )
    return {"status": "ok", "service": "qsm-relay", "version": __version__}


@app.get("/status")
def status() -> Dict[str, Any]:
    matrix_members = None
    matrix_error = None
    if _matrix_path():
        try:
            doc = _load_matrix()
            matrix_members = len(doc.get("members", [])) if doc else 0
        except RuntimeError as exc:
            matrix_error = str(exc)
    return {
        "service": "qsm-relay",
        "version": __version__,
        "startedAt": _state.started_at,
        "peerPattern": os.environ.get("EDGE_PEER_PATTERN", "") or "UNSET",
        "hmacConfigured": bool(_secret()),
        "matrix": {
            "configured": bool(_matrix_path()),
            "loaded": matrix_members is not None,
            "members": matrix_members,
            "error": matrix_error,
        },
        "relays": {
            "ok": _state.relays_ok,
            "failed": _state.relays_failed,
            "rejected": _state.rejected,
        },
        "lastError": _state.last_error,
    }


@app.post("/api/v1/mesh/relay")
async def relay(request: Request) -> JSONResponse:
    raw = await request.body()
    sig = request.headers.get("X-KoreNet-E2E-Signature", "")
    if not _verify(raw, sig):
        _state.rejected += 1
        return JSONResponse({"relayed": False, "error": "SIGNATURE_INVALID"}, 401)
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError:
        return JSONResponse({"relayed": False, "error": "invalid JSON"}, 422)
    if doc.get("schema") != "korenet.edge-to-edge.v1":
        return JSONResponse(
            {"relayed": False, "error": "not an edge-to-edge envelope"}, 422
        )
    target_bic = str(doc.get("targetBic") or "").strip()
    if not target_bic:
        return JSONResponse({"relayed": False, "error": "no targetBic"}, 422)
    target_slug = str(doc.get("targetSlug") or "")
    # When a handover matrix is configured it is the authoritative target
    # directory: an unknown BIC/slug is refused outright (never relayed on a
    # guess), and the matrix's edgeSlug fills a missing targetSlug.
    if _matrix_path():
        try:
            matrix = _load_matrix()
        except RuntimeError as exc:
            _state.relays_failed += 1
            _state.last_error = str(exc)
            return JSONResponse({"relayed": False, "error": str(exc)}, 502)
        row = _matrix_row(matrix, target_bic, target_slug)
        if row is None:
            _state.rejected += 1
            return JSONResponse(
                {
                    "relayed": False,
                    "error": "E2E_TARGET_UNKNOWN: target is not in the "
                             "handover matrix",
                },
                422,
            )
        if not target_slug:
            target_slug = str(row.get("edgeSlug") or "")
        # A member whose transports exclude qsm has been owner-pinned away
        # from the mesh — the relay must not carry its traffic.
        handover = row.get("handover") if isinstance(row.get("handover"), dict) else {}
        transports = handover.get("transports")
        if isinstance(transports, list) and "qsm" not in transports:
            _state.rejected += 1
            return JSONResponse(
                {
                    "relayed": False,
                    "error": "E2E_TRANSPORT_DISALLOWED: qsm is not a "
                             "declared handover transport for "
                             f"{row.get('bankNodeId')}",
                },
                422,
            )
    try:
        urls = _peer_urls(target_bic, target_slug)
    except RuntimeError as exc:
        _state.relays_failed += 1
        _state.last_error = str(exc)
        return JSONResponse({"relayed": False, "error": str(exc)}, 502)
    headers = {
        "Content-Type": "application/json",
        "X-KoreNet-E2E-Signature": sig,
        "X-KoreNet-E2E-Via": "qsm-relay",
        **(
            {"X-Correlation-Id": str(doc["correlationId"])}
            if doc.get("correlationId")
            else {}
        ),
    }
    last_err = ""
    for url in urls:
        try:
            resp = httpx.post(url, content=raw, headers=headers, timeout=_TIMEOUT)
        except Exception as exc:
            last_err = f"{url}: {exc}"
            logger.warning("relay attempt %s failed: %s", url, exc)
            continue
        if 200 <= resp.status_code < 300:
            _state.relays_ok += 1
            logger.info(
                "relayed envelope to %s via %s (HTTP %s)",
                target_bic,
                url,
                resp.status_code,
            )
            return JSONResponse(
                {
                    "relayed": True,
                    "targetBic": target_bic,
                    "peerStatus": resp.status_code,
                    "via": "qsm-relay",
                    "peer": url.split(E2E_PATH)[0],
                },
                200,
            )
        last_err = f"{url}: HTTP {resp.status_code} {resp.text[:120]}"
    _state.relays_failed += 1
    _state.last_error = f"{target_bic}: {last_err}"
    logger.error("relay to %s failed on all peers: %s", target_bic, last_err)
    return JSONResponse(
        {"relayed": False, "error": f"peer unreachable: {last_err}"}, 502
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
