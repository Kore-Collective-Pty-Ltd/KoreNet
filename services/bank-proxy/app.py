"""Bank proxy — the black-box absorption layer for external bank/rail integrations.

Architecture (owner doctrine): anyone with rails or a tenant exposes one of their
APIs to us; the integration is absorbed into this black box and exposed internally
as a uniform endpoint. Bank integrations under universal settlement and ISO 20022
work the same way. The Euroclear and SwiftNet integrations are the proving cases.

DOCTRINE — provenance-preserving, fail-closed, never a simulator:

  * An endpoint with nothing behind it says so. Absorbed integrations that have
    no live adapter return 503 CHANNEL_NOT_PROVISIONED naming exactly what is
    missing. This service NEVER synthesizes a bank response. A refusal is always
    structurally distinguishable from a bank attestation.

  * Everything that passes through carries its origin: which bank, which channel,
    which credential id, which adapter produced it. Responses are stamped
    provenance=EXTERNAL_ATTESTED only when a real adapter round-trip produced
    them; anything generated inside KoreNet is INTERNAL_OBSERVATION at best.

  * Inbound authentication is byte-exact: HMAC-SHA256 over the raw request body
    exactly as received — no re-serialisation, no canonicalisation — keyed with
    per-desk secrets projected from Key Vault (never inline). Same discipline as
    the inward-confirmation-ingestor, per owner directive.

  * It does not decide anything. Money-movement authorisation stays with the
    gated runbook executor. The proxy only carries already-authorised traffic.

Secrets are projected from Azure Key Vault (never inline).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, Header, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from adapters import AdapterRegistry  # noqa: E402

VERSION = "1.1.0"
SERVICE = "bank-proxy"

app = FastAPI(title=SERVICE, version=VERSION)
registry = AdapterRegistry()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def verify_signature(secret: str, body: bytes, presented: str) -> bool:
    """Byte-exact HMAC verification — ingestor discipline. Constant-time."""
    if not secret or not presented:
        return False
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, presented)


def desk_secret(desk_id: str) -> str:
    """Per-desk signing secret, projected from Key Vault via env. Never inline."""
    return os.environ.get(f"PROXY_DESK_SECRET_{desk_id.upper().replace('-', '_')}", "")


def refusal(reason: str, unmet: list, correlation_id: str, status: int = 503) -> JSONResponse:
    """A refusal is always structurally distinguishable from a bank response."""
    return JSONResponse(
        status_code=status,
        content={
            "outcome": "REFUSED",
            "reason": reason,
            "unmetRequirements": unmet,
            "provenance": "INTERNAL_OBSERVATION",
            "fabricated": False,
            "correlationId": correlation_id,
            "service": SERVICE,
            "at": _utcnow(),
        },
    )


@app.get("/health")
async def health() -> Dict[str, Any]:
    """Liveness — this node's configuration only, never any bank's reachability."""
    return {
        "service": SERVICE,
        "version": VERSION,
        "adaptersRegistered": registry.registered_channels(),
        "at": _utcnow(),
    }


@app.get("/readyz")
async def readyz() -> JSONResponse:
    """Degraded-but-up posture: missing channels never take the module offline."""
    return JSONResponse(
        status_code=200,
        content={
            "status": "degraded",
            "service": SERVICE,
            "note": "readiness is per-channel; query /channels/{bic} for a specific integration",
            "at": _utcnow(),
        },
    )


@app.get("/channels/{bic}")
async def channel_status(bic: str) -> Dict[str, Any]:
    """Honest per-channel status. Never claims connectivity that was not verified."""
    adapter = registry.resolve(bic)
    if adapter is None:
        return {
            "bic": bic.upper(),
            "status": "CHANNEL_NOT_PROVISIONED",
            "provenance": "INTERNAL_OBSERVATION",
            "detail": "no adapter registered for this institution",
            "at": _utcnow(),
        }
    return adapter.status()


@app.post("/v1/submit/{bic}")
async def submit(
    bic: str,
    request: Request,
    x_kore_signature: Optional[str] = Header(default=None),
    x_desk_id: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Carry an already-authorised instruction toward the institution's channel.

    Fails closed at every boundary: unauthenticated desk traffic, unknown
    institution, unprovisioned channel — all refuse loudly and honestly.
    """
    correlation_id = x_correlation_id or str(uuid.uuid4())
    body = await request.body()  # byte-exact — verified as received, never reserialised

    if not x_desk_id:
        return refusal("desk identity header absent", ["X-Desk-Id"], correlation_id, 401)

    secret = desk_secret(x_desk_id)
    if not secret:
        return refusal(
            "desk not enrolled with proxy",
            [f"PROXY_DESK_SECRET_{x_desk_id.upper().replace('-', '_')} projected from Key Vault"],
            correlation_id,
            401,
        )

    if not verify_signature(secret, body, x_kore_signature or ""):
        return refusal(
            "signature verification failed — byte-exact HMAC-SHA256 over raw payload",
            ["valid X-Kore-Signature over exact request bytes"],
            correlation_id,
            401,
        )

    adapter = registry.resolve(bic)
    if adapter is None:
        return refusal(
            "no adapter registered for institution",
            [f"adapter for {bic.upper()} — provisioned channel credentials from the institution or its sponsor"],
            correlation_id,
        )

    try:
        payload = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return refusal("malformed payload", ["valid JSON body"], correlation_id, 400)

    result = await adapter.submit(payload, correlation_id)
    # Whatever the adapter returns, stamp the envelope with provenance.
    result.setdefault("correlationId", correlation_id)
    result.setdefault("at", _utcnow())
    result["deskId"] = x_desk_id
    result["bic"] = bic.upper()
    status_code = 200 if result.get("outcome") == "CARRIED" else 503
    return JSONResponse(status_code=status_code, content=result)


@app.post("/v1/evidence/{bic}")
async def ingest_evidence(
    bic: str,
    request: Request,
    x_kore_signature: Optional[str] = Header(default=None),
    x_desk_id: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Ingest externally-sourced evidence (statements, exports, receipts).

    Evidence is recorded with its declared origin. The proxy never upgrades
    provenance: a statement file exported by the account holder is exactly
    that — no more, no less. Downstream adjudication decides what it proves.
    """
    correlation_id = x_correlation_id or str(uuid.uuid4())
    body = await request.body()

    if not x_desk_id:
        return refusal("desk identity header absent", ["X-Desk-Id"], correlation_id, 401)

    secret = desk_secret(x_desk_id)
    if not secret or not verify_signature(secret, body, x_kore_signature or ""):
        return refusal(
            "authentication failed",
            ["enrolled desk identity", "valid byte-exact signature"],
            correlation_id,
            401,
        )

    adapter = registry.resolve(bic)
    if adapter is None:
        return refusal(
            "no adapter registered for institution",
            [f"adapter for {bic.upper()}"],
            correlation_id,
        )

    try:
        payload = json.loads(body) if body else {}
    except json.JSONDecodeError:
        return refusal("malformed payload", ["valid JSON body"], correlation_id, 400)

    result = await adapter.ingest_evidence(payload, correlation_id)
    result.setdefault("correlationId", correlation_id)
    result.setdefault("at", _utcnow())
    return JSONResponse(status_code=200, content=result)
