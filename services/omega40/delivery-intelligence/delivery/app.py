"""FastAPI application for Delivery Intelligence.

Read-only / propose-only. Endpoints analyze a delivery shipment snapshot
(supplied in-body or fetched from the configured upstream) into a
deterministic, LICK-signed report with PROPOSE-ONLY runbook recommendations.
It reroutes nothing, contacts no carrier and moves no shipment; it only
proposes gated runbooks.
"""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse

from .config import get_settings
from .engine import DeliveryEngine
from .events import EventPublisher
from .models import (
    DeliveryReport,
    DeliverySnapshot,
    ShipmentView,
)
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

logger = logging.getLogger("omega40-delivery-intelligence")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = DeliveryEngine(settings, _signer)
_upstream = UpstreamClient(settings)
_store = get_store(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(settings)
    await _store.start()
    logger.info(
        '{"eventType":"delivery.startup","service":"%s","version":"%s"}'
        % (settings.service_name, settings.version)
    )
    try:
        yield
    finally:
        await _store.stop()
        _publisher.close()


app = FastAPI(
    title="KoreNet Omega 40 — Delivery Intelligence",
    version=settings.version,
    lifespan=lifespan,
)
instrument_fastapi(app)


def require_auth(authorization: Optional[str] = Header(default=None)) -> dict:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _verifier.verify(token)


class SnapshotBody(DeliverySnapshot):
    pass


@app.exception_handler(SecurityError)
async def _security_handler(request: Request, exc: SecurityError) -> JSONResponse:
    correlation_id = new_correlation_id()
    _publisher.route_error(exc.code, exc.message, correlation_id, severity="HIGH")
    return JSONResponse(
        status_code=exc.http_status,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(UpstreamError)
async def _upstream_handler(request: Request, exc: UpstreamError) -> JSONResponse:
    correlation_id = new_correlation_id()
    _publisher.route_error(exc.code, exc.message, correlation_id, severity="MEDIUM")
    return JSONResponse(
        status_code=exc.http_status,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.get("/health")
async def health() -> dict:
    persistence_ok = await _store.ping()
    return {
        "status": "ok",
        "service": settings.service_name,
        "persistence": persistence_ok,
    }


@app.get("/readyz")
async def readyz() -> JSONResponse:
    persistence_ok = await _store.ping()
    ready = _signer.enabled and persistence_ok
    body = {
        "status": "ready" if ready else "degraded",
        "lickSigning": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "upstreamConfigured": _upstream.configured,
        "persistence": persistence_ok,
    }
    return JSONResponse(status_code=200 if ready else 503, content=body)


@app.post("/api/v1/delivery/analyze", response_model=DeliveryReport)
async def analyze(
    body: SnapshotBody, _claims: dict = Depends(require_auth)
) -> DeliveryReport:
    correlation_id = new_correlation_id()
    report = _engine.analyze(body, correlation_id)
    await _store.save(report)
    _publisher.emit(
        "delivery.report",
        correlation_id,
        {
            "shipmentCount": report.shipment_count,
            "allHealthy": report.all_healthy,
            "failingCount": report.failing_count,
            "degradedCount": report.degraded_count,
            "overdueCount": report.overdue_count,
            "proposalCount": len(report.proposals),
        },
        severity="HIGH" if report.failing_count else "LOW",
    )
    return report


@app.get("/api/v1/delivery/report", response_model=DeliveryReport)
async def report(_claims: dict = Depends(require_auth)) -> DeliveryReport:
    correlation_id = new_correlation_id()
    snapshot = await _upstream.snapshot()
    result = _engine.analyze(snapshot, correlation_id)
    await _store.save(result)
    _publisher.emit(
        "delivery.report",
        correlation_id,
        {
            "shipmentCount": result.shipment_count,
            "allHealthy": result.all_healthy,
            "failingCount": result.failing_count,
            "degradedCount": result.degraded_count,
            "overdueCount": result.overdue_count,
            "proposalCount": len(result.proposals),
        },
        severity="HIGH" if result.failing_count else "LOW",
    )
    return result


@app.post("/api/v1/delivery/shipments", response_model=List[ShipmentView])
async def shipments(
    body: SnapshotBody, _claims: dict = Depends(require_auth)
) -> List[ShipmentView]:
    return _engine.shipments(body)


@app.post("/api/v1/delivery/exceptions", response_model=List[ShipmentView])
async def exceptions(
    body: SnapshotBody, _claims: dict = Depends(require_auth)
) -> List[ShipmentView]:
    return _engine.exceptions(body)


try:
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception:  # noqa: BLE001 - GraphQL surface is optional
    pass
