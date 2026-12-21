"""FastAPI application for Data Residency & Sovereignty Intelligence (Omega 20 #18).

Read-only sovereignty intelligence:
  * POST /api/v1/residency/analyze  — score a caller-supplied snapshot.
  * GET  /api/v1/residency/report   — pull a snapshot from the upstream catalog
                                      and score it (fail-closed if unconfigured).
  * POST /api/v1/residency/score    — score a single data asset.
  * GET  /health, GET /readyz       — liveness / readiness.
  * /graphql                        — GraphQL query surface.

Every authoritative response is LICK-signed. The service NEVER migrates data,
blocks a flow, or attaches a policy — it PROPOSES gated runbooks only.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .engine import ResidencyEngine
from .events import EventPublisher
from .models import DataAsset, ResidencySnapshot
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = ResidencyEngine(settings, _signer)
_upstream = UpstreamClient(settings)
_store = get_store(settings)


class SnapshotBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    assets: List[DataAsset] = Field(default_factory=list)


def _bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_telemetry(settings)
    if _store.enabled:
        await _store.start()
    _publisher.emit(
        "res.service.started",
        new_correlation_id(),
        {
            "version": settings.version,
            "authEnforced": _verifier.enforced,
            "lickEnabled": _signer.enabled,
            "persistence": _store.enabled,
            "upstreamConfigured": _upstream.configured,
        },
    )
    try:
        yield
    finally:
        if _store.enabled:
            await _store.stop()
        _publisher.close()


app = FastAPI(
    title="KoreNet Omega20 — Data Residency & Sovereignty Intelligence",
    version=settings.version,
    lifespan=lifespan,
)
instrument_fastapi(app)


@app.exception_handler(SecurityError)
async def _security_handler(request: Request, exc: SecurityError) -> JSONResponse:
    cid = request.headers.get("X-Correlation-Id", new_correlation_id())
    _publisher.route_error(
        cid, exc.code, exc.message, severity="HIGH", context={"path": request.url.path}
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={"error": {"code": exc.code, "message": exc.message}},
        headers={"X-Correlation-Id": cid},
    )


@app.exception_handler(UpstreamError)
async def _upstream_handler(request: Request, exc: UpstreamError) -> JSONResponse:
    cid = request.headers.get("X-Correlation-Id", new_correlation_id())
    _publisher.route_error(
        cid, exc.code, exc.message, severity="HIGH", context={"path": request.url.path}
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={"error": {"code": exc.code, "message": exc.message}},
        headers={"X-Correlation-Id": cid},
    )


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "service": settings.service_name,
        "version": settings.version,
    }


@app.get("/readyz")
async def readyz() -> dict:
    return {
        "status": "ready",
        "lickEnabled": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "upstreamConfigured": _upstream.configured,
        "persistence": _store.enabled,
    }


@app.post("/api/v1/residency/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> JSONResponse:
    cid = x_correlation_id or new_correlation_id()
    _verifier.verify(_bearer(authorization))
    snapshot = ResidencySnapshot(assets=body.assets)
    report = _engine.analyze(snapshot, cid)
    if _store.enabled:
        await _store.save(report)
    _publisher.emit(
        "res.report.generated",
        cid,
        {
            "assetCount": report.asset_count,
            "violationCount": report.violation_count,
            "allAssetsCompliant": report.all_assets_compliant,
            "proposals": len(report.proposals),
        },
        severity="MEDIUM" if report.violation_count else "LOW",
    )
    return JSONResponse(
        content=report.model_dump(mode="json", by_alias=True),
        headers={"X-Correlation-Id": cid},
    )


@app.get("/api/v1/residency/report")
async def report(
    x_correlation_id: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> JSONResponse:
    cid = x_correlation_id or new_correlation_id()
    _verifier.verify(_bearer(authorization))
    snapshot = await _upstream.snapshot(cid)
    result = _engine.analyze(snapshot, cid)
    if _store.enabled:
        await _store.save(result)
    _publisher.emit(
        "res.report.generated",
        cid,
        {
            "assetCount": result.asset_count,
            "violationCount": result.violation_count,
            "allAssetsCompliant": result.all_assets_compliant,
            "source": "upstream",
        },
        severity="MEDIUM" if result.violation_count else "LOW",
    )
    return JSONResponse(
        content=result.model_dump(mode="json", by_alias=True),
        headers={"X-Correlation-Id": cid},
    )


@app.post("/api/v1/residency/score")
async def score(
    asset: DataAsset,
    x_correlation_id: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> JSONResponse:
    cid = x_correlation_id or new_correlation_id()
    _verifier.verify(_bearer(authorization))
    report = _engine.analyze(ResidencySnapshot(assets=[asset]), cid)
    return JSONResponse(
        content=report.model_dump(mode="json", by_alias=True),
        headers={"X-Correlation-Id": cid},
    )


try:
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception:  # pragma: no cover - GraphQL optional at runtime
    pass
