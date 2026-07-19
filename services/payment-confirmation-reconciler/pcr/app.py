"""FastAPI surface for the Payment Confirmation Reconciler.

Endpoints
---------
GET  /health, /readyz                             liveness / readiness
POST /api/v1/confirmations/reconcile              run one reconciliation sweep
POST /api/v1/confirmations/reconcile/historical   batch-classify a list of UETRs
GET  /api/v1/confirmations/status/{uetr}          internal per-UETR status lookup
POST /api/v1/confirmations/request                BANK-FACING webhook (HMAC-signed):
                                                  requestType = confirmation | credit_line | m1_tokens

An identical bank-facing request path is also served by the Service Bus consumer
(pcr.consumer) on the confirmation-request topic. Both are authenticated / fail-closed
and return only REAL captured evidence / backend records — never a fabricated bank
reference, never activating a credit line, never minting M1 tokens.
"""

from __future__ import annotations

import contextlib
import logging
from typing import AsyncIterator, List, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import __version__
from .config import Settings, load_settings
from .consumer import ConfirmationRequestConsumer
from .events import emit_error, emit_event
from .loop import ReconcileLoop
from .models import ConfirmationStatus, RequestType
from .reconciler import resolve_confirmation_request
from .security import verify_webhook_signature
from .service import handle_request, run_reconcile_cycle
from .sources import DefaultSources

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("pcr.app")

_settings: Settings = load_settings()
_sources = DefaultSources(_settings)
_consumer = ConfirmationRequestConsumer(_sources, _settings)
_loop = ReconcileLoop(_sources, _settings)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    _consumer.start()
    _loop.start()
    try:
        yield
    finally:
        await _consumer.stop()
        await _loop.stop()


app = FastAPI(
    title="Payment Confirmation Reconciler",
    version=__version__,
    lifespan=lifespan,
)


def get_settings() -> Settings:
    return _settings


def _cid(provided: Optional[str]) -> str:
    return (provided or "").strip() or str(uuid4())


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #
@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse(
        {
            "status": "healthy",
            "service": "payment-confirmation-reconciler",
            "version": __version__,
            "mode": _settings.mode,
            "consumerEnabled": _consumer.enabled,
            "loopEnabled": _loop.enabled,
        }
    )


@app.get("/readyz")
async def readyz() -> JSONResponse:
    return JSONResponse({"ready": True})


# --------------------------------------------------------------------------- #
# Reconciliation
# --------------------------------------------------------------------------- #
class ReconcileRequest(BaseModel):
    correlationId: Optional[str] = None


@app.post("/api/v1/confirmations/reconcile")
async def run_reconcile(
    body: ReconcileRequest, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    cid = _cid(body.correlationId)
    result = await run_reconcile_cycle(
        sources=_sources, settings=settings, correlation_id=cid
    )
    return JSONResponse(
        {"correlationId": cid, "mode": settings.mode, **result.to_dict()}
    )


class HistoricalRequest(BaseModel):
    uetrs: List[str] = Field(default_factory=list)
    correlationId: Optional[str] = None


@app.post("/api/v1/confirmations/reconcile/historical")
async def reconcile_historical(
    body: HistoricalRequest, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    """Batch-classify historical payments by UETR. Honest / fail-closed.

    For each UETR we return the real captured status (CONFIRMED only with evidence;
    otherwise PENDING / UNCONFIRMED / NOT_FOUND). Nothing is fabricated. This is the
    entrypoint for backfilling confirmation state over a set of past payments.
    """
    cid = _cid(body.correlationId)
    if not body.uetrs:
        raise HTTPException(status_code=400, detail="uetrs must be a non-empty list")
    outcomes = []
    counts = {s.value: 0 for s in ConfirmationStatus}
    for uetr in body.uetrs[: settings.max_batch]:
        outcome = resolve_confirmation_request(
            uetr.strip(), _sources, settings, correlation_id=cid
        )
        counts[outcome.status.value] += 1
        outcomes.append(outcome.to_dict())
        if outcome.status == ConfirmationStatus.UNCONFIRMED:
            emit_error(
                settings,
                code="HISTORICAL_CONFIRMATION_MISSING",
                message=f"Historical UETR {uetr} has no captured bank confirmation.",
                correlation_id=cid,
                category="settlement",
            )
    emit_event(
        settings,
        event_type="HistoricalReconcileCompleted",
        correlation_id=cid,
        payload={"requested": len(body.uetrs), "counts": counts},
    )
    return JSONResponse(
        {
            "correlationId": cid,
            "requested": len(body.uetrs),
            "processed": len(outcomes),
            "counts": counts,
            "outcomes": outcomes,
        }
    )


@app.get("/api/v1/confirmations/status/{uetr}")
async def confirmation_status(
    uetr: str, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    cid = str(uuid4())
    outcome = resolve_confirmation_request(
        uetr.strip(), _sources, settings, correlation_id=cid
    )
    return JSONResponse(outcome.to_dict())


# --------------------------------------------------------------------------- #
# Bank-facing request webhook (HMAC-signed, fail-closed)
# --------------------------------------------------------------------------- #
class BankRequest(BaseModel):
    requestType: str = Field(default=RequestType.CONFIRMATION.value)
    uetr: str
    requestingBic: Optional[str] = None
    reference: Optional[str] = None
    correlationId: Optional[str] = None


async def _authenticate(request: Request, settings: Settings) -> bytes:
    """Verify the HMAC signature over the raw body. Fail-closed."""
    raw = await request.body()
    if not settings.webhook_auth_enforce:
        return raw
    provided = request.headers.get("X-Kore-Signature")
    if not verify_webhook_signature(
        raw_body=raw, provided_signature=provided, secret=settings.webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Invalid or missing X-Kore-Signature (HMAC-SHA256). The confirmation "
                "request channel is authenticated and fails closed."
            ),
        )
    return raw


@app.post("/api/v1/confirmations/request")
async def bank_request(
    request: Request, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    await _authenticate(request, settings)
    try:
        payload = await request.json()
        body = BankRequest(**payload)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid request body: {exc}")

    cid = _cid(body.correlationId)
    uetr = body.uetr.strip()
    try:
        req_type = RequestType(body.requestType.strip().lower())
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                f"unknown requestType '{body.requestType}'. "
                f"Valid: {[t.value for t in RequestType]}"
            ),
        )

    emit_event(
        settings,
        event_type="BankConfirmationRequestReceived",
        correlation_id=cid,
        payload={
            "requestType": req_type.value,
            "uetr": uetr,
            "requestingBic": body.requestingBic,
        },
    )

    outcome = await handle_request(
        request_type=req_type,
        uetr=uetr,
        requesting_bic=body.requestingBic,
        correlation_id=cid,
        sources=_sources,
        settings=settings,
    )
    return JSONResponse(outcome.to_dict())
