"""
KoreNet Rails Exec — narrow SWIFT/RTGS/PASA dispatch surface for the
nostro-clearance workers.

Why this exists: the platform monolith (korenet-infrastructure-fastapi, ~9.7k
routes) never imported rails_router.py, so POST /api/v1/rails/{rtgs,pasa,swift}
was dead code and every SWIFT resend from nostro-stuck-retry 500'd upstream.
This service exposes ONLY the rails router — the real RailDispatcher path —
behind inbound LICK HMAC verification, so the blast radius of bringing the
exec surface online is one small pod, not a platform re-rollout.

Auth: x-lick-sig / x-lick-ts on every /api/v1 request (same contract as
AuthMiddleware._validate_lick_signature: HMAC-SHA256 over
canonical_json(body) + "\n" + epoch_seconds, ±300s skew). GET /healthz is open.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request

from korenet_infrastructure.api.rails_router import rails_router, swift_pacs_router
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("rails-exec")

_LICK_MAX_SKEW_SECONDS = 300
_LICK_KEY_RAW = os.environ.get("LICK_HMAC_KEY", "").strip()


def _lick_key_bytes() -> bytes:
    """Base64-decode when valid, else UTF-8 — matches the workers'
    korenet_observability._lick_key_bytes and the platform AuthMiddleware."""
    if not _LICK_KEY_RAW:
        return b""
    import base64

    try:
        return base64.b64decode(_LICK_KEY_RAW, validate=True)
    except Exception:
        return _LICK_KEY_RAW.encode("utf-8")


def _canonical(body_bytes: bytes) -> str:
    if not body_bytes:
        return ""
    try:
        return json.dumps(
            json.loads(body_bytes), separators=(",", ":"), ensure_ascii=False, default=str
        )
    except (json.JSONDecodeError, TypeError):
        return body_bytes.decode("utf-8", errors="replace").strip()


async def verify_lick(request: Request) -> None:
    key = _lick_key_bytes()
    if not key:
        raise HTTPException(status_code=503, detail="LICK key not configured — fail closed")
    body = await request.body()
    sig = request.headers.get("x-lick-sig", "")
    ts = request.headers.get("x-lick-ts", "")
    if not sig or not ts:
        raise HTTPException(status_code=401, detail="missing x-lick-sig/x-lick-ts")
    try:
        if abs(int(time.time()) - int(ts)) > _LICK_MAX_SKEW_SECONDS:
            raise HTTPException(status_code=401, detail="LICK timestamp outside skew window")
    except ValueError:
        raise HTTPException(status_code=401, detail="invalid x-lick-ts")
    expected = hmac.new(
        key, f"{_canonical(body)}\n{ts}".encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(status_code=401, detail="invalid LICK signature")


@asynccontextmanager
async def lifespan(app: FastAPI):
    dispatcher = RailDispatcher()
    try:
        dispatcher.initialize()
        app.state.rail_dispatcher = dispatcher
        logger.info(
            "RailDispatcher initialized: %s",
            getattr(dispatcher, "_initialized", "unknown"),
        )
    except Exception as exc:  # connectors degrade per-bank; a total init failure still serves 503s
        logger.error("RailDispatcher init failed (fail-closed, routes return 503): %s", exc)
        app.state.rail_dispatcher = None
    yield


app = FastAPI(title="KoreNet Rails Exec", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    dispatcher = getattr(app.state, "rail_dispatcher", None)
    return {
        "status": "ok",
        "dispatcher_initialized": bool(getattr(dispatcher, "_initialized", False)),
    }


app.include_router(rails_router, dependencies=[Depends(verify_lick)])
app.include_router(swift_pacs_router, dependencies=[Depends(verify_lick)])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
