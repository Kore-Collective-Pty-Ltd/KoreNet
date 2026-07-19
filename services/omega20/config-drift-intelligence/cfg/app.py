"""FastAPI application for the Config Drift Intelligence service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from strawberry.fastapi import GraphQLRouter

from .config import get_settings
from .engine import DriftEngine
from .events import EventPublisher
from .graphql_schema import schema
from .models import (
    AnalyzeRequest,
    DriftReport,
    DriftState,
    HealthResponse,
    ReadyResponse,
)
from .persistence import get_store
from .runbooks import RB_IMPORT_TO_IAC, RB_RECONCILE
from .security import (
    JwtVerifier,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import ConfigClient, UpstreamError

_LOG = logging.getLogger("omega20.cfg.app")


def _bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_telemetry(settings)
    app.state.settings = settings
    app.state.signer = LickSigner(settings)
    app.state.verifier = JwtVerifier(settings)
    app.state.events = EventPublisher(settings)
    app.state.engine = DriftEngine(settings, app.state.signer)
    app.state.upstream = ConfigClient(settings)
    app.state.store = get_store(settings)
    await app.state.store.start()
    app.state.events.emit(
        "cfg.service.started",
        new_correlation_id(),
        {"version": settings.version, "persistence": settings.persistence_enabled},
    )
    try:
        yield
    finally:
        await app.state.store.close()
        app.state.events.close()


app = FastAPI(
    title="KoreNet Omega 20 — Config Drift Intelligence",
    version=get_settings().version,
    description=(
        "Read-only, PROPOSE-ONLY intelligence for desired-vs-actual config drift "
        "across k8s/IaC, unmanaged-resource detection, and reconcile staleness."
    ),
    lifespan=lifespan,
)

graphql_app = GraphQLRouter(schema)
app.include_router(graphql_app, prefix="/graphql")
instrument_fastapi(app)


@app.exception_handler(SecurityError)
async def _security_handler(_: Request, exc: SecurityError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


def _require_auth(authorization: Optional[str]) -> dict:
    verifier: JwtVerifier = app.state.verifier
    return verifier.verify(_bearer(authorization))


@app.get("/health", response_model=HealthResponse, tags=["ops"])
async def health() -> HealthResponse:
    s = app.state.settings
    return HealthResponse(status="ok", service=s.service_name, version=s.version)


@app.get("/readyz", response_model=ReadyResponse, tags=["ops"])
async def readyz() -> ReadyResponse:
    s = app.state.settings
    return ReadyResponse(
        status="ready",
        service=s.service_name,
        version=s.version,
        lick_signing=app.state.signer.enabled,
        persistence=app.state.store.enabled,
        event_bus=s.service_bus_fqdn is not None,
        auth_enforced=s.auth_enforce,
    )


@app.post(
    "/api/v1/configdrift/analyze",
    response_model=DriftReport,
    tags=["configdrift"],
    summary="Analyze a supplied desired-vs-actual config snapshot",
)
async def analyze(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> DriftReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: DriftEngine = app.state.engine
    events: EventPublisher = app.state.events
    try:
        report = engine.build_report(payload.snapshot, correlation_id)
    except SecurityError:
        raise
    except Exception as exc:
        events.route_error(correlation_id, "ANALYZE_FAILED", str(exc), severity="HIGH")
        raise HTTPException(status_code=500, detail="analysis failed") from exc

    await app.state.store.persist(report)
    events.emit(
        "cfg.report.generated",
        correlation_id,
        {
            "reportId": report.report_id,
            "resourceCount": report.resource_count,
            "worstSeverity": report.worst_severity.value,
            "driftedCount": report.drifted_count,
            "unmanagedCount": report.unmanaged_count,
            "reconcileStaleCount": report.reconcile_stale_count,
        },
        severity=("CRITICAL" if report.worst_severity.value == "CRITICAL" else "LOW"),
    )
    return report


@app.get(
    "/api/v1/configdrift/report",
    response_model=DriftReport,
    tags=["configdrift"],
    summary="Fetch upstream config snapshot and analyze it",
)
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> DriftReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: DriftEngine = app.state.engine
    events: EventPublisher = app.state.events
    upstream: ConfigClient = app.state.upstream
    try:
        snapshot = await upstream.fetch_snapshot(correlation_id)
    except UpstreamError as exc:
        events.route_error(correlation_id, exc.code, exc.message, severity="HIGH")
        raise HTTPException(status_code=502, detail=exc.message) from exc

    report_obj = engine.build_report(snapshot, correlation_id)
    await app.state.store.persist(report_obj)
    events.emit(
        "cfg.report.generated",
        correlation_id,
        {
            "reportId": report_obj.report_id,
            "resourceCount": report_obj.resource_count,
            "worstSeverity": report_obj.worst_severity.value,
        },
        severity=(
            "CRITICAL" if report_obj.worst_severity.value == "CRITICAL" else "LOW"
        ),
    )
    return report_obj


@app.post(
    "/api/v1/configdrift/score",
    tags=["configdrift"],
    summary="Return only the summary counts for a snapshot",
)
async def score(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    return {
        "correlationId": correlation_id,
        "resourceCount": report_obj.resource_count,
        "healthyCount": report_obj.healthy_count,
        "reconcileStaleCount": report_obj.reconcile_stale_count,
        "driftedCount": report_obj.drifted_count,
        "unmanagedCount": report_obj.unmanaged_count,
        "worstSeverity": report_obj.worst_severity.value,
        "proposalCount": len(report_obj.proposals),
    }


@app.post(
    "/api/v1/configdrift/drift",
    tags=["configdrift"],
    summary="Drifted resources ranked by drift fraction + reconcile proposals",
)
async def drift_ranking(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    drifted = [a for a in report_obj.assessments if a.state == DriftState.DRIFTED]
    drifted.sort(key=lambda a: (a.sensitive_drift, a.drift_fraction), reverse=True)
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "driftedCount": report_obj.drifted_count,
        "drifted": [a.model_dump(mode="json") for a in drifted],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id == RB_RECONCILE
        ],
    }


@app.post(
    "/api/v1/configdrift/unmanaged",
    tags=["configdrift"],
    summary="Unmanaged (non-IaC) resources + import proposals",
)
async def unmanaged(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    unm = [a for a in report_obj.assessments if a.state == DriftState.UNMANAGED]
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "unmanagedCount": report_obj.unmanaged_count,
        "unmanaged": [a.model_dump(mode="json") for a in unm],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id == RB_IMPORT_TO_IAC
        ],
    }
