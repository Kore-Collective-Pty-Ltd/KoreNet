"""FastAPI application for Settlement & Payment Risk Intelligence (Omega 30 #40).

SHADOW-MODE / read-only / propose-only. Ingests a settlement snapshot (pending
obligations / FX legs), supplied in the body or pulled from the settlement API,
and returns LICK-signed intelligence: Herstatt (principal) risk measurement,
CLS-eligibility gap detection, failed-trade forecasting, and PROPOSE-ONLY
route-to-CLS / mitigate-Herstatt / escalate-fail-risk / chase-confirmation
runbooks. Posts nothing, moves no money.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import RiskEngine
from .events import EventPublisher
from .models import Obligation, RiskSnapshot
from .persistence import get_store
from .risk import score_obligations
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega30.setrisk.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = RiskEngine(settings, _signer)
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
    title="KoreNet Omega 30 — Settlement & Payment Risk Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only settlement-risk intelligence: "
        "Herstatt (principal) risk, CLS-eligibility gaps, failed-trade forecast, "
        "and PROPOSE-ONLY route-to-CLS / mitigate-Herstatt / escalate / chase "
        "runbooks. Posts nothing."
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
    obligations: List[Obligation] = Field(default_factory=list)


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


@app.post("/api/v1/settlement-risk/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = RiskSnapshot(obligations=body.obligations)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "setrisk.report",
        cid,
        {
            "obligationCount": report.obligation_count,
            "allClear": report.all_clear,
            "herstattCount": report.herstatt_count,
            "clsGapCount": report.cls_gap_count,
            "atRiskCount": report.at_risk_count,
            "criticalCount": report.critical_count,
            "totalHerstattExposure": report.total_herstatt_exposure,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/settlement-risk/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "setrisk.report",
        cid,
        {"obligationCount": report.obligation_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/settlement-risk/obligations")
async def obligations(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = score_obligations(body.obligations, settings)
    payload = {
        "correlationId": cid,
        "obligations": [o.model_dump(mode="json", by_alias=True) for o in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
