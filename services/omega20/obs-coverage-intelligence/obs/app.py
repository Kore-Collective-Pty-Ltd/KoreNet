"""FastAPI application for the Observability Coverage Intelligence service.

Exposes read-only coverage analysis endpoints plus propose-only runbook
recommendations. All authoritative reports are LICK-signed, optionally persisted to
PostgreSQL, and emitted as ``obs.report`` events on the ``sentinel-events`` topic.
Nothing here executes a runbook or mutates financial / settlement state.
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .engine import ObsEngine
from .events import EventPublisher
from .models import ObservabilityEntity, ObservabilityInventory
from .persistence import get_store
from .security import (
    JwtVerifier,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.obs.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = ObsEngine(settings, _signer)
_upstream = UpstreamClient(settings)
_store = get_store(settings)


class InventoryBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    captured_at: Optional[str] = Field(default=None, alias="capturedAt")
    source: Optional[str] = Field(default=None)
    entities: List[ObservabilityEntity] = Field(default_factory=list)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: D401 - FastAPI lifespan
    configure_telemetry(settings)
    try:
        await _store.start()
    except Exception as exc:  # noqa: BLE001 - persistence failure must not block boot
        _LOG.warning(
            json.dumps(
                {
                    "event": "omega20.obs.persistence.start_failed",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
        )
    yield
    try:
        await _store.stop()
    finally:
        _publisher.close()


app = FastAPI(
    title="KoreNet Omega 20 — Observability Coverage Intelligence",
    version=settings.service_version,
    lifespan=lifespan,
)
instrument_fastapi(app)


def _correlation_id(header: Optional[str]) -> str:
    return header.strip() if header and header.strip() else new_correlation_id()


def require_auth(
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    return _verifier.verify(token)


@app.exception_handler(SecurityError)
async def _security_error_handler(_: Any, exc: SecurityError) -> JSONResponse:
    correlation_id = new_correlation_id()
    _publisher.route_error(
        correlation_id, exc.code, exc.message, severity="HIGH"
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_error_handler(_: Any, exc: UpstreamError) -> JSONResponse:
    correlation_id = new_correlation_id()
    _publisher.route_error(
        correlation_id, exc.code, exc.message, severity="MEDIUM"
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.service_version,
    }


@app.get("/readyz")
async def readyz() -> Dict[str, Any]:
    return {
        "status": "ready",
        "lickSigning": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


async def _persist_and_emit(report, correlation_id: str) -> None:
    try:
        await _store.save(report)
    except Exception as exc:  # noqa: BLE001 - persistence failure must not fail request
        _LOG.warning(
            json.dumps(
                {
                    "event": "omega20.obs.persistence.save_failed",
                    "correlationId": correlation_id,
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            )
        )
    severity = "HIGH" if report.failing_count > 0 else "LOW"
    _publisher.emit(
        "obs.report",
        correlation_id,
        {
            "entityCount": report.entity_count,
            "allEntitiesCovered": report.all_entities_covered,
            "failingCount": report.failing_count,
            "gapCount": len(report.gaps),
            "proposalCount": len(report.proposals),
        },
        severity=severity,
    )


@app.post("/api/v1/obs-coverage/analyze")
async def analyze(
    body: InventoryBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    inventory = ObservabilityInventory(
        captured_at=body.captured_at, source=body.source, entities=body.entities
    )
    report = _engine.analyze(inventory, correlation_id)
    await _persist_and_emit(report, correlation_id)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/obs-coverage/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    inventory = await _upstream.snapshot(correlation_id)
    report = _engine.analyze(inventory, correlation_id)
    await _persist_and_emit(report, correlation_id)
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/obs-coverage/entities")
async def coverage_only(
    body: InventoryBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    inventory = ObservabilityInventory(
        captured_at=body.captured_at, source=body.source, entities=body.entities
    )
    report = _engine.analyze(inventory, correlation_id)
    return {
        "correlationId": correlation_id,
        "entities": [
            item.model_dump(mode="json", by_alias=True) for item in report.entities
        ],
        "lickSignature": report.lick_signature,
    }


@app.post("/api/v1/obs-coverage/gaps")
async def gaps_only(
    body: InventoryBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    inventory = ObservabilityInventory(
        captured_at=body.captured_at, source=body.source, entities=body.entities
    )
    report = _engine.analyze(inventory, correlation_id)
    return {
        "correlationId": correlation_id,
        "gaps": [
            gap.model_dump(mode="json", by_alias=True) for gap in report.gaps
        ],
        "proposals": [
            proposal.model_dump(mode="json", by_alias=True)
            for proposal in report.proposals
        ],
        "lickSignature": report.lick_signature,
    }


try:  # pragma: no cover - GraphQL mount is optional
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
    _LOG.info(json.dumps({"event": "omega20.obs.graphql.mounted"}))
except Exception as exc:  # noqa: BLE001
    _LOG.info(
        json.dumps(
            {
                "event": "omega20.obs.graphql.skipped",
                "reason": f"{type(exc).__name__}: {exc}",
            }
        )
    )
