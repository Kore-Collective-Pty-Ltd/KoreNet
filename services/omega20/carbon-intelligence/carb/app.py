"""FastAPI application for Carbon / Sustainability Intelligence (Omega 20 #19).

Read-only / propose-only. Ingests a carbon snapshot (workloads + regions),
supplied in the body or pulled from the metrics API, and returns LICK-signed
intelligence: per-workload energy + kgCO2e footprints, carbon-aware region
recommendations, and PROPOSE-ONLY reschedule/rightsize/review runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .carbon import compute_footprints, recommend_regions
from .config import get_settings
from .engine import CarbonEngine
from .events import EventPublisher
from .models import CarbonSnapshot, Region, Workload
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.carb.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = CarbonEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Carbon / Sustainability Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only carbon intelligence: per-workload energy + "
        "kgCO2e footprints, carbon-aware region recommendations, reschedule "
        "proposals."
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
    workloads: List[Workload] = Field(default_factory=list)
    regions: List[Region] = Field(default_factory=list)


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


@app.post("/api/v1/carbon/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = CarbonSnapshot(workloads=body.workloads, regions=body.regions)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "carb.report",
        cid,
        {
            "workloadCount": report.workload_count,
            "totalKgCo2e": str(report.total_kg_co2e),
            "potentialSavingKgCo2e": str(report.potential_saving_kg_co2e),
            "proposalCount": len(report.proposals),
        },
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/carbon/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "carb.report",
        cid,
        {"workloadCount": report.workload_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/carbon/footprint")
async def footprint(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = CarbonSnapshot(workloads=body.workloads, regions=body.regions)
    result = compute_footprints(snapshot, settings)
    payload = {
        "correlationId": cid,
        "footprints": [f.model_dump(mode="json", by_alias=True) for f in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/carbon/recommendations")
async def recommendations(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = CarbonSnapshot(workloads=body.workloads, regions=body.regions)
    result = recommend_regions(snapshot, settings)
    payload = {
        "correlationId": cid,
        "recommendations": [r.model_dump(mode="json", by_alias=True) for r in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
