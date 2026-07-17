"""FastAPI application for Capacity & Scaling Intelligence (Omega 20 #13).

Read-only / propose-only. Ingests a capacity snapshot (workloads + node pools),
supplied in the body or pulled from the metrics API, and returns LICK-signed
intelligence: workload headroom, HPA recommendations, node-pool saturation
status + forecasts, and PROPOSE-ONLY scale/tune/rightsize runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import CapacityEngine
from .events import EventPublisher
from .headroom import analyze_headroom, recommend_hpa
from .models import CapacitySnapshot, NodePool, WorkloadUsage
from .nodepools import analyze_node_pools
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.cap.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = CapacityEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Capacity & Scaling Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only capacity intelligence: workload headroom, HPA "
        "sizing, node-pool saturation status + forecasting, scale proposals."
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
    workloads: List[WorkloadUsage] = Field(default_factory=list)
    node_pools: List[NodePool] = Field(default_factory=list, alias="nodePools")

    model_config = {"populate_by_name": True}


class WorkloadsBody(BaseModel):
    workloads: List[WorkloadUsage] = Field(default_factory=list)


class NodePoolsBody(BaseModel):
    node_pools: List[NodePool] = Field(default_factory=list, alias="nodePools")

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


@app.post("/api/v1/capacity/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = CapacitySnapshot(workloads=body.workloads, nodePools=body.node_pools)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "cap.report",
        cid,
        {
            "workloadCount": report.workload_count,
            "nodePoolCount": report.node_pool_count,
            "allPoolsHealthy": report.all_pools_healthy,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_pools_healthy else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/capacity/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "cap.report",
        cid,
        {"workloadCount": report.workload_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/capacity/headroom")
async def headroom(
    body: WorkloadsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = analyze_headroom(body.workloads, settings)
    payload = {
        "correlationId": cid,
        "headroom": [h.model_dump(mode="json", by_alias=True) for h in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/capacity/hpa")
async def hpa(
    body: WorkloadsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = recommend_hpa(body.workloads, settings)
    payload = {
        "correlationId": cid,
        "hpaRecommendations": [
            r.model_dump(mode="json", by_alias=True) for r in result
        ],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/capacity/nodepools")
async def nodepools(
    body: NodePoolsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    statuses, forecasts = analyze_node_pools(body.node_pools, settings)
    payload = {
        "correlationId": cid,
        "nodePools": [s.model_dump(mode="json", by_alias=True) for s in statuses],
        "forecasts": [f.model_dump(mode="json", by_alias=True) for f in forecasts],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
