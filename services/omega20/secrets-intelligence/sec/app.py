"""FastAPI application for the Secret & Certificate Lifecycle Intelligence service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from strawberry.fastapi import GraphQLRouter

from .config import get_settings
from .engine import SecretsEngine
from .events import EventPublisher
from .graphql_schema import schema
from .models import (
    AnalyzeRequest,
    HealthResponse,
    LifecycleState,
    ReadyResponse,
    SecretsReport,
)
from .persistence import get_store
from .runbooks import RB_RENEW_CERT, RB_REVOKE_EXPOSED, RB_ROTATE_SECRET
from .security import (
    JwtVerifier,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import SecretsInventoryClient, UpstreamError

_LOG = logging.getLogger("omega20.sec.app")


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
    app.state.engine = SecretsEngine(settings, app.state.signer)
    app.state.upstream = SecretsInventoryClient(settings)
    app.state.store = get_store(settings)
    await app.state.store.start()
    app.state.events.emit(
        "sec.service.started",
        new_correlation_id(),
        {"version": settings.version, "persistence": settings.persistence_enabled},
    )
    try:
        yield
    finally:
        await app.state.store.close()
        app.state.events.close()


app = FastAPI(
    title="KoreNet Omega 20 — Secret & Certificate Lifecycle Intelligence",
    version=get_settings().version,
    description=(
        "Read-only, PROPOSE-ONLY intelligence for secret/certificate expiry "
        "forecasting, rotation-staleness detection, and exposure scanning."
    ),
    lifespan=lifespan,
)

graphql_app = GraphQLRouter(schema)
app.include_router(graphql_app, prefix="/graphql")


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
    "/api/v1/secrets/analyze",
    response_model=SecretsReport,
    tags=["secrets"],
    summary="Analyze a supplied secret/certificate snapshot",
)
async def analyze(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> SecretsReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: SecretsEngine = app.state.engine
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
        "sec.report.generated",
        correlation_id,
        {
            "reportId": report.report_id,
            "itemCount": report.item_count,
            "worstSeverity": report.worst_severity.value,
            "exposedCount": report.exposed_count,
            "expiredCount": report.expired_count,
            "expiringCount": report.expiring_count,
            "rotationStaleCount": report.rotation_stale_count,
        },
        severity=("CRITICAL" if report.worst_severity.value == "CRITICAL" else "LOW"),
    )
    return report


@app.get(
    "/api/v1/secrets/report",
    response_model=SecretsReport,
    tags=["secrets"],
    summary="Fetch upstream inventory snapshot and analyze it",
)
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> SecretsReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    engine: SecretsEngine = app.state.engine
    events: EventPublisher = app.state.events
    upstream: SecretsInventoryClient = app.state.upstream
    try:
        snapshot = await upstream.fetch_snapshot(correlation_id)
    except UpstreamError as exc:
        events.route_error(correlation_id, exc.code, exc.message, severity="HIGH")
        raise HTTPException(status_code=502, detail=exc.message) from exc

    report_obj = engine.build_report(snapshot, correlation_id)
    await app.state.store.persist(report_obj)
    events.emit(
        "sec.report.generated",
        correlation_id,
        {
            "reportId": report_obj.report_id,
            "itemCount": report_obj.item_count,
            "worstSeverity": report_obj.worst_severity.value,
        },
        severity=(
            "CRITICAL" if report_obj.worst_severity.value == "CRITICAL" else "LOW"
        ),
    )
    return report_obj


@app.post(
    "/api/v1/secrets/score",
    tags=["secrets"],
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
        "itemCount": report_obj.item_count,
        "healthyCount": report_obj.healthy_count,
        "expiringCount": report_obj.expiring_count,
        "expiredCount": report_obj.expired_count,
        "rotationStaleCount": report_obj.rotation_stale_count,
        "exposedCount": report_obj.exposed_count,
        "worstSeverity": report_obj.worst_severity.value,
        "proposalCount": len(report_obj.proposals),
    }


@app.post(
    "/api/v1/secrets/expiry",
    tags=["secrets"],
    summary="Expiry forecast — only expiring/expired assessments + renewal proposals",
)
async def expiry(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    expiry_states = {LifecycleState.EXPIRED, LifecycleState.EXPIRING}
    at_risk = [a for a in report_obj.assessments if a.state in expiry_states]
    at_risk.sort(
        key=lambda a: (
            a.days_to_expiry is None,
            a.days_to_expiry if a.days_to_expiry is not None else 0,
        )
    )
    renewal_ids = {RB_RENEW_CERT, RB_ROTATE_SECRET}
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "expiredCount": report_obj.expired_count,
        "expiringCount": report_obj.expiring_count,
        "atRisk": [a.model_dump(mode="json") for a in at_risk],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id in renewal_ids
        ],
    }


@app.post(
    "/api/v1/secrets/exposure",
    tags=["secrets"],
    summary="Exposure scan — only exposed assessments + revoke proposals",
)
async def exposure(
    payload: AnalyzeRequest,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(payload.snapshot, correlation_id)
    exposed = [a for a in report_obj.assessments if a.state == LifecycleState.EXPOSED]
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "exposedCount": report_obj.exposed_count,
        "exposed": [a.model_dump(mode="json") for a in exposed],
        "proposals": [
            p.model_dump(mode="json")
            for p in report_obj.proposals
            if p.runbook_id == RB_REVOKE_EXPOSED
        ],
    }
