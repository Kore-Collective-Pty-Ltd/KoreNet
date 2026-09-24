"""KoreNet Omega 10 — Treasury Operating System FastAPI surface.

Read-only + propose-only HTTP + GraphQL API. Computes treasury positions,
liquidity coverage, funding-gap forecasts, and concentration risk, and proposes
gated funding runbooks. Performs NO financial execution. Every authoritative
output is LICK-signed, carries a correlationId, and emits a structured event.
Errors route to `korenet-settlement-errors`.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from tos import SERVICE_NAME, __version__
from tos.config import get_settings
from tos.engine import TreasuryEngine
from tos.events import EventPublisher
from tos.models import TreasurySnapshot
from tos.persistence import Repository
from tos.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from tos.telemetry import init_telemetry
from tos.upstream import UpstreamClient, UpstreamError

settings = get_settings()
_state: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    events = EventPublisher(settings)
    upstream = UpstreamClient(settings, events)
    repository = Repository(settings, events)
    await repository.start()
    signer = LickSigner(settings)
    engine = TreasuryEngine(settings, events, upstream, repository, signer)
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
        "tos.service.started",
        new_correlation_id(),
        {
            "version": __version__,
            "persistenceBackend": repository.backend,
            "baseCurrency": settings.base_currency,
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
    title="KoreNet Omega 10 — Treasury Operating System",
    version=__version__,
    description=(
        "Read-only, shadow-mode treasury intelligence: net positions, liquidity "
        "coverage, funding-gap forecasting, and concentration risk, with "
        "PROPOSE-ONLY gated funding runbooks. Performs no financial execution."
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
        "baseCurrency": settings.base_currency,
        "upstreamConfigured": settings.treasury_api_base_url is not None,
    }


@app.get("/metrics/summary", include_in_schema=False)
async def metrics_summary():
    return metrics.snapshot


async def _analyze_now(correlation_id: str, persist: bool):
    engine: TreasuryEngine = _state["engine"]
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
            correlation_id, "TOS_ANALYZE_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={"error": "TOS_ANALYZE_FAILED", "correlationId": correlation_id},
        )
    metrics.record_report((time.perf_counter() - started) * 1000.0)
    return report


@app.get("/api/v1/tos/report", tags=["treasury"])
async def get_report(
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Full treasury report (reads the upstream treasury snapshot)."""
    report = await _analyze_now(correlation_id, persist)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/tos/positions", tags=["treasury"])
async def get_positions(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "baseCurrency": report.base_currency,
        "positions": [
            p.model_dump(mode="json", by_alias=True) for p in report.positions
        ],
    }


@app.get("/api/v1/tos/liquidity-coverage", tags=["treasury"])
async def get_liquidity_coverage(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return (
        report.liquidity_coverage.model_dump(mode="json", by_alias=True)
        if report.liquidity_coverage
        else {}
    )


@app.get("/api/v1/tos/funding-gaps", tags=["treasury"])
async def get_funding_gaps(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "fundingGaps": [
            g.model_dump(mode="json", by_alias=True) for g in report.funding_gaps
        ],
    }


@app.get("/api/v1/tos/concentration", tags=["treasury"])
async def get_concentration(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "concentration": [
            c.model_dump(mode="json", by_alias=True) for c in report.concentration
        ],
    }


@app.get("/api/v1/tos/proposals", tags=["runbooks"])
async def get_proposals(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """PROPOSE-ONLY gated funding runbooks. Execution needs runbooks_execute + phrase."""
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "note": "Proposals only. TOS performs no financial execution.",
        "proposals": [
            p.model_dump(mode="json", by_alias=True) for p in report.proposals
        ],
    }


@app.post("/api/v1/tos/analyze", tags=["treasury"])
async def analyze_snapshot(
    snapshot: TreasurySnapshot,
    persist: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Analyze a caller-supplied treasury snapshot (backtest/what-if)."""
    engine: TreasuryEngine = _state["engine"]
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
            correlation_id, "TOS_ANALYZE_SNAPSHOT_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "TOS_ANALYZE_SNAPSHOT_FAILED",
                "correlationId": correlation_id,
            },
        )
    metrics.record_report((time.perf_counter() - started) * 1000.0)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/tos/history", tags=["treasury"])
async def get_history(
    limit: int = Query(20, ge=1, le=200),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {"reports": await repository.recent_reports(limit)}


# GraphQL (optional surface — import-guarded).
try:
    from strawberry.fastapi import GraphQLRouter
    from tos.graphql_schema import schema as graphql_schema

    async def _graphql_context() -> Dict[str, Any]:
        return {"repository": _state.get("repository")}

    graphql_app = GraphQLRouter(graphql_schema, context_getter=_graphql_context)
    app.include_router(graphql_app, prefix="/graphql")
except Exception:
    pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.health_port)
