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
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from qsm_relay import __version__
from qsm_relay.handoff_matrix import (
    HandoffMatrixError,
    HandoffRejected,
    get_matrix,
)

try:
    import agent_self_heartbeat as _agent_self_heartbeat
except ImportError:  # pragma: no cover - copied into the production image
    _agent_self_heartbeat = None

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


@app.middleware("http")
async def event_law_fields(request: Request, call_next):
    """Attach the fleet event-law identity fields to every JSON response.

    This affects only the relay's own responses; the signed edge envelope body
    is forwarded byte-for-byte and is never mutated.
    """
    response = await call_next(request)
    if "application/json" not in response.headers.get("content-type", ""):
        return response
    body = b""
    async for chunk in response.body_iterator:
        body += chunk
    headers = {
        k: v
        for k, v in response.headers.items()
        if k.lower() not in ("content-length", "content-type")
    }
    try:
        payload = json.loads(body)
    except (TypeError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        return JSONResponse(
            status_code=response.status_code,
            content=payload,
            headers=headers,
        )
    correlation_id = str(
        payload.get("correlationId")
        or request.headers.get("X-Correlation-Id")
        or uuid.uuid4()
    )
    payload.setdefault("correlationId", correlation_id)
    payload.setdefault(
        "causationId", request.headers.get("X-Causation-Id") or correlation_id
    )
    payload.setdefault("timestampUtc", datetime.now(timezone.utc).isoformat())
    payload.setdefault("eventType", "qsm.relay.response")
    return JSONResponse(
        status_code=response.status_code,
        content=payload,
        headers=headers,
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


def _legacy_peer_patterns() -> list:
    raw = os.environ.get("EDGE_PEER_PATTERNS") or os.environ.get(
        "EDGE_PEER_PATTERN", ""
    )
    return [p.strip() for p in raw.split(";") if p.strip()]


def _resolve_peer(bic: str, slug: str):
    """Resolve a target through the global bank handoff matrix, preserving
    EDGE_PEER_PATTERN(S) as the backwards-compatible fallback."""
    return get_matrix().resolve(
        bic,
        slug,
        E2E_PATH,
        _legacy_peer_patterns(),
    )


@app.get("/health")
@app.get("/ready")
def health() -> Dict[str, Any]:
    # The relay cannot verify a single envelope without the HMAC secret and
    # cannot reach a peer without a pattern — either missing means not ready.
    hmac_ok = bool(_secret())
    matrix_error = ""
    try:
        matrix = get_matrix()
        peers_ok = bool(
            os.environ.get("EDGE_PEER_PATTERNS")
            or os.environ.get("EDGE_PEER_PATTERN")
            or matrix.defaults.get("peerPatterns")
        )
    except HandoffMatrixError as exc:
        # A declared routing authority that cannot be read is a fault, never
        # a silent fallback to guessing peers — report not ready even when
        # legacy peer patterns would otherwise carry traffic.
        matrix_error = str(exc)
        peers_ok = False
    if not (hmac_ok and peers_ok):
        return JSONResponse(
            {
                "status": "not_ready",
                "service": "qsm-relay",
                "hmacConfigured": hmac_ok,
                "peerPattern": peers_ok,
                "matrixConfigured": True,
                "matrixError": matrix_error or None,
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
        "handoffMatrix": get_matrix().summary(),
    }


@app.get("/api/v1/mesh/handoff-matrix")
def handoff_matrix_status() -> Dict[str, Any]:
    """Read-only matrix posture; contains routing metadata, never secrets."""
    return get_matrix().summary()


@app.get("/api/v1/mesh/handoff-matrix/entries")
def handoff_matrix_entries(region: str = "") -> Dict[str, Any]:
    """Read-only matrix entries. Peer URL templates are intentionally not
    exposed here; callers receive routing policy and corridor metadata only."""
    matrix = get_matrix()
    wanted = region.upper()
    banks = []
    for bank in matrix.banks.values():
        bank_region = str(bank.get("region") or "").upper()
        if wanted and bank_region != wanted:
            continue
        banks.append(
            {
                "bankKey": bank.get("bankKey"),
                "bankName": bank.get("bankName"),
                "bic": bank.get("bic"),
                "slug": bank.get("slug"),
                "region": bank_region,
                "handoffState": bank.get("handoffState", "active"),
                "corridors": bank.get("corridors", []),
            }
        )
    return {
        **matrix.summary(),
        "count": len(banks),
        "banks": banks,
        "regionCoverage": [
            {
                "region": key,
                "handoffHub": value.get("handoffHub"),
                "corridorPriorities": value.get("corridorPriorities", []),
                "complianceScreening": value.get("complianceScreening"),
            }
            for key, value in sorted(matrix.regions.items())
        ],
    }


@app.get("/api/v1/mesh/handoff-matrix/{bic}")
def handoff_matrix_lookup(bic: str, slug: str = "") -> JSONResponse:
    """Resolve a bank route without dispatching an envelope."""
    try:
        resolution = _resolve_peer(bic, slug)
    except HandoffRejected as exc:
        return JSONResponse(
            {"resolved": False, "error": exc.code, "message": str(exc)}, 409
        )
    except HandoffMatrixError as exc:
        return JSONResponse(
            {"resolved": False, "error": "HANDOFF_MATRIX_INVALID", "message": str(exc)},
            503,
        )
    return JSONResponse({"resolved": True, **resolution.public_dict()}, 200)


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
        resolution = _resolve_peer(target_bic, target_slug)
        urls = list(resolution.urls)
    except HandoffRejected as exc:
        _state.relays_failed += 1
        _state.last_error = str(exc)
        return JSONResponse({"relayed": False, "error": exc.code, "message": str(exc)}, 409)
    except (HandoffMatrixError, RuntimeError) as exc:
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
                    "handoff": resolution.public_dict(),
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
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
