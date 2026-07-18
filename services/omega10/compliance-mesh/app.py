"""KoreNet Omega 10 — AI Compliance Mesh FastAPI surface.

Read-only + propose-only HTTP + GraphQL API. Screens parties (sanctions/PEP),
scores KYC completeness, runs transaction-monitoring rules, tracks regulatory
obligations, and proposes gated remediation runbooks. Makes NO compliance
decision and executes nothing. Every authoritative output is LICK-signed,
carries a correlationId, and emits a structured event. Errors route to
`korenet-compliance-errors`.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from acm import SERVICE_NAME, __version__
from acm.config import get_settings
from acm.engine import ComplianceEngine
from acm.events import EventPublisher
from acm.models import ComplianceSnapshot
from acm.persistence import Repository
from acm.security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from acm.telemetry import init_telemetry
from acm.upstream import UpstreamClient, UpstreamError
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

settings = get_settings()
_state: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    events = EventPublisher(settings)
    upstream = UpstreamClient(settings, events)
    repository = Repository(settings, events)
    await repository.start()
    signer = LickSigner(settings)
    engine = ComplianceEngine(settings, events, upstream, repository, signer)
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
        "acm.service.started",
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
    title="KoreNet Omega 10 — AI Compliance Mesh",
    version=__version__,
    description=(
        "Read-only, shadow-mode compliance intelligence: sanctions/PEP "
        "screening, KYC completeness, transaction-monitoring alerts, regulatory "
        "obligation tracking, and PROPOSE-ONLY remediation runbooks. Makes no "
        "compliance decision and executes nothing."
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
        "upstreamConfigured": settings.compliance_api_base_url is not None,
    }


@app.get("/metrics/summary", include_in_schema=False)
async def metrics_summary():
    return metrics.snapshot


async def _analyze_now(correlation_id: str, persist: bool):
    engine: ComplianceEngine = _state["engine"]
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
            correlation_id, "ACM_ANALYZE_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={"error": "ACM_ANALYZE_FAILED", "correlationId": correlation_id},
        )
    metrics.record_report(
        (time.perf_counter() - started) * 1000.0, len(report.monitoring_alerts)
    )
    return report


@app.get("/api/v1/acm/report", tags=["compliance"])
async def get_report(
    persist: bool = Query(True),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Full compliance report (reads the upstream compliance snapshot)."""
    report = await _analyze_now(correlation_id, persist)
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/acm/screening", tags=["compliance"])
async def get_screening(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "screeningHits": [
            h.model_dump(mode="json", by_alias=True) for h in report.screening_hits
        ],
    }


@app.get("/api/v1/acm/kyc-gaps", tags=["compliance"])
async def get_kyc_gaps(
    flagged_only: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    gaps = report.kyc_gaps
    if flagged_only:
        gaps = [g for g in gaps if g.flagged]
    return {
        "correlationId": correlation_id,
        "kycGaps": [g.model_dump(mode="json", by_alias=True) for g in gaps],
    }


@app.get("/api/v1/acm/monitoring", tags=["compliance"])
async def get_monitoring(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "monitoringAlerts": [
            a.model_dump(mode="json", by_alias=True) for a in report.monitoring_alerts
        ],
    }


@app.get("/api/v1/acm/obligations", tags=["compliance"])
async def get_obligations(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "obligations": [
            o.model_dump(mode="json", by_alias=True) for o in report.obligations
        ],
    }


@app.get("/api/v1/acm/proposals", tags=["runbooks"])
async def get_proposals(
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """PROPOSE-ONLY gated remediation runbooks. Execution needs runbooks_execute + phrase."""
    report = await _analyze_now(correlation_id, persist=False)
    return {
        "correlationId": correlation_id,
        "note": "Proposals only. ACM makes no compliance decision and executes nothing.",
        "proposals": [
            p.model_dump(mode="json", by_alias=True) for p in report.proposals
        ],
    }


@app.post("/api/v1/acm/analyze", tags=["compliance"])
async def analyze_snapshot(
    snapshot: ComplianceSnapshot,
    persist: bool = Query(False),
    correlation_id: str = Depends(get_correlation_id),
    claims: Dict[str, Any] = Depends(get_claims),
):
    """Analyze a caller-supplied compliance snapshot (backtest/what-if)."""
    engine: ComplianceEngine = _state["engine"]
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
            correlation_id, "ACM_ANALYZE_SNAPSHOT_FAILED", f"analyze failed: {exc}"
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "ACM_ANALYZE_SNAPSHOT_FAILED",
                "correlationId": correlation_id,
            },
        )
    metrics.record_report(
        (time.perf_counter() - started) * 1000.0, len(report.monitoring_alerts)
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/acm/history", tags=["compliance"])
async def get_history(
    limit: int = Query(20, ge=1, le=200),
    claims: Dict[str, Any] = Depends(get_claims),
):
    repository: Repository = _state["repository"]
    return {"reports": await repository.recent_reports(limit)}


# GraphQL (optional surface — import-guarded).
try:
    from acm.graphql_schema import schema as graphql_schema
    from strawberry.fastapi import GraphQLRouter

    async def _graphql_context() -> Dict[str, Any]:
        return {"repository": _state.get("repository")}

    graphql_app = GraphQLRouter(graphql_schema, context_getter=_graphql_context)
    app.include_router(graphql_app, prefix="/graphql")
except Exception:
    pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=settings.health_port)
