"""KoreNet Omega 10 — Settlement Intelligence Engine FastAPI surface.

Read-only HTTP + GraphQL + MCP-backing API. Never executes settlement state
changes; proposes gated runbooks only. Every authoritative output is
LICK-signed, carries a correlationId, and emits a structured event. Errors
are routed to `korenet-settlement-errors`.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sie import SERVICE_NAME, __version__
from sie.config import get_settings
from sie.engine import IntelligenceEngine
from sie.events import EventPublisher
from sie.models import ObservabilitySnapshot
from sie.persistence import Repository
from sie.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from sie.telemetry import init_telemetry
from sie.upstream import UpstreamClient, UpstreamError

settings = get_settings()

# Component singletons (populated in lifespan).
_state: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    events = EventPublisher(settings)
    upstream = UpstreamClient(settings, events)
    repository = Repository(settings, events)
    await repository.start()
    signer = LickSigner(settings)
    engine = IntelligenceEngine(settings, events, upstream, repository, signer)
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
        "sie.service.started",
        new_correlation_id(),
        {
            "version": __version__,
            "persistenceBackend": repository.backend,
            "modelLoaded": engine.model_loaded,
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
    title="KoreNet Omega 10 — Settlement Intelligence Engine",
    version=__version__,
    description=(
        "Read-only settlement intelligence: certainty scoring, outcome "
        "prediction, reconciliation break intelligence, exception clustering, "
        "SLA breach forecasting, and liquidity-at-risk. Proposes gated runbooks "
        "only; never executes settlement state changes."
    ),
    lifespan=lifespan,
)

metrics = init_telemetry(settings, app)


# --------------------------------------------------------------------------
# Auth dependency (Q.U.E.S.T.)
# --------------------------------------------------------------------------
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


# --------------------------------------------------------------------------
# Health / readiness
# --------------------------------------------------------------------------
@app.get("/healthz", include_in_schema=False)
@app.get("/health", include_in_schema=False)
async def health():
    return {"status": "healthy", "service": SERVICE_NAME, "version": __version__}


@app.get("/readyz", include_in_schema=False)
async def readyz():
    engine: IntelligenceEngine = _state.get("engine")
    repository: Repository = _state.get("repository")
    if engine is None or repository is None:
        return JSONResponse(status_code=503, content={"status": "not ready"})
    return {
        "status": "ready",
        "service": SERVICE_NAME,
        "persistenceBackend": repository.backend,
        "modelLoaded": engine.model_loaded,
        "upstreamConfigured": settings.korenet_api_base_url is not None,
    }


@app.get("/metrics/summary", include_in_schema=False)
async def metrics_summary():
    return metrics.snapshot


# --------------------------------------------------------------------------
# Intelligence API (v1)
# --------------------------------------------------------------------------
async def _analyze(window: str, correlation_id: str, persist: bool):
    engine: IntelligenceEngine = _state["engine"]
    events: EventPublisher = _state["events"]
    started = time.perf_counter()
    try:
        report = await engine.analyze_window(window, correlation_id, persist=persist)
    except UpstreamError as exc:
        metrics.record_error(exc.code)
        raise HTTPException(
            status_code=exc.http_status,
            detail={
                "error": exc.code,
                "message": exc.message,
                "correlationId": correlation_id,
            },
        )
    except SecurityError as exc:
        metrics.record_error(exc.code)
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
            correlation_id,
            "SIE_ANALYZE_FAILED",
            f"analyze failed: {exc}",
            context={"window": window},
        )
        metrics.record_error("SIE_ANALYZE_FAILED")
        raise HTTPException(
            status_code=500,
            detail={"error": "SIE_ANALYZE_FAILED", "correlationId": correlation_id},
        )
    metrics.record_report((time.perf_counter() - started) * 1000.0, window)
    return report


@app.get("/api/v1/sie/report", tags=["intelligence"])
async def get_report(
    window: str = Query(..., min_length=1),
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Full settlement intelligence report for a window."""
    report = await _analyze(window, correlation_id, persist)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/sie/scores", tags=["intelligence"])
async def get_scores(
    window: str = Query(..., min_length=1),
    band: Optional[str] = Query(None, pattern="^(HIGH|MEDIUM|LOW)$"),
    attention_only: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Certainty scores for the pending queue, optionally filtered."""
    report = await _analyze(window, correlation_id, persist=False)
    scores = report.outcome.scores if report.outcome else []
    if band:
        scores = [s for s in scores if s.band == band]
    if attention_only:
        scores = [s for s in scores if s.requires_attention]
    return {
        "window": window,
        "correlationId": correlation_id,
        "count": len(scores),
        "scores": [s.model_dump(mode="json", by_alias=True) for s in scores],
    }


@app.get("/api/v1/sie/sla-forecast", tags=["intelligence"])
async def get_sla_forecast(
    window: str = Query(..., min_length=1),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze(window, correlation_id, persist=False)
    return (
        report.sla_forecast.model_dump(mode="json", by_alias=True)
        if report.sla_forecast
        else {}
    )


@app.get("/api/v1/sie/liquidity-at-risk", tags=["intelligence"])
async def get_liquidity_at_risk(
    window: str = Query(..., min_length=1),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze(window, correlation_id, persist=False)
    return (
        report.liquidity_at_risk.model_dump(mode="json", by_alias=True)
        if report.liquidity_at_risk
        else {}
    )


@app.get("/api/v1/sie/reconciliation", tags=["intelligence"])
async def get_reconciliation(
    window: str = Query(..., min_length=1),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze(window, correlation_id, persist=False)
    return (
        report.reconciliation.model_dump(mode="json", by_alias=True)
        if report.reconciliation
        else {}
    )


@app.get("/api/v1/sie/exceptions", tags=["intelligence"])
async def get_exceptions(
    window: str = Query(..., min_length=1),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze(window, correlation_id, persist=False)
    return (
        report.exceptions.model_dump(mode="json", by_alias=True)
        if report.exceptions
        else {}
    )


@app.get("/api/v1/sie/runbooks", tags=["runbooks"])
async def get_runbook_proposals(
    window: str = Query(..., min_length=1),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """PROPOSE-ONLY gated runbooks. Execution requires runbooks_execute + phrase."""
    report = await _analyze(window, correlation_id, persist=False)
    return {
        "window": window,
        "correlationId": correlation_id,
        "note": "Proposals only. SIE never executes settlement state changes.",
        "proposals": report.recommended_runbooks,
    }


@app.post("/api/v1/sie/analyze", tags=["intelligence"])
async def analyze_snapshot(
    snapshot: ObservabilitySnapshot,
    persist: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Analyze a caller-supplied observability snapshot (no upstream call).

    Useful for backtesting, what-if simulation, and offline scoring. Never
    fabricates data — it scores exactly what the caller supplies.
    """
    engine: IntelligenceEngine = _state["engine"]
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
            correlation_id, "SIE_ANALYZE_SNAPSHOT_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "SIE_ANALYZE_SNAPSHOT_FAILED",
                "correlationId": correlation_id,
            },
        )
    metrics.record_report((time.perf_counter() - started) * 1000.0, snapshot.window)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/sie/history", tags=["intelligence"])
async def get_history(
    window: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=200),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {"reports": await repository.recent_reports(window, limit)}


@app.get("/api/v1/sie/settlement/{settlement_id}/history", tags=["intelligence"])
async def get_settlement_history(
    settlement_id: str,
    limit: int = Query(50, ge=1, le=500),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {
        "settlementId": settlement_id,
        "history": await repository.settlement_history(settlement_id, limit),
    }


# --------------------------------------------------------------------------
# GraphQL (optional surface — import-guarded so a strawberry/env skew never
# takes down the core REST intelligence API).
# --------------------------------------------------------------------------
try:
    from sie.graphql_schema import schema as graphql_schema
    from strawberry.fastapi import GraphQLRouter

    async def _graphql_context() -> Dict[str, Any]:
        return {
            "engine": _state.get("engine"),
            "repository": _state.get("repository"),
        }

    graphql_app = GraphQLRouter(graphql_schema, context_getter=_graphql_context)
    app.include_router(graphql_app, prefix="/graphql")
except Exception:  # strawberry optional / env skew
    pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.health_port)
