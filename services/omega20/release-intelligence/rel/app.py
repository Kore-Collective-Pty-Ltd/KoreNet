"""FastAPI application for Release Train Intelligence (Omega 20 #20).

Read-only / propose-only. Ingests a release train (services with pending
changes), supplied in the body or pulled from the release source, and returns
LICK-signed intelligence: per-service tests/dependencies/freeze/blockers/
approvals readiness scoring, change-collision detection across shared
interfaces, and PROPOSE-ONLY schedule-train / hold-service / resolve-collision /
extend-freeze runbooks that NEVER execute.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .checks import detect_collisions, score_services
from .config import get_settings
from .engine import ReleaseEngine
from .events import EventPublisher
from .models import ReleaseTrain, ServiceRelease
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.rel.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = ReleaseEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Release Train Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only release-train intelligence: per-service "
        "readiness scoring (tests, dependencies, freeze windows, blockers, "
        "approvals), change-collision detection across shared interfaces, and "
        "PROPOSE-ONLY schedule/hold/resolve/extend runbooks."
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


class TrainBody(BaseModel):
    name: str = ""
    scheduledAt: str = ""
    platformFreeze: bool = False
    services: List[ServiceRelease] = Field(default_factory=list)


class ServicesBody(BaseModel):
    services: List[ServiceRelease] = Field(default_factory=list)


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


@app.post("/api/v1/releasetrain/analyze")
async def analyze(
    body: TrainBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    train = ReleaseTrain(
        name=body.name or "unscheduled",
        scheduledAt=body.scheduledAt,
        platformFreeze=body.platformFreeze,
        services=body.services,
    )
    report = _engine.analyze(train, cid)
    await _store.save(report)
    _publisher.emit(
        "rel.report",
        cid,
        {
            "train": report.train,
            "serviceCount": report.service_count,
            "allServicesReady": report.all_services_ready,
            "blockedCount": report.blocked_count,
            "collisionCount": report.collision_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_services_ready else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/releasetrain/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    train = await _upstream.train(cid)
    report = _engine.analyze(train, cid)
    await _store.save(report)
    _publisher.emit(
        "rel.report",
        cid,
        {"train": report.train, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/releasetrain/score")
async def score(
    body: ServicesBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = score_services(body.services, settings)
    payload = {
        "correlationId": cid,
        "services": [s.model_dump(mode="json", by_alias=True) for s in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/releasetrain/collisions")
async def collisions(
    body: ServicesBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    found = detect_collisions(body.services, settings)
    payload = {
        "correlationId": cid,
        "collisions": [c.model_dump(mode="json", by_alias=True) for c in found],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
