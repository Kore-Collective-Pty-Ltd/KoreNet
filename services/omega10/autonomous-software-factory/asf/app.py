"""FastAPI application for the Autonomous Software Factory (Omega 10 #10).

Read-only / propose-only. Ingests a delivery snapshot (either supplied in the
request body for offline analysis, or pulled from the delivery API) and returns
LICK-signed delivery intelligence: pipeline health, flaky tests, PR risk, DORA
metrics, deployment readiness, and PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .dora import compute_dora
from .engine import FactoryEngine
from .events import EventPublisher
from .flaky import detect_flaky
from .models import (
    DeliverySnapshot,
    Deployment,
    PullRequest,
    TestResult,
    WorkflowRun,
)
from .persistence import get_store
from .pipeline import score_pipelines
from .risk import score_prs
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega10.asf.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = FactoryEngine(settings, _signer)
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
    title="KoreNet Omega 10 — Autonomous Software Factory",
    version=settings.version,
    description=(
        "Read-only, propose-only software-delivery intelligence: pipeline "
        "health, flaky-test detection, PR risk, DORA metrics, and deployment "
        "readiness."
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


# --------------------------------------------------------------------------
# Request bodies
# --------------------------------------------------------------------------
class SnapshotBody(BaseModel):
    workflow_runs: List[WorkflowRun] = Field(default_factory=list, alias="workflowRuns")
    pull_requests: List[PullRequest] = Field(default_factory=list, alias="pullRequests")
    test_results: List[TestResult] = Field(default_factory=list, alias="testResults")
    deployments: List[Deployment] = Field(default_factory=list)
    window_days: float = Field(default=7.0, alias="windowDays")
    environments: Optional[List[str]] = None

    model_config = {"populate_by_name": True}


class PipelineBody(BaseModel):
    workflow_runs: List[WorkflowRun] = Field(default_factory=list, alias="workflowRuns")
    model_config = {"populate_by_name": True}


class FlakyBody(BaseModel):
    test_results: List[TestResult] = Field(default_factory=list, alias="testResults")
    model_config = {"populate_by_name": True}


class RiskBody(BaseModel):
    pull_requests: List[PullRequest] = Field(default_factory=list, alias="pullRequests")
    model_config = {"populate_by_name": True}


class DoraBody(BaseModel):
    deployments: List[Deployment] = Field(default_factory=list)
    window_days: float = Field(default=7.0, alias="windowDays")
    model_config = {"populate_by_name": True}


# --------------------------------------------------------------------------
# Error handling
# --------------------------------------------------------------------------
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


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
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


# --------------------------------------------------------------------------
# Analysis endpoints
# --------------------------------------------------------------------------
@app.post("/api/v1/asf/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = DeliverySnapshot(
        workflowRuns=body.workflow_runs,
        pullRequests=body.pull_requests,
        testResults=body.test_results,
        deployments=body.deployments,
        windowDays=body.window_days,
    )
    report = _engine.analyze(snapshot, cid, body.environments)
    await _store.save(report)
    _publisher.emit(
        "asf.factory.report",
        cid,
        {
            "overallDeliveryHealth": report.overall_delivery_health,
            "pipelineCount": len(report.pipelines),
            "proposalCount": len(report.proposals),
            "doraBand": report.dora.overall_band.value if report.dora else None,
        },
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/asf/report")
async def report_from_upstream(
    window_days: float = 7.0,
    environments: Optional[str] = None,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid, window_days)
    envs = (
        [e.strip() for e in environments.split(",") if e.strip()]
        if environments
        else None
    )
    report = _engine.analyze(snapshot, cid, envs)
    await _store.save(report)
    _publisher.emit(
        "asf.factory.report",
        cid,
        {"overallDeliveryHealth": report.overall_delivery_health, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/asf/pipelines")
async def pipelines(
    body: PipelineBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = score_pipelines(body.workflow_runs, settings)
    payload = {
        "correlationId": cid,
        "pipelines": [p.model_dump(mode="json", by_alias=True) for p in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/asf/flaky")
async def flaky(
    body: FlakyBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = detect_flaky(body.test_results, settings)
    payload = {
        "correlationId": cid,
        "flakyTests": [f.model_dump(mode="json", by_alias=True) for f in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/asf/pr-risk")
async def pr_risk(
    body: RiskBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = score_prs(body.pull_requests, settings)
    payload = {
        "correlationId": cid,
        "prRisks": [r.model_dump(mode="json", by_alias=True) for r in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/asf/dora")
async def dora(
    body: DoraBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = compute_dora(body.deployments, body.window_days)
    payload = result.model_dump(mode="json", by_alias=True)
    payload["correlationId"] = cid
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


# --------------------------------------------------------------------------
# Optional GraphQL (lazy; skipped if strawberry env is incompatible)
# --------------------------------------------------------------------------
try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
