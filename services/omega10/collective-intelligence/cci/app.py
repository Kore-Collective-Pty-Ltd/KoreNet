"""FastAPI application for Cross-Agent Collective Intelligence (Omega 10 #6).

Read-only / propose-only. Ingests a fleet cognition snapshot (either supplied in
the request body for offline analysis, or pulled from the fleet API) and returns
LICK-signed collective intelligence: consensus, clusters, capability routes,
recommendations, and PROPOSE-ONLY runbooks.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .clustering import cluster_insights
from .config import get_settings
from .consensus import compute_consensus
from .engine import CollectiveEngine
from .events import EventPublisher
from .fabric import build_fabric
from .models import (
    AgentProfile,
    CollectiveSnapshot,
    Insight,
    Proposal,
    Vote,
)
from .persistence import get_store
from .routing import route_capability
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega10.cci.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = CollectiveEngine(settings, _signer)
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
    title="KoreNet Omega 10 — Cross-Agent Collective Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only fleet cognition: reputation-weighted consensus, "
        "insight clustering, capability routing, and collective recommendations."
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


# --------------------------------------------------------------------------
# Request bodies
# --------------------------------------------------------------------------
class SnapshotBody(BaseModel):
    agents: List[AgentProfile] = Field(default_factory=list)
    insights: List[Insight] = Field(default_factory=list)
    proposals: List[Proposal] = Field(default_factory=list)
    votes: List[Vote] = Field(default_factory=list)
    capabilities: Optional[List[str]] = None


class ConsensusBody(BaseModel):
    proposal: Proposal
    votes: List[Vote] = Field(default_factory=list)
    insights: List[Insight] = Field(default_factory=list)
    agents: List[AgentProfile] = Field(default_factory=list)


class ClusterBody(BaseModel):
    insights: List[Insight] = Field(default_factory=list)
    agents: List[AgentProfile] = Field(default_factory=list)


class RouteBody(BaseModel):
    capability: str
    agents: List[AgentProfile] = Field(default_factory=list)
    top_n: int = Field(default=5, alias="topN")


# --------------------------------------------------------------------------
# Error handling
# --------------------------------------------------------------------------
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


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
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


# --------------------------------------------------------------------------
# Analysis endpoints
# --------------------------------------------------------------------------
@app.post("/api/v1/cci/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = CollectiveSnapshot(
        agents=body.agents,
        insights=body.insights,
        proposals=body.proposals,
        votes=body.votes,
    )
    report = _engine.analyze(snapshot, cid, body.capabilities)
    await _store.save(report)
    _publisher.emit(
        "cci.collective.report",
        cid,
        {
            "overallConfidence": report.overall_confidence,
            "consensusCount": len(report.consensus),
            "proposalCount": len(report.proposals),
        },
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/cci/report")
async def report_from_upstream(
    capabilities: Optional[str] = None,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    caps = (
        [c.strip() for c in capabilities.split(",") if c.strip()]
        if capabilities
        else None
    )
    report = _engine.analyze(snapshot, cid, caps)
    await _store.save(report)
    _publisher.emit(
        "cci.collective.report",
        cid,
        {"overallConfidence": report.overall_confidence, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/cci/consensus")
async def consensus(
    body: ConsensusBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = compute_consensus(
        body.proposal, body.votes, body.insights, body.agents, settings
    )
    payload = result.model_dump(mode="json", by_alias=True)
    payload["correlationId"] = cid
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/cci/cluster")
async def cluster(
    body: ClusterBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    clusters = cluster_insights(body.insights, body.agents, settings)
    payload = {
        "correlationId": cid,
        "clusters": [c.model_dump(mode="json", by_alias=True) for c in clusters],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/cci/route")
async def route(
    body: RouteBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = route_capability(body.capability, body.agents, settings, body.top_n)
    payload = result.model_dump(mode="json", by_alias=True)
    payload["correlationId"] = cid
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/cci/fabric")
async def fabric(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    """Collective Intelligence Fabric (OMP-W011): digital twins + topic
    signals + propose-only predictive ops, LICK-signed. Read-only."""
    cid = _correlation_id(x_correlation_id)
    snapshot = CollectiveSnapshot(
        agents=body.agents,
        insights=body.insights,
        proposals=body.proposals,
        votes=body.votes,
    )
    report = _engine.analyze(snapshot, cid, body.capabilities)
    fabric_report = build_fabric(snapshot, report, cid, settings)
    payload = fabric_report.model_dump(mode="json", by_alias=True)
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    await _store.save(report)
    _publisher.emit(
        "cci.fabric.report",
        cid,
        {
            "agentCount": fabric_report.agent_count,
            "insightCount": fabric_report.insight_count,
            "predictiveSignalCount": len(fabric_report.predictive_signals),
            "overallRisk": fabric_report.overall_risk,
        },
        severity="LOW",
    )
    return payload


# --------------------------------------------------------------------------
# Optional GraphQL (lazy; skipped if strawberry env is incompatible)
# --------------------------------------------------------------------------
try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
