"""FastAPI application for Regulatory Reporting Intelligence (Omega 30 #35).

SHADOW-MODE / read-only / propose-only. Ingests a reporting snapshot
(obligations + their filing windows), supplied in the body or pulled from the
metrics API, and returns LICK-signed intelligence: per-obligation report
completeness & timeliness scoring across Basel III/IV, CRS, FATCA, MiFIR and
generic regimes, plus PROPOSE-ONLY filing-draft / completeness-review /
late-submission / coverage-gap runbooks. Files nothing, submits nothing.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .completeness import assess_obligations, coverage_report
from .config import get_settings
from .engine import RegEngine
from .events import EventPublisher
from .frameworks import build_calendar
from .models import Obligation, ReportingSnapshot
from .persistence import get_store
from .runbooks import build_proposals
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .submissions import SubmissionsClient, SubmissionsError
from .telemetry import configure_telemetry, instrument_fastapi

_LOG = logging.getLogger("omega30.reg.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = RegEngine(settings, _signer)
_upstream = SubmissionsClient(settings)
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
    title="KoreNet Omega 30 — Regulatory Reporting Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only regulatory-reporting intelligence: "
        "report-completeness and timeliness detection (completeness-shortfall, "
        "coverage-gap, late-submission, submission-gap) across Basel III/IV, CRS, "
        "FATCA, MiFIR and generic regimes, obligation scoring, and PROPOSE-ONLY "
        "filing/completeness/late-submission/coverage-gap runbooks. Files "
        "nothing, submits nothing."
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


@app.exception_handler(SubmissionsError)
async def _submissions_handler(request: Request, exc: SubmissionsError):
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


@app.post("/api/v1/reg/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = ReportingSnapshot(obligations=body.obligations)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "reg.report",
        cid,
        {
            "obligationCount": report.obligation_count,
            "clear": report.clear,
            "alertCount": report.alert_count,
            "monitorCount": report.monitor_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/reg/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "reg.report",
        cid,
        {"obligationCount": report.obligation_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/reg/obligations")
async def obligations(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_obligations(body.obligations, settings)
    payload = {
        "correlationId": cid,
        "obligations": [o.model_dump(mode="json", by_alias=True) for o in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/reg/calendar")
async def calendar(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    return {
        "correlationId": cid,
        "calendar": build_calendar(body.obligations),
    }


@app.post("/api/v1/reg/coverage")
async def coverage(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    return {
        "correlationId": cid,
        "coverage": coverage_report(body.obligations),
    }


@app.post("/api/v1/reg/propose")
async def propose(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_obligations(body.obligations, settings)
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
