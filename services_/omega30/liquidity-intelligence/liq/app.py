"""FastAPI application for the Liquidity Risk Intelligence service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from strawberry.fastapi import GraphQLRouter

from .config import get_settings
from .engine import LiquidityEngine
from .events import EventPublisher
from .graphql_schema import schema
from .models import (
    HealthResponse,
    LiquidityPosition,
    LiquidityReport,
    LiquiditySnapshot,
    PositionStatus,
    ReadyResponse,
)
from .persistence import get_store
from .runbooks import RB_INTRADAY_BUFFER, RB_RAISE_HQLA, RB_TERM_FUNDING
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import LiquidityClient, UpstreamError

_LOG = logging.getLogger("omega30.liq.app")


class SnapshotBody(BaseModel):
    positions: List[LiquidityPosition] = Field(default_factory=list)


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
    app.state.engine = LiquidityEngine(settings, app.state.signer)
    app.state.upstream = LiquidityClient(settings)
    app.state.store = get_store(settings)
    await app.state.store.start()
    app.state.events.emit(
        "liq.service.started",
        new_correlation_id(),
        {"version": settings.version, "persistence": settings.persistence_enabled},
    )
    try:
        yield
    finally:
        await app.state.store.close()
        app.state.events.close()


app = FastAPI(
    title="KoreNet Omega 30 — Liquidity Risk Intelligence",
    version=get_settings().version,
    description=(
        "SHADOW-MODE, read-only, PROPOSE-ONLY intelligence for intraday "
        "liquidity, LCR/NSFR proxies, buffer-breach forecasting, and "
        "funding-gap proposals."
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


@app.exception_handler(UpstreamError)
async def _upstream_handler(_: Request, exc: UpstreamError) -> JSONResponse:
    return JSONResponse(
        status_code=502, content={"error": {"code": exc.code, "message": exc.message}}
    )


def _require_auth(authorization: Optional[str]) -> dict:
    verifier: JwtVerifier = app.state.verifier
    return verifier.verify(_bearer(authorization))


def _emit_report(correlation_id: str, report: LiquidityReport) -> None:
    app.state.events.emit(
        "liq.report",
        correlation_id,
        {
            "positionCount": report.position_count,
            "worstSeverity": report.worst_severity.value,
            "breachCount": report.breach_count,
            "atRiskCount": report.at_risk_count,
        },
        severity=("CRITICAL" if report.worst_severity.value == "CRITICAL" else "LOW"),
    )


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
    "/api/v1/liquidity/analyze",
    response_model=LiquidityReport,
    tags=["liquidity"],
    summary="Analyze a supplied liquidity-position snapshot",
)
async def analyze(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> LiquidityReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    try:
        report = app.state.engine.build_report(
            LiquiditySnapshot(positions=body.positions), correlation_id
        )
    except SecurityError:
        raise
    except Exception as exc:
        app.state.events.route_error(
            correlation_id, "ANALYZE_FAILED", str(exc), severity="HIGH"
        )
        raise HTTPException(status_code=500, detail="analysis failed") from exc
    await app.state.store.persist(report)
    _emit_report(correlation_id, report)
    return report


@app.get(
    "/api/v1/liquidity/report",
    response_model=LiquidityReport,
    tags=["liquidity"],
    summary="Fetch the upstream liquidity snapshot and analyze it",
)
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> LiquidityReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    upstream: LiquidityClient = app.state.upstream
    snapshot = await upstream.fetch_snapshot(correlation_id)
    report_obj = app.state.engine.build_report(snapshot, correlation_id)
    await app.state.store.persist(report_obj)
    _emit_report(correlation_id, report_obj)
    return report_obj


@app.post(
    "/api/v1/liquidity/positions",
    response_model=LiquidityReport,
    tags=["liquidity"],
    summary="Score a supplied list of liquidity positions",
)
async def positions(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> LiquidityReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(
        LiquiditySnapshot(positions=body.positions), correlation_id
    )
    await app.state.store.persist(report_obj)
    _emit_report(correlation_id, report_obj)
    return report_obj


@app.post(
    "/api/v1/liquidity/breaches",
    tags=["liquidity"],
    summary="Breaching/at-risk positions + PROPOSE-ONLY remediation runbooks",
)
async def breaches(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(
        LiquiditySnapshot(positions=body.positions), correlation_id
    )
    flagged = [
        p
        for p in report_obj.positions
        if p.status in {PositionStatus.BREACH, PositionStatus.AT_RISK}
    ]
    order = {PositionStatus.BREACH: 0, PositionStatus.AT_RISK: 1}
    flagged.sort(key=lambda p: order[p.status])
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "breachCount": report_obj.breach_count,
        "atRiskCount": report_obj.at_risk_count,
        "positions": [p.model_dump(mode="json", by_alias=True) for p in flagged],
        "proposals": [
            p.model_dump(mode="json", by_alias=True) for p in report_obj.proposals
        ],
        "runbooks": [RB_RAISE_HQLA, RB_TERM_FUNDING, RB_INTRADAY_BUFFER],
    }
