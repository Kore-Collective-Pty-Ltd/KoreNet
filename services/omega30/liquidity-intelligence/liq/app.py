"""FastAPI application for Liquidity Risk Intelligence (Omega 30 #34).

SHADOW-MODE / read-only / propose-only. Ingests a liquidity snapshot
(per-entity/currency positions), supplied in the body or pulled from the
liquidity metrics API, and returns LICK-signed intelligence: LCR/NSFR proxies,
intraday-headroom and funding-gap analysis, and PROPOSE-ONLY raise-HQLA /
restructure-funding / intraday-buffer / funding-gap runbooks. Raises no funding,
draws no facility, moves no money.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .engine import LiquidityEngine
from .events import EventPublisher
from .liquidity import analyze_positions
from .models import LiquidityPosition, LiquiditySnapshot
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega30.liq.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = LiquidityEngine(settings, _signer)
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
    title="KoreNet Omega 30 — Liquidity Risk Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only liquidity risk intelligence: "
        "LCR/NSFR proxies, intraday-headroom and funding-gap analysis, and "
        "PROPOSE-ONLY raise-HQLA/restructure-funding/intraday-buffer/funding-gap "
        "runbooks. Raises no funding, moves no money."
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
    positions: List[LiquidityPosition] = Field(default_factory=list)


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


@app.post("/api/v1/liquidity/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = LiquiditySnapshot(positions=body.positions)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "liq.report",
        cid,
        {
            "positionCount": report.position_count,
            "allHealthy": report.all_healthy,
            "breachCount": report.breach_count,
            "watchCount": report.watch_count,
            "worstLcr": report.worst_lcr,
            "worstNsfr": report.worst_nsfr,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_healthy else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/liquidity/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "liq.report",
        cid,
        {"positionCount": report.position_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/liquidity/positions")
async def positions(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = analyze_positions(body.positions, settings)
    payload = {
        "correlationId": cid,
        "findings": [f.model_dump(mode="json", by_alias=True) for f in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
