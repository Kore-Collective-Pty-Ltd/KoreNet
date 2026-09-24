"""FastAPI application for Network Path Intelligence (Omega 20 #17).

Read-only / propose-only. Ingests a network snapshot (paths + NSG rules +
routes), supplied in the body or pulled from the topology API, and returns
LICK-signed intelligence: reachability/egress/latency per path, NSG/route
drift, and PROPOSE-ONLY open/block/tighten/fix runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import NetworkEngine
from .events import EventPublisher
from .models import NetworkPath, NetworkSnapshot, NsgRule, Route
from .paths import assess_paths, detect_drift
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.net.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = NetworkEngine(settings, _signer)
_upstream = UpstreamClient(settings)
_store = get_store(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(settings)
    try:
        await _store.start()
    except Exception as exc:  # pragma: no cover
        _LOG.warning("persistence unavailable: %s", exc)
    yield
    try:
        await _store.stop()
    finally:
        _publisher.close()


app = FastAPI(
    title="KoreNet Omega 20 — Network Path Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only network intelligence: reachability, NSG/UDR "
        "drift, egress exposure and latency-path analysis with PROPOSE-ONLY "
        "open/block/tighten/fix runbooks."
    ),
    lifespan=lifespan,
)
instrument_fastapi(app)


def _correlation_id(header_value: Optional[str]) -> str:
    return header_value or new_correlation_id()


async def require_auth(authorization: Optional[str] = Header(default=None)) -> dict:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return _verifier.verify(token)


class SnapshotBody(BaseModel):
    paths: List[NetworkPath] = Field(default_factory=list)
    nsg_rules: List[NsgRule] = Field(default_factory=list, alias="nsgRules")
    routes: List[Route] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class PathsBody(BaseModel):
    paths: List[NetworkPath] = Field(default_factory=list)


class DriftBody(BaseModel):
    nsg_rules: List[NsgRule] = Field(default_factory=list, alias="nsgRules")
    routes: List[Route] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


@app.exception_handler(SecurityError)
async def _security_handler(request: Request, exc: SecurityError):
    cid = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(cid, exc.code, exc.message, severity="HIGH")
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": cid,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_handler(request: Request, exc: UpstreamError):
    cid = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(cid, exc.code, exc.message, severity="MEDIUM")
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": cid,
        },
    )


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.version,
    }


@app.get("/readyz")
async def readyz():
    return {
        "status": "ready",
        "lickSigning": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


@app.post("/api/v1/network/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = NetworkSnapshot(
        paths=body.paths, nsgRules=body.nsg_rules, routes=body.routes
    )
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "net.report",
        cid,
        {
            "pathCount": report.path_count,
            "allPathsHealthy": report.all_paths_healthy,
            "failingCount": report.failing_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_paths_healthy else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/network/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "net.report",
        cid,
        {"pathCount": report.path_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/network/paths")
async def paths(
    body: PathsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_paths(body.paths, settings)
    payload = {
        "correlationId": cid,
        "paths": [s.model_dump(mode="json", by_alias=True) for s in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/network/drift")
async def drift(
    body: DriftBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    nsg_drift, route_drift = detect_drift(body.nsg_rules, body.routes)
    payload = {
        "correlationId": cid,
        "nsgDrift": nsg_drift,
        "routeDrift": route_drift,
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
