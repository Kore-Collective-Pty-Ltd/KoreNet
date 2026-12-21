"""FastAPI application for the Omega 10 Autonomous Incident Commander (AIC).

Read-only, propose-only, fail-closed. AIC correlates fleet signals into
deduplicated incidents, classifies severity, recommends a commander, drafts
comms, PROPOSES gated runbooks (never executes them), and produces LICK-signed
incident reports. Security/upstream failures route to
`korenet-infrastructure-errors` and are returned as structured JSON carrying
the correlationId.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, Query
from fastapi.responses import JSONResponse

from .config import get_settings
from .engine import IncidentEngine
from .events import EventPublisher
from .models import SignalBatch
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega10.aic.app")

_settings = get_settings()
_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = IncidentEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store(_settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(_settings)
    await _store.start()
    _publisher.emit(
        "aic.service.started",
        new_correlation_id(),
        {"version": _settings.version, "authEnforced": _verifier.enforced},
    )
    try:
        yield
    finally:
        await _store.stop()
        _publisher.close()


app = FastAPI(
    title="Omega 10 Autonomous Incident Commander",
    version=_settings.version,
    description=(
        "Read-only, propose-only incident command: correlates fleet signals "
        "into deduplicated incidents, classifies SEV level, recommends the "
        "commander, drafts comms, PROPOSES gated runbooks, and emits "
        "LICK-signed incident reports. AIC never executes state changes."
    ),
    lifespan=lifespan,
)
instrument_fastapi(app)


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


def _report_severity(report) -> str:
    return "HIGH" if report.sev1_count > 0 or report.open_count > 0 else "LOW"


@app.post("/api/v1/aic/correlate")
async def correlate(
    batch: SignalBatch,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(batch, correlation_id)
    _publisher.emit(
        "aic.signals.correlated",
        correlation_id,
        {
            "incidents": len(report.incidents),
            "openCount": report.open_count,
            "sev1Count": report.sev1_count,
            "totalValueAtRisk": str(report.total_value_at_risk),
        },
        severity=_report_severity(report),
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/aic/analyze")
async def analyze(
    batch: SignalBatch,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(batch, correlation_id)
    await _store.save(report)
    _publisher.emit(
        "aic.report.generated",
        correlation_id,
        {
            "incidents": len(report.incidents),
            "openCount": report.open_count,
            "sev1Count": report.sev1_count,
            "reviews": len(report.reviews),
            "totalValueAtRisk": str(report.total_value_at_risk),
        },
        severity=_report_severity(report),
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/aic/report")
async def report(
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    batch = await _upstream.signals(correlation_id)
    result = _engine.analyze(batch, correlation_id)
    await _store.save(result)
    _publisher.emit(
        "aic.report.generated",
        correlation_id,
        {
            "incidents": len(result.incidents),
            "openCount": result.open_count,
            "sev1Count": result.sev1_count,
            "reviews": len(result.reviews),
            "totalValueAtRisk": str(result.total_value_at_risk),
            "source": "upstream",
        },
        severity=_report_severity(result),
    )
    return result.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/aic/incidents")
async def incidents(
    limit: int = Query(default=50, ge=1, le=200),
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    await require_auth()
    correlation_id = _correlation_id(x_correlation_id)
    items = _store.recent_incidents(limit)
    return {
        "correlationId": correlation_id,
        "count": len(items),
        "incidents": items,
    }


# ---- Optional GraphQL mount (lazy; never breaks REST) --------------------
try:
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover - optional dependency
    _LOG.info("graphql_disabled: %s", _exc)


__all__: List[str] = ["app"]
