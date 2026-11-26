"""FastAPI application for Backup & DR Readiness Intelligence.

Read-only observability + propose-only runbooks. The service scores the DR posture of a
protected-resource estate, detects readiness gaps, and proposes gated remediation
runbooks. It NEVER executes a runbook and NEVER mutates financial or settlement state.
Authoritative reports are LICK-signed and, when configured, persisted append-only and
published to Service Bus.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .engine import DrEngine
from .events import EventPublisher
from .gaps import detect_gaps
from .models import DrInventory, ProtectedResource, ReadinessReport
from .persistence import get_store
from .readiness import compute_readiness
from .runbooks import build_proposals
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

logger = logging.getLogger("dr.app")

_settings = get_settings()
_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = DrEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store(_settings)

configure_telemetry(_settings)


class InventoryBody(BaseModel):
    """Request body wrapping an inline DR inventory."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    resources: List[ProtectedResource] = Field(default_factory=list)

    def to_inventory(self) -> DrInventory:
        return DrInventory(
            captured_at=self.captured_at,
            source=self.source,
            resources=self.resources,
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
    title="KoreNet Backup & DR Readiness Intelligence",
    version=_settings.service_version,
    description=(
        "Read-only DR readiness observability with propose-only remediation runbooks."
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


async def _persist_and_emit(report: ReadinessReport) -> None:
    await _store.save(report)
    _publisher.emit(
        event_type="dr.report",
        correlation_id=report.correlation_id,
        data={
            "resourceCount": report.resource_count,
            "allResourcesReady": report.all_resources_ready,
            "failingCount": report.failing_count,
            "gapCount": len(report.gaps),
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


@app.post("/api/v1/dr-readiness/analyze")
async def analyze(
    body: InventoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    report = _engine.analyze(body.to_inventory(), correlation_id)
    await _persist_and_emit(report)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/dr-readiness/report")
async def report_from_upstream(
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    inventory = _upstream.snapshot(correlation_id)
    report = _engine.analyze(inventory, correlation_id)
    await _persist_and_emit(report)
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/dr-readiness/resources")
async def resources_only(
    body: InventoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    inventory = body.to_inventory()
    now = datetime.now(timezone.utc)
    records = compute_readiness(inventory.resources, _settings, now)
    return {
        "correlationId": correlation_id,
        "resourceCount": len(records),
        "resources": [item.model_dump(mode="json", by_alias=True) for item in records],
    }


@app.post("/api/v1/dr-readiness/gaps")
async def gaps_and_proposals(
    body: InventoryBody,
    request: Request,
    _claims: dict = Depends(require_auth),
) -> dict:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    inventory = body.to_inventory()
    now = datetime.now(timezone.utc)
    records = compute_readiness(inventory.resources, _settings, now)
    gaps = detect_gaps(records, _settings)
    proposals = build_proposals(gaps, _settings, correlation_id)
    return {
        "correlationId": correlation_id,
        "gaps": [gap.model_dump(mode="json", by_alias=True) for gap in gaps],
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
