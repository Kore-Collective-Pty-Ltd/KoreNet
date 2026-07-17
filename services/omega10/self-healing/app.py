"""KoreNet Omega 10 — Self-Healing Infrastructure FastAPI surface.

Read-only + propose-only HTTP + GraphQL API. Detects, diagnoses, and proposes
gated remediation runbooks; never mutates cluster or settlement state. Every
authoritative output is LICK-signed, carries a correlationId, and emits a
structured event. Errors route to `korenet-infrastructure-errors`.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from shi import SERVICE_NAME, __version__
from shi.config import get_settings
from shi.engine import SelfHealingEngine
from shi.events import EventPublisher
from shi.models import PlatformSnapshot
from shi.persistence import Repository
from shi.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from shi.telemetry import init_telemetry
from shi.upstream import UpstreamClient, UpstreamError

settings = get_settings()
_state: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    events = EventPublisher(settings)
    upstream = UpstreamClient(settings, events)
    repository = Repository(settings, events)
    await repository.start()
    signer = LickSigner(settings)
    engine = SelfHealingEngine(settings, events, upstream, repository, signer)
    verifier = JwtVerifier(settings)

    _state.update(
        events=events,
        upstream=upstream,
        repository=repository,
        signer=signer,
        engine=engine,
        verifier=verifier,
    )
    events.emit(
        "shi.service.started",
        new_correlation_id(),
        {
            "version": __version__,
            "persistenceBackend": repository.backend,
            "authEnforced": verifier.enforced,
            "lickEnabled": signer.enabled,
        },
    )
    try:
        yield
    finally:
        await upstream.close()
        await repository.stop()
        events.close()


app = FastAPI(
    title="KoreNet Omega 10 — Self-Healing Infrastructure",
    version=__version__,
    description=(
        "Read-only platform-health intelligence: health scoring, anomaly "
        "detection, root-cause correlation, and PROPOSE-ONLY gated remediation "
        "runbooks. Never mutates cluster or settlement state."
    ),
    lifespan=lifespan,
)

metrics = init_telemetry(settings, app)


def get_claims(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    verifier: JwtVerifier = _state["verifier"]
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    try:
        return verifier.verify(token)
    except SecurityError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={"error": exc.code, "message": exc.message},
        )


def get_correlation_id(x_correlation_id: Optional[str] = Header(default=None)) -> str:
    return x_correlation_id or new_correlation_id()


@app.get("/healthz", include_in_schema=False)
@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "healthy", "service": SERVICE_NAME, "version": __version__}


@app.get("/readyz", include_in_schema=False)
async def readyz():
    engine = _state.get("engine")
    repository: Repository = _state.get("repository")
    if engine is None or repository is None:
        return JSONResponse(status_code=503, content={"status": "not ready"})
    return {
        "status": "ready",
        "service": SERVICE_NAME,
        "persistenceBackend": repository.backend,
        "upstreamConfigured": settings.health_api_base_url is not None,
    }


@app.get("/metrics/summary", include_in_schema=False)
async def metrics_summary():
    return metrics.snapshot


async def _analyze_now(correlation_id: str, persist: bool):
    engine: SelfHealingEngine = _state["engine"]
    events: EventPublisher = _state["events"]
    started = time.perf_counter()
    try:
        report = await engine.analyze_now(correlation_id, persist=persist)
    except (UpstreamError, SecurityError) as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={
                "error": exc.code,
                "message": exc.message,
                "correlationId": correlation_id,
            },
        )
    except Exception as exc:
        events.route_error(
            correlation_id, "SHI_ANALYZE_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={"error": "SHI_ANALYZE_FAILED", "correlationId": correlation_id},
        )
    unhealthy = sum(
        1 for s in report.services if s.state.value in ("UNHEALTHY", "CRITICAL")
    )
    metrics.record_report((time.perf_counter() - started) * 1000.0, unhealthy)
    return report


@app.get("/api/v1/shi/report", tags=["self-healing"])
async def get_report(
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Full platform self-healing health report (reads upstream health API)."""
    report = await _analyze_now(correlation_id, persist)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/shi/services", tags=["self-healing"])
async def get_services(
    attention_only: bool = Query(False),
    state: Optional[str] = Query(
        None, pattern="^(HEALTHY|DEGRADED|UNHEALTHY|CRITICAL|UNKNOWN)$"
    ),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    services = report.services
    if state:
        services = [s for s in services if s.state.value == state]
    if attention_only:
        services = [s for s in services if s.requires_attention]
    return {
        "correlationId": correlation_id,
        "count": len(services),
        "services": [s.model_dump(mode="json", by_alias=True) for s in services],
    }


@app.get("/api/v1/shi/root-causes", tags=["self-healing"])
async def get_root_causes(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "rootCauses": [
            f.model_dump(mode="json", by_alias=True) for f in report.root_causes
        ],
    }


@app.get("/api/v1/shi/remediations", tags=["remediation"])
async def get_remediations(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """PROPOSE-ONLY gated remediation runbooks. Execution needs runbooks_execute + phrase."""
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "note": "Proposals only. SHI never mutates cluster or settlement state.",
        "remediations": [
            r.model_dump(mode="json", by_alias=True) for r in report.remediations
        ],
    }


@app.post("/api/v1/shi/analyze", tags=["self-healing"])
async def analyze_snapshot(
    snapshot: PlatformSnapshot,
    persist: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Analyze a caller-supplied platform snapshot (no upstream call)."""
    engine: SelfHealingEngine = _state["engine"]
    events: EventPublisher = _state["events"]
    started = time.perf_counter()
    try:
        report = await engine.analyze_snapshot(
            snapshot, correlation_id, persist=persist
        )
    except SecurityError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={
                "error": exc.code,
                "message": exc.message,
                "correlationId": correlation_id,
            },
        )
    except Exception as exc:
        events.route_error(
            correlation_id, "SHI_ANALYZE_SNAPSHOT_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "SHI_ANALYZE_SNAPSHOT_FAILED",
                "correlationId": correlation_id,
            },
        )
    unhealthy = sum(
        1 for s in report.services if s.state.value in ("UNHEALTHY", "CRITICAL")
    )
    metrics.record_report((time.perf_counter() - started) * 1000.0, unhealthy)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/shi/history", tags=["self-healing"])
async def get_history(
    limit: int = Query(20, ge=1, le=200),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {"reports": await repository.recent_reports(limit)}


@app.get("/api/v1/shi/service/{service}/history", tags=["self-healing"])
async def get_service_history(
    service: str,
    limit: int = Query(50, ge=1, le=500),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {
        "service": service,
        "history": await repository.service_history(service, limit),
    }


# GraphQL (optional surface — import-guarded).
try:
    from shi.graphql_schema import schema as graphql_schema
    from strawberry.fastapi import GraphQLRouter

    async def _graphql_context() -> Dict[str, Any]:
        return {"engine": _state.get("engine"), "repository": _state.get("repository")}

    graphql_app = GraphQLRouter(graphql_schema, context_getter=_graphql_context)
    app.include_router(graphql_app, prefix="/graphql")
except Exception:
    pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.health_port)
