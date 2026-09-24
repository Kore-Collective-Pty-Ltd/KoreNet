"""FastAPI application for Sovereign Treasury Efficiency Intelligence (Omega 20 #30).

SHADOW-MODE / read-only / propose-only. Ingests a treasury snapshot (accounts +
corridors), supplied in the body or pulled from the treasury API, and returns
LICK-signed intelligence: idle-liquidity detection, corridor-cost efficiency,
and PROPOSE-ONLY rebalance/redeploy/reroute/renegotiate runbooks. Moves no money.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .efficiency import assess_accounts, assess_corridors
from .engine import EfficiencyEngine
from .events import EventPublisher
from .models import Account, Corridor, TreasurySnapshot
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.tei.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = EfficiencyEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Sovereign Treasury Efficiency Intelligence",
    version=settings.version,
    description=(
        "SHADOW-MODE, read-only, propose-only treasury-efficiency intelligence: "
        "idle-liquidity detection, corridor-cost efficiency, and PROPOSE-ONLY "
        "rebalance/redeploy/reroute/renegotiate runbooks. Moves no money."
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
    accounts: List[Account] = Field(default_factory=list)
    corridors: List[Corridor] = Field(default_factory=list)


class AccountsBody(BaseModel):
    accounts: List[Account] = Field(default_factory=list)


class CorridorsBody(BaseModel):
    corridors: List[Corridor] = Field(default_factory=list)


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


@app.post("/api/v1/treasuryefficiency/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = TreasurySnapshot(accounts=body.accounts, corridors=body.corridors)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "tei.report",
        cid,
        {
            "accountCount": report.account_count,
            "corridorCount": report.corridor_count,
            "allEfficient": report.all_efficient,
            "idleAccountCount": report.idle_account_count,
            "inefficientCorridorCount": report.inefficient_corridor_count,
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_efficient else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/treasuryefficiency/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "tei.report",
        cid,
        {"accountCount": report.account_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/treasuryefficiency/accounts")
async def accounts(
    body: AccountsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_accounts(body.accounts, settings)
    payload = {
        "correlationId": cid,
        "accounts": [a.model_dump(mode="json", by_alias=True) for a in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/treasuryefficiency/corridors")
async def corridors(
    body: CorridorsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    result = assess_corridors(body.corridors, settings)
    payload = {
        "correlationId": cid,
        "corridors": [c.model_dump(mode="json", by_alias=True) for c in result],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
