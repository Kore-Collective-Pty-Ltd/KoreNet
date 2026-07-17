"""FastAPI application for the Chaos / Resilience Intelligence service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from strawberry.fastapi import GraphQLRouter

from .config import get_settings
from .engine import ResilienceEngine
from .events import EventPublisher
from .graphql_schema import schema
from .models import (
    AnalyzeRequest,
    HealthResponse,
    ReadyResponse,
    ResilienceReport,
    ResilienceState,
)
from .persistence import get_store
from .runbooks import (
    RB_ADD_REDUNDANCY,
    RB_DECOUPLE_DEPENDENCY,
)
from .security import (
    JwtVerifier,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import TopologyClient, UpstreamError

_LOG = logging.getLogger("omega20.res2.app")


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
    app.state.engine = ResilienceEngine(settings, app.state.signer)
    app.state.upstream = TopologyClient(settings)
    app.state.store = get_store(settings)
    await app.state.store.start()
    app.state.events.emit(
        "res2.service.started",
        new_correlation_id(),
        {"version": settings.version, "persistence": settings.persistence_enabled},
    )
    try:
        yield
    finally:
        await app.state.store.close()
        app.state.events.close()


app = FastAPI(
    title="KoreNet Omega 20 — Chaos / Resilience Intelligence",
    version=get_settings().version,
    description=(
        "Read-only, PROPOSE-ONLY intelligence for blast-radius modelling, "
        "single-point-of-failure detection, and resilience-drill staleness."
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
    "/api/v1/resilience/analyze",
    response_model=ResilienceReport,
    tags=["resilience"],
    summary="Analyze a supplied service dependency graph",
)
async def analyze(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> ResilienceReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: ResilienceEngine = app.state.engine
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
        "res2.report.generated",
        correlation_id,
        {
            "reportId": report.report_id,
            "nodeCount": report.node_count,
            "worstSeverity": report.worst_severity.value,
            "spofCount": report.spof_count,
            "highBlastRadiusCount": report.high_blast_radius_count,
            "drillStaleCount": report.drill_stale_count,
        },
        severity=("CRITICAL" if report.worst_severity.value == "CRITICAL" else "LOW"),
    )
    return report


@app.get(
    "/api/v1/resilience/report",
    response_model=ResilienceReport,
    tags=["resilience"],
    summary="Fetch upstream topology snapshot and analyze it",
)
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> ResilienceReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: ResilienceEngine = app.state.engine
    events: EventPublisher = app.state.events
    upstream: TopologyClient = app.state.upstream
    try:
        snapshot = await upstream.fetch_snapshot(correlation_id)
    except UpstreamError as exc:
        events.route_error(correlation_id, exc.code, exc.message, severity="HIGH")
        raise HTTPException(status_code=502, detail=exc.message) from exc

    report_obj = engine.build_report(snapshot, correlation_id)
    await app.state.store.persist(report_obj)
    events.emit(
        "res2.report.generated",
        correlation_id,
        {
            "reportId": report_obj.report_id,
            "nodeCount": report_obj.node_count,
            "worstSeverity": report_obj.worst_severity.value,
        },
        severity=(
            "CRITICAL" if report_obj.worst_severity.value == "CRITICAL" else "LOW"
        ),
    )
    return report_obj


@app.post(
    "/api/v1/resilience/score",
    tags=["resilience"],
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
        "nodeCount": report_obj.node_count,
        "healthyCount": report_obj.healthy_count,
        "drillStaleCount": report_obj.drill_stale_count,
        "highBlastRadiusCount": report_obj.high_blast_radius_count,
        "spofCount": report_obj.spof_count,
        "worstSeverity": report_obj.worst_severity.value,
        "proposalCount": len(report_obj.proposals),
    }


@app.post(
    "/api/v1/resilience/blast-radius",
    tags=["resilience"],
    summary="Blast-radius ranking + decouple proposals",
)
async def blast_radius(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    ranked = sorted(report_obj.assessments, key=lambda a: a.blast_radius, reverse=True)
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "highBlastRadiusCount": report_obj.high_blast_radius_count,
        "ranking": [a.model_dump(mode="json") for a in ranked],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id == RB_DECOUPLE_DEPENDENCY
        ],
    }


@app.post(
    "/api/v1/resilience/spof",
    tags=["resilience"],
    summary="Single-point-of-failure scan + add-redundancy proposals",
)
async def spof(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    spofs = [a for a in report_obj.assessments if a.state == ResilienceState.SPOF]
    spofs.sort(key=lambda a: a.blast_radius, reverse=True)
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "spofCount": report_obj.spof_count,
        "spofs": [a.model_dump(mode="json") for a in spofs],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id == RB_ADD_REDUNDANCY
        ],
    }
