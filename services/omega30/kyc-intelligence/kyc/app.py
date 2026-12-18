"""FastAPI application for the KYC / CDD Lifecycle Intelligence service."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from strawberry.fastapi import GraphQLRouter

from .config import get_settings
from .engine import KycEngine
from .events import EventPublisher
from .graphql_schema import schema
from .models import (
    CaseStatus,
    HealthResponse,
    KycCase,
    KycReport,
    KycSnapshot,
    ReadyResponse,
)
from .persistence import get_store
from .runbooks import RB_INITIATE_EDD, RB_SCHEDULE_REVIEW
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import KycClient, UpstreamError

_LOG = logging.getLogger("omega30.kyc.app")


class SnapshotBody(BaseModel):
    cases: List[KycCase] = Field(default_factory=list)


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
    app.state.engine = KycEngine(settings, app.state.signer)
    app.state.upstream = KycClient(settings)
    app.state.store = get_store(settings)
    await app.state.store.start()
    app.state.events.emit(
        "kyc.service.started",
        new_correlation_id(),
        {"version": settings.version, "persistence": settings.persistence_enabled},
    )
    try:
        yield
    finally:
        await app.state.store.close()
        app.state.events.close()


app = FastAPI(
    title="KoreNet Omega 30 — KYC / CDD Lifecycle Intelligence",
    version=get_settings().version,
    description=(
        "SHADOW-MODE, read-only, PROPOSE-ONLY intelligence for re-KYC cadence, "
        "identity-document expiry, risk-rating drift, and EDD triggers."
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


def _emit_report(correlation_id: str, report: KycReport) -> None:
    app.state.events.emit(
        "kyc.report",
        correlation_id,
        {
            "caseCount": report.case_count,
            "worstSeverity": report.worst_severity.value,
            "eddRequiredCount": report.edd_required_count,
            "reviewOverdueCount": report.review_overdue_count,
            "docExpiredCount": report.doc_expired_count,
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
    "/api/v1/kyc/analyze",
    response_model=KycReport,
    tags=["kyc"],
    summary="Analyze a supplied KYC/CDD case snapshot",
)
async def analyze(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> KycReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    try:
        report = app.state.engine.build_report(
            KycSnapshot(cases=body.cases), correlation_id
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
    "/api/v1/kyc/report",
    response_model=KycReport,
    tags=["kyc"],
    summary="Fetch the upstream KYC snapshot and analyze it",
)
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> KycReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    upstream: KycClient = app.state.upstream
    snapshot = await upstream.fetch_snapshot(correlation_id)
    report_obj = app.state.engine.build_report(snapshot, correlation_id)
    await app.state.store.persist(report_obj)
    _emit_report(correlation_id, report_obj)
    return report_obj


@app.post(
    "/api/v1/kyc/cases",
    response_model=KycReport,
    tags=["kyc"],
    summary="Score a supplied list of KYC/CDD cases",
)
async def cases(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> KycReport:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(
        KycSnapshot(cases=body.cases), correlation_id
    )
    await app.state.store.persist(report_obj)
    _emit_report(correlation_id, report_obj)
    return report_obj


@app.post(
    "/api/v1/kyc/reviews",
    tags=["kyc"],
    summary="Re-KYC due/overdue cases + schedule-review proposals",
)
async def reviews(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(
        KycSnapshot(cases=body.cases), correlation_id
    )
    due = [
        c
        for c in report_obj.cases
        if c.status in {CaseStatus.REVIEW_DUE, CaseStatus.REVIEW_OVERDUE}
    ]
    due.sort(key=lambda c: (c.days_to_review is None, c.days_to_review or 0))
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "reviewDueCount": report_obj.review_due_count,
        "reviewOverdueCount": report_obj.review_overdue_count,
        "cases": [c.model_dump(mode="json", by_alias=True) for c in due],
        "proposals": [
            p.model_dump(mode="json", by_alias=True)
            for p in report_obj.proposals
            if p.runbook_id == RB_SCHEDULE_REVIEW
        ],
    }


@app.post(
    "/api/v1/kyc/edd",
    tags=["kyc"],
    summary="EDD-required cases + initiate-EDD proposals",
)
async def edd(
    body: SnapshotBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    correlation_id = x_correlation_id or new_correlation_id()
    _require_auth(authorization)
    report_obj = app.state.engine.build_report(
        KycSnapshot(cases=body.cases), correlation_id
    )
    edd_cases = [c for c in report_obj.cases if c.status == CaseStatus.EDD_REQUIRED]
    return {
        "correlationId": correlation_id,
        "generatedAt": report_obj.generated_at.isoformat(),
        "eddRequiredCount": report_obj.edd_required_count,
        "cases": [c.model_dump(mode="json", by_alias=True) for c in edd_cases],
        "proposals": [
            p.model_dump(mode="json", by_alias=True)
            for p in report_obj.proposals
            if p.runbook_id == RB_INITIATE_EDD
        ],
    }
