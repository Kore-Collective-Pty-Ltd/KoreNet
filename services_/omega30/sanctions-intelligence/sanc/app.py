"""FastAPI application for Sanctions & Watchlist Screening Intelligence (Omega 30 #32).

SHADOW-MODE / read-only / propose-only. Ingests a screening snapshot (parties +
a watchlist), supplied in the body or pulled from the screening API, and returns
LICK-signed intelligence: deterministic per-party name-match scoring against
OFAC / UN / EU / HMT watchlist entries and PROPOSE-ONLY escalate-hit /
review-potential / clear-false-positive / file-SAR-review runbooks. Blocks
nothing, holds nothing, freezes nothing, rejects no payment, files nothing.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import SancEngine
from .events import EventPublisher
from .models import Party, ScreeningSnapshot, WatchlistEntry
from .persistence import get_store
from .screening import screen_parties
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega30.sanc.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = SancEngine(settings, _signer)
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
    title="KoreNet Omega 30 — Sanctions & Watchlist Screening Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only sanctions intelligence: deterministic "
        "name-match screening against OFAC / UN / EU / HMT watchlists, match "
        "classification (true/potential/false), and PROPOSE-ONLY escalate-hit / "
        "review-potential / clear-false-positive / file-SAR-review runbooks. Blocks "
        "nothing, freezes nothing, files nothing."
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
    parties: List[Party] = Field(default_factory=list)
    watchlist: List[WatchlistEntry] = Field(default_factory=list)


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


@app.post("/api/v1/sanc/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = ScreeningSnapshot(parties=body.parties, watchlist=body.watchlist)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "sanc.report",
        cid,
        {
            "partyCount": report.party_count,
            "clear": report.clear,
            "hitCount": report.hit_count,
            "reviewCount": report.review_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.clear else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/sanc/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "sanc.report",
        cid,
        {"partyCount": report.party_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/sanc/parties")
async def parties(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = screen_parties(body.parties, body.watchlist, settings)
    payload = {
        "correlationId": cid,
        "parties": [p.model_dump(mode="json", by_alias=True) for p in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
