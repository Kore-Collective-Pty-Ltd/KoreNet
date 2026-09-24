"""FastAPI application for Incident Pattern Intelligence.

Read-only observability + propose-only runbooks. The service clusters an incident
history, identifies MTTR drivers and prevention gaps, and proposes gated remediation
runbooks. It NEVER executes a runbook and NEVER mutates financial or settlement state.
Authoritative reports are LICK-signed and, when configured, persisted append-only and
published to Service Bus.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .clustering import build_clusters
from .config import get_settings
from .engine import IpiEngine
from .events import EventPublisher
from .models import Incident, IncidentHistory, PatternReport
from .patterns import detect_patterns
from .persistence import get_store
from .runbooks import build_proposals
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

logger = logging.getLogger("ipi.app")

_settings = get_settings()
_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = IpiEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store(_settings)

configure_telemetry(_settings)


class HistoryBody(BaseModel):
    """Request body wrapping an inline incident history."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    incidents: List[Incident] = Field(default_factory=list)

    def to_history(self) -> IncidentHistory:
        return IncidentHistory(
            captured_at=self.captured_at,
            source=self.source,
            incidents=self.incidents,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _store.start()
    logger.info("%s started (v%s).", _settings.service_name, _settings.service_version)
    try:
        yield
    finally:
        await _store.stop()
        _publisher.close()
        logger.info("%s stopped.", _settings.service_name)


app = FastAPI(
    title="KoreNet Incident Pattern Intelligence",
    version=_settings.service_version,
    description=(
        "Read-only recurring-incident observability with propose-only "
        "remediation runbooks."
    ),
    lifespan=lifespan,
)
instrument_fastapi(app)


def _correlation_id(supplied: Optional[str]) -> str:
    value = (supplied or "").strip()
    return value or new_correlation_id()


async def require_auth(
    authorization: Optional[str] = Header(default=None),
) -> dict:
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _verifier.verify(token)


@app.exception_handler(SecurityError)
async def _security_error_handler(request: Request, exc: SecurityError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(
        correlation_id=correlation_id,
        code=exc.code,
        message=exc.message,
        severity="HIGH",
        context={"path": request.url.path},
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_error_handler(request: Request, exc: UpstreamError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(
        correlation_id=correlation_id,
        code=exc.code,
        message=exc.message,
        severity="MEDIUM",
        context={"path": request.url.path},
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


async def _persist_and_emit(report: PatternReport) -> None:
    await _store.save(report)
    _publisher.emit(
        event_type="ipi.report",
        correlation_id=report.correlation_id,
        data={
            "incidentCount": report.incident_count,
            "clusterCount": report.cluster_count,
            "chronicCount": report.chronic_count,
            "failingCount": report.failing_count,
            "allClustersHealthy": report.all_clusters_healthy,
            "patternCount": len(report.patterns),
            "proposalCount": len(report.proposals),
        },
        severity="HIGH" if report.failing_count > 0 else "LOW",
    )


@app.get("/health")
async def health() -> dict:
    return {
        "status": "healthy",
        "service": _settings.service_name,
        "version": _settings.service_version,
    }


@app.get("/readyz")
async def readyz() -> dict:
    return {
        "status": "ready",
        "service": _settings.service_name,
        "version": _settings.service_version,
        "lickSigning": _signer.enabled,
        "lickKeyId": _signer.key_id,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


@app.post("/api/v1/incident-pattern/analyze")
async def analyze(
    body: HistoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    report = _engine.analyze(body.to_history(), correlation_id)
    await _persist_and_emit(report)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/incident-pattern/report")
async def report_from_upstream(
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    history = _upstream.snapshot(correlation_id)
    report = _engine.analyze(history, correlation_id)
    await _persist_and_emit(report)
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/incident-pattern/clusters")
async def clusters_only(
    body: HistoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    history = body.to_history()
    clusters = build_clusters(list(history.incidents), _settings)
    return {
        "correlationId": correlation_id,
        "clusterCount": len(clusters),
        "clusters": [
            cluster.model_dump(mode="json", by_alias=True) for cluster in clusters
        ],
    }


@app.post("/api/v1/incident-pattern/patterns")
async def patterns_and_proposals(
    body: HistoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    history = body.to_history()
    incidents = list(history.incidents)
    clusters = build_clusters(incidents, _settings)
    patterns = detect_patterns(clusters, incidents, _settings)
    proposals = build_proposals(patterns, _settings, correlation_id)
    return {
        "correlationId": correlation_id,
        "patterns": [
            pattern.model_dump(mode="json", by_alias=True) for pattern in patterns
        ],
        "proposals": [
            proposal.model_dump(mode="json", by_alias=True) for proposal in proposals
        ],
    }


try:  # pragma: no cover - GraphQL is optional
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as exc:  # noqa: BLE001 - never block REST on a missing GraphQL dep
    logger.info("GraphQL surface not mounted: %s", exc)
