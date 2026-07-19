"""FastAPI application for Liquidity Risk Intelligence (Omega 30 #34).

SHADOW-MODE / read-only / propose-only. Ingests a liquidity snapshot (currency
buckets + their intraday flow windows), supplied in the body or pulled from the
metrics API, and returns LICK-signed intelligence: per-bucket LCR/NSFR proxy
ratios, buffer-breach forecasts and intraday throughput timelines, plus
PROPOSE-ONLY prefunding / buffer-review / intraday-smoothing / funding-gap
runbooks. Moves no funds, reserves no liquidity, executes no transfer.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .buffer import assess_buckets, funding_report
from .config import get_settings
from .engine import LiqEngine
from .events import EventPublisher
from .intraday import build_timeline
from .models import CurrencyBucket, LiquiditySnapshot
from .persistence import get_store
from .positions import PositionsClient, PositionsError
from .ratios import ratios_report
from .runbooks import build_proposals
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi

_LOG = logging.getLogger("omega30.liq.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = LiqEngine(settings, _signer)
_upstream = PositionsClient(settings)
_store = get_store(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(settings)
    try:
        await _store.start()
    except Exception as exc:  # pragma: no cover
        _LOG.warning("persistence unavailable: %s", exc)
    yield
    try:
        await _store.stop()
    finally:
        _publisher.close()


app = FastAPI(
    title="KoreNet Omega 30 — Liquidity Risk Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only liquidity-risk intelligence: "
        "intraday liquidity, LCR/NSFR proxy ratios and buffer-breach detection "
        "(lcr-breach, nsfr-breach, buffer-breach, funding-gap) per currency "
        "bucket, bucket scoring, and PROPOSE-ONLY prefunding / buffer-review / "
        "intraday-smoothing / funding-gap runbooks. Moves no funds, reserves no "
        "liquidity, executes no transfer."
    ),
    lifespan=lifespan,
)
instrument_fastapi(app)


def _correlation_id(header_value: Optional[str]) -> str:
    return header_value or new_correlation_id()


async def require_auth(authorization: Optional[str] = Header(default=None)) -> dict:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _verifier.verify(token)


class SnapshotBody(BaseModel):
    buckets: List[CurrencyBucket] = Field(default_factory=list)


@app.exception_handler(SecurityError)
async def _security_handler(request: Request, exc: SecurityError):
    cid = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(cid, exc.code, exc.message, severity="HIGH")
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": cid,
        },
    )


@app.exception_handler(PositionsError)
async def _positions_handler(request: Request, exc: PositionsError):
    cid = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(cid, exc.code, exc.message, severity="MEDIUM")
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": cid,
        },
    )


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.version,
    }


@app.get("/readyz")
async def readyz():
    return {
        "status": "ready",
        "lickSigning": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


@app.post("/api/v1/liq/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = LiquiditySnapshot(buckets=body.buckets)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "liq.report",
        cid,
        {
            "bucketCount": report.bucket_count,
            "clear": report.clear,
            "alertCount": report.alert_count,
            "monitorCount": report.monitor_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/liq/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "liq.report",
        cid,
        {"bucketCount": report.bucket_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/liq/buckets")
async def buckets(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_buckets(body.buckets, settings)
    payload = {
        "correlationId": cid,
        "buckets": [b.model_dump(mode="json", by_alias=True) for b in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/liq/timeline")
async def timeline(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    return {
        "correlationId": cid,
        "timeline": build_timeline(body.buckets),
    }


@app.post("/api/v1/liq/ratios")
async def ratios(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    return {
        "correlationId": cid,
        "ratios": ratios_report(body.buckets, settings.lcr_floor, settings.nsfr_floor),
        "funding": funding_report(body.buckets, settings),
    }


@app.post("/api/v1/liq/propose")
async def propose(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_buckets(body.buckets, settings)
    proposals = build_proposals(result, cid)
    return {
        "correlationId": cid,
        "proposals": [p.model_dump(mode="json", by_alias=True) for p in proposals],
    }


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
