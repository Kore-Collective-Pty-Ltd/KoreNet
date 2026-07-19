"""FastAPI application for Counterparty & Credit Risk Intelligence (Omega 30 #36).

Read-only / propose-only. Ingests an exposure snapshot (counterparties with
exposure, limit, rating), supplied in the body or pulled from the metrics API,
and returns LICK-signed intelligence: per-counterparty credit-risk status,
portfolio concentration (HHI / single-name / top-N), and PROPOSE-ONLY
reduce-exposure / review-limit / review-downgrade / diversify runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import CounterpartyEngine
from .events import EventPublisher
from .exposure import analyze_concentration, assess_portfolio
from .models import Counterparty, ExposureSnapshot
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega30.cpty.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = CounterpartyEngine(settings, _signer)
_upstream = UpstreamClient(settings)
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
    title="KoreNet Omega 30 — Counterparty & Credit Risk Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only counterparty/credit-risk intelligence: limit "
        "utilisation, rating-downgrade signals, portfolio concentration (HHI / "
        "single-name / top-N), and exposure/limit/diversification proposals."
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
    counterparties: List[Counterparty] = Field(default_factory=list)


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


@app.exception_handler(UpstreamError)
async def _upstream_handler(request: Request, exc: UpstreamError):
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


@app.post("/api/v1/counterparty/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = ExposureSnapshot(counterparties=body.counterparties)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "cpty.report",
        cid,
        {
            "counterpartyCount": report.counterparty_count,
            "alertCount": report.alert_count,
            "monitorCount": report.monitor_count,
            "clear": report.clear,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/counterparty/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "cpty.report",
        cid,
        {"counterpartyCount": report.counterparty_count, "source": "upstream"},
        severity="LOW" if report.clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/counterparty/concentration")
async def concentration(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    metric = analyze_concentration(body.counterparties, settings)
    payload = {
        "correlationId": cid,
        "concentration": metric.model_dump(mode="json", by_alias=True),
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/counterparty/assess")
async def assess(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    risks, _metric = assess_portfolio(body.counterparties, settings)
    payload = {
        "correlationId": cid,
        "counterparties": [r.model_dump(mode="json", by_alias=True) for r in risks],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
