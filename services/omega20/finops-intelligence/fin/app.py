"""FastAPI application for Platform FinOps Intelligence (Omega 20 #11).

Read-only / propose-only. Ingests a cost/usage snapshot (supplied in the body,
or pulled from the cost API) and returns LICK-signed FinOps intelligence:
rightsizing, idle resources, cost anomalies, budget forecasts, commitment gaps,
and PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .costs import analyze_commitments, detect_anomalies, forecast_budgets
from .engine import FinOpsEngine
from .events import EventPublisher
from .models import Budget, Commitment, CostRecord, FinOpsSnapshot, ResourceUsage
from .persistence import get_store
from .rightsizing import analyze_rightsizing
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.fin.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = FinOpsEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Platform FinOps Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only cloud-cost intelligence: rightsizing, idle "
        "detection, cost anomalies, budget forecasting, commitment-coverage gaps."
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
    resources: List[ResourceUsage] = Field(default_factory=list)
    costs: List[CostRecord] = Field(default_factory=list)
    budgets: List[Budget] = Field(default_factory=list)
    commitments: List[Commitment] = Field(default_factory=list)


class ResourcesBody(BaseModel):
    resources: List[ResourceUsage] = Field(default_factory=list)


class CostsBody(BaseModel):
    costs: List[CostRecord] = Field(default_factory=list)


class BudgetsBody(BaseModel):
    budgets: List[Budget] = Field(default_factory=list)


class CommitmentsBody(BaseModel):
    commitments: List[Commitment] = Field(default_factory=list)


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


@app.post("/api/v1/finops/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = FinOpsSnapshot(
        resources=body.resources,
        costs=body.costs,
        budgets=body.budgets,
        commitments=body.commitments,
    )
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "fin.finops.report",
        cid,
        {
            "totalMonthlyCost": str(report.total_monthly_cost),
            "potentialMonthlySavings": str(report.potential_monthly_savings),
            "proposalCount": len(report.proposals),
        },
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/finops/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "fin.finops.report",
        cid,
        {"totalMonthlyCost": str(report.total_monthly_cost), "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/finops/rightsizing")
async def rightsizing(
    body: ResourcesBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    recs, idle = analyze_rightsizing(body.resources, settings)
    payload = {
        "correlationId": cid,
        "rightsizing": [r.model_dump(mode="json", by_alias=True) for r in recs],
        "idleResources": [i.model_dump(mode="json", by_alias=True) for i in idle],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/finops/anomalies")
async def anomalies(
    body: CostsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = detect_anomalies(body.costs, settings)
    payload = {
        "correlationId": cid,
        "anomalies": [a.model_dump(mode="json", by_alias=True) for a in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/finops/budgets")
async def budgets(
    body: BudgetsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = forecast_budgets(body.budgets)
    payload = {
        "correlationId": cid,
        "budgets": [b.model_dump(mode="json", by_alias=True) for b in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/finops/commitments")
async def commitments(
    body: CommitmentsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = analyze_commitments(body.commitments, settings)
    payload = {
        "correlationId": cid,
        "commitmentGaps": [g.model_dump(mode="json", by_alias=True) for g in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
