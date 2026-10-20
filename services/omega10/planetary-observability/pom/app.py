"""FastAPI application for the Omega 10 Planetary Observability Mesh (POM).

Read-only, propose-only, fail-closed. Every authoritative response is
LICK-signed. Security/upstream failures are routed to
`korenet-infrastructure-errors` and returned as structured JSON carrying the
correlationId. POM never executes state changes; it only PROPOSES gated
runbooks for a human operator to confirm via the runbook-executor.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .engine import PlanetaryEngine
from .events import EventPublisher
from .models import ObservabilitySnapshot
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega10.pom.app")

_settings = get_settings()
_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = PlanetaryEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store(_settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(_settings)
    await _store.start()
    _publisher.emit(
        "pom.service.started",
        new_correlation_id(),
        {"version": _settings.version, "authEnforced": _verifier.enforced},
    )
    try:
        yield
    finally:
        await _store.stop()
        _publisher.close()


app = FastAPI(
    title="Omega 10 Planetary Observability Mesh",
    version=_settings.version,
    description=(
        "Read-only, propose-only planet-scale observability: capacity-weighted "
        "global health, SLO burn-rate, MAD anomaly detection, correlated "
        "incidents, and LICK-signed reports."
    ),
    lifespan=lifespan,
)
instrument_fastapi(app)


class _SnapshotBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    snapshot: ObservabilitySnapshot = Field(alias="snapshot")


def _correlation_id(header: Optional[str]) -> str:
    return (header or "").strip() or new_correlation_id()


async def require_auth(
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    token: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _verifier.verify(token)


@app.exception_handler(SecurityError)
async def _security_handler(request, exc: SecurityError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("x-correlation-id"))
    _publisher.route_error(
        correlation_id,
        exc.code,
        exc.message,
        severity="HIGH",
        context={"path": str(request.url.path)},
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_handler(request, exc: UpstreamError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("x-correlation-id"))
    _publisher.route_error(
        correlation_id,
        exc.code,
        exc.message,
        severity="HIGH",
        context={"path": str(request.url.path)},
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
        "status": "ok",
        "service": _settings.service_name,
        "version": _settings.version,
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


@app.post("/api/v1/pom/analyze")
async def analyze(
    body: _SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = None,  # type: ignore[assignment]
) -> Dict[str, Any]:
    _claims = await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(body.snapshot, correlation_id)
    await _store.save(report)
    _publisher.emit(
        "pom.report.generated",
        correlation_id,
        {
            "overallStatus": report.overall_status,
            "incidents": len(report.incidents),
            "anomalies": len(report.anomalies),
            "proposals": len(report.proposals),
        },
        severity="INFO" if report.overall_status == "healthy" else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/pom/globalhealth")
async def global_health(
    body: _SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(body.snapshot, correlation_id)
    return {
        "correlationId": report.correlation_id,
        "overallHealth": report.overall_health,
        "overallStatus": report.overall_status,
        "globalHealth": [
            g.model_dump(mode="json", by_alias=True) for g in report.global_health
        ],
    }


@app.post("/api/v1/pom/slo")
async def slo(
    body: _SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(body.snapshot, correlation_id)
    return {
        "correlationId": report.correlation_id,
        "sloBurn": [s.model_dump(mode="json", by_alias=True) for s in report.slo_burn],
    }


@app.post("/api/v1/pom/anomaly")
async def anomaly(
    body: _SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(body.snapshot, correlation_id)
    return {
        "correlationId": report.correlation_id,
        "anomalies": [
            a.model_dump(mode="json", by_alias=True) for a in report.anomalies
        ],
        "incidents": [
            i.model_dump(mode="json", by_alias=True) for i in report.incidents
        ],
    }


@app.get("/api/v1/pom/report")
async def report(
    services: Optional[str] = None,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(correlation_id)
    if services:
        wanted = {s.strip() for s in services.split(",") if s.strip()}
        if wanted:
            snapshot = _filter_snapshot(snapshot, wanted)
    result = _engine.analyze(snapshot, correlation_id)
    await _store.save(result)
    return result.model_dump(mode="json", by_alias=True)


def _filter_snapshot(
    snapshot: ObservabilitySnapshot, services: set
) -> ObservabilitySnapshot:
    return ObservabilitySnapshot(
        regions=snapshot.regions,
        signals=[s for s in snapshot.signals if s.service in services],
        slos=[s for s in snapshot.slos if s.service in services],
        captured_at=snapshot.captured_at,
    )


# ---- Optional GraphQL mount (lazy; never breaks REST) --------------------
try:
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover - optional dependency
    _LOG.info("graphql_disabled: %s", _exc)


__all__: List[str] = ["app"]
