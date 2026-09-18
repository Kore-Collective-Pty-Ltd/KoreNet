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
from .service import handle_request, request_historical_pacs028, run_reconcile_cycle
from .sources import DefaultSources
from .transmit import TransmitNotConfirmed, TransmitUnavailable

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


def _readiness_issues(settings: Settings) -> List[str]:
    issues: List[str] = []
    if settings.mode not in {"observe", "active"}:
        issues.append("PCR_MODE must be observe or active")
    if not settings.teams_webhook_url:
        issues.append("TEAMS_WEBHOOK_URL is required for operational error alerting")
    if settings.consumer_enabled and not settings.service_bus_fqdn:
        issues.append("PCR_CONSUMER_ENABLED requires SERVICE_BUS_NAMESPACE_FQDN")
    if settings.is_active:
        if not settings.transmit_configured:
            issues.append("ACTIVE mode requires SWIFT_GATEWAY_URL")
        if settings.sender_bic_is_banned:
            issues.append("KORE_SENDER_BIC is a retired/fabricated BIC")
        if not settings.lick_key:
            issues.append("ACTIVE mode requires PCR_LICK_KEY")
        if settings.ack_message_format not in {"mt199", "pacs028", "auto"}:
            issues.append("PCR_ACK_MESSAGE_FORMAT must be mt199, pacs028, or auto")
        if settings.loop_enabled and not (
            settings.pending_source_url or settings.pg_connection_string
        ):
            issues.append(
                "ACTIVE reconcile loop requires PENDING_SOURCE_URL or a PostgreSQL connection"
            )
    return issues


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
    issues = _readiness_issues(_settings)
    return JSONResponse(
        {"ready": not issues, "issues": issues},
        status_code=200 if not issues else 503,
    )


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


class HistoricalNudgeRequest(BaseModel):
    bankBics: List[str] = Field(default_factory=list)
    maxBatch: int = Field(default=50, ge=1, le=500)
    execute: bool = False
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


@app.post("/api/v1/confirmations/nudge/historical")
async def nudge_historical(
    body: HistoricalNudgeRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    raw_body = await request.body()
    if settings.webhook_auth_enforce and not verify_webhook_signature(
        raw_body=raw_body,
        provided_signature=request.headers.get("X-Kore-Signature"),
        secret=settings.webhook_secret,
    ):
        raise HTTPException(status_code=401, detail="invalid webhook signature")
    if not body.execute:
        raise HTTPException(status_code=400, detail="execute=true is required")
    if not body.bankBics:
        raise HTTPException(status_code=400, detail="bankBics must be non-empty")
    cid = _cid(body.correlationId or request.headers.get("X-Correlation-ID"))
    try:
        result = await request_historical_pacs028(
            bank_bics=body.bankBics,
            max_batch=body.maxBatch,
            correlation_id=cid,
            sources=_sources,
            settings=settings,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (TransmitUnavailable, TransmitNotConfirmed) as exc:
        emit_error(
            settings,
            code="HISTORICAL_PACS028_FAILED",
            message=str(exc),
            correlation_id=cid,
            category="payment",
        )
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    emit_event(
        settings,
        event_type="HistoricalPacs028BatchCompleted",
        correlation_id=cid,
        payload={key: value for key, value in result.items() if key != "receipts"},
    )
    return JSONResponse({"correlationId": cid, **result})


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


async def _authenticate(
    request: Request,
    settings: Settings,
    *,
    correlation_id: str,
    causation_id: str,
) -> bytes:
    """Verify the HMAC signature over the raw body. Fail-closed."""
    raw = await request.body()
    if not settings.webhook_auth_enforce:
        return raw
    provided = request.headers.get("X-Kore-Signature")
    if not verify_webhook_signature(
        raw_body=raw, provided_signature=provided, secret=settings.webhook_secret
    ):
        emit_error(
            settings,
            code="WEBHOOK_AUTHENTICATION_FAILED",
            message="Invalid or missing X-Kore-Signature",
            correlation_id=correlation_id,
            causation_id=causation_id,
            severity="HIGH",
        )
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
    header_correlation_id = _cid(request.headers.get("X-Correlation-ID"))
    causation_id = (
        request.headers.get("X-Causation-ID") or ""
    ).strip() or header_correlation_id
    await _authenticate(
        request,
        settings,
        correlation_id=header_correlation_id,
        causation_id=causation_id,
    )
    try:
        payload = await request.json()
        body = BankRequest(**payload)
    except HTTPException:
        raise
    except Exception as exc:
        emit_error(
            settings,
            code="WEBHOOK_MALFORMED_PAYLOAD",
            message=f"invalid confirmation request body: {exc}",
            correlation_id=header_correlation_id,
            causation_id=causation_id,
        )
        raise HTTPException(status_code=400, detail=f"invalid request body: {exc}")

    cid = _cid(body.correlationId or header_correlation_id)
    uetr = body.uetr.strip()
    if not uetr:
        emit_error(
            settings,
            code="WEBHOOK_MISSING_UETR",
            message="confirmation request is missing required uetr",
            correlation_id=cid,
            causation_id=causation_id,
        )
        raise HTTPException(status_code=400, detail="uetr is required")
    try:
        req_type = RequestType(body.requestType.strip().lower())
    except ValueError:
        emit_error(
            settings,
            code="WEBHOOK_UNKNOWN_REQUEST_TYPE",
            message=f"unknown confirmation request type: {body.requestType}",
            correlation_id=cid,
            causation_id=causation_id,
        )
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
