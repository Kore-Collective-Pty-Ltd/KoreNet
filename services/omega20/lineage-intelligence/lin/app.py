"""FastAPI application for the Data Lineage Intelligence service.

Read-only observability + propose-only remediation. Endpoints compute a
LICK-signed lineage report from a supplied (or upstream-pulled) inventory,
persist it append-only, and emit a ``lin.report`` event. No endpoint executes
runbooks or mutates financial or settlement state.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header
from fastapi.responses import JSONResponse

from .config import get_settings
from .engine import LineageEngine
from .events import REPORT_EVENT_TYPE, EventPublisher
from .graph import build_graph
from .models import ImpactRequest, LineageInventory, LineageReport
from .persistence import get_store
from .security import (
    JwtVerifier,
    LickSigner,
    SecurityError,
    new_correlation_id,
)
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_settings = get_settings()
configure_telemetry(_settings)

_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = LineageEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store(_settings)


def _correlation_id(supplied: Optional[str]) -> str:
    if supplied and supplied.strip():
        return supplied.strip()
    return new_correlation_id()


async def _lifespan(app: FastAPI):
    await _store.start()
    try:
        yield
    finally:
        await _store.stop()
        _publisher.close()


app = FastAPI(
    title="KoreNet Data Lineage Intelligence",
    version=_settings.service_version,
    description=(
        "End-to-end lineage graph, impact analysis and orphan-dataset "
        "detection. Read-only observability with propose-only runbooks."
    ),
    lifespan=_lifespan,
)
instrument_fastapi(app)


def require_auth(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    token: Optional[str] = None
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
        else:
            token = authorization.strip()
    return _verifier.verify(token)


@app.exception_handler(SecurityError)
async def _security_error_handler(request, exc: SecurityError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(
        error_code=exc.code,
        message=exc.message,
        correlation_id=correlation_id,
        severity="HIGH",
        component="lineage-intelligence.security",
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "code": exc.code,
            "message": exc.message,
            "correlationId": correlation_id,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_error_handler(request, exc: UpstreamError) -> JSONResponse:
    correlation_id = _correlation_id(request.headers.get("X-Correlation-Id"))
    _publisher.route_error(
        error_code=exc.code,
        message=exc.message,
        correlation_id=correlation_id,
        severity="HIGH",
        component="lineage-intelligence.upstream",
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "code": exc.code,
            "message": exc.message,
            "correlationId": correlation_id,
        },
    )


async def _persist_and_emit(report: LineageReport) -> None:
    await _store.save(report)
    severity = "HIGH" if report.failing_count > 0 else "LOW"
    _publisher.emit(
        REPORT_EVENT_TYPE,
        report.correlation_id,
        {
            "assetCount": report.asset_count,
            "edgeCount": report.edge_count,
            "orphanCount": report.orphan_count,
            "failingCount": report.failing_count,
            "gapCount": len(report.gaps),
            "proposalCount": len(report.proposals),
            "allAssetsReady": report.all_assets_ready,
        },
        severity=severity,
    )


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": _settings.service_name,
        "version": _settings.service_version,
    }


@app.get("/readyz")
async def readyz() -> Dict[str, Any]:
    return {
        "status": "ready",
        "service": _settings.service_name,
        "version": _settings.service_version,
        "lickSigning": _signer.enabled,
        "lickKeyId": _signer.key_id if _signer.enabled else None,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


@app.post("/api/v1/lineage/analyze")
async def analyze(
    body: LineageInventory,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    report = _engine.analyze(body, correlation_id)
    await _persist_and_emit(report)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/lineage/report")
async def report(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    inventory = _upstream.snapshot(correlation_id)
    result = _engine.analyze(inventory, correlation_id)
    await _persist_and_emit(result)
    return result.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/lineage/graph")
async def graph(
    body: LineageInventory,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    built = build_graph(body, _settings)
    present = {a.asset_id for a in body.assets}
    edges: List[Dict[str, Any]] = []
    for edge in body.edges:
        edges.append(
            {
                "upstream": edge.upstream,
                "downstream": edge.downstream,
                "job": edge.job,
                "dangling": (
                    edge.upstream not in present or edge.downstream not in present
                ),
            }
        )
    return {
        "correlationId": correlation_id,
        "assetCount": len(body.assets),
        "edgeCount": built.edge_count,
        "orphanCount": built.orphan_count,
        "assets": [a.model_dump(mode="json", by_alias=True) for a in built.assets],
        "edges": edges,
    }


@app.post("/api/v1/lineage/impact")
async def impact(
    body: ImpactRequest,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: Dict[str, Any] = Depends(require_auth),
) -> Dict[str, Any]:
    correlation_id = _correlation_id(x_correlation_id)
    built = build_graph(body.inventory, _settings)
    wanted = set(body.asset_ids)
    results: List[Dict[str, Any]] = []
    for asset in built.assets:
        if wanted and asset.asset_id not in wanted:
            continue
        node = built.nodes[asset.asset_id]
        results.append(
            {
                "assetId": asset.asset_id,
                "downstreamImpact": asset.downstream_impact,
                "upstreamDepth": asset.upstream_depth,
                "immediateDownstream": sorted(node.downstream_ids),
                "isSinglePoint": asset.is_single_point,
                "isOrphan": asset.is_orphan,
                "status": asset.status.value,
            }
        )
    return {
        "correlationId": correlation_id,
        "assetCount": len(built.assets),
        "impacts": results,
    }


def _mount_graphql() -> None:
    try:  # pragma: no cover - depends on optional Strawberry dependency
        from strawberry.fastapi import GraphQLRouter

        from .graphql_schema import build_schema

        schema = build_schema()
        if schema is not None:
            app.include_router(GraphQLRouter(schema), prefix="/graphql")
    except Exception:  # pragma: no cover
        pass


_mount_graphql()
