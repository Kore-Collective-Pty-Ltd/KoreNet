"""FastAPI application for Data Residency & Sovereignty Intelligence (Omega 20 #18).

Read-only / propose-only. Ingests a residency snapshot (data stores + data
flows + policies), supplied in the body or pulled from the inventory API, and
returns LICK-signed intelligence: per-store residency conformance, cross-border
data-flow dispositions, sovereignty-class violations, and PROPOSE-ONLY
relocate/pin/block/review runbooks. NO data movement is performed.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .crossborder import analyze_flows
from .engine import ResidencyEngine
from .events import EventPublisher
from .models import DataFlow, DataStore, ResidencyPolicy, ResidencySnapshot
from .persistence import get_store
from .residencymap import analyze_conformance
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_LOG = logging.getLogger("omega20.res.app")

settings = get_settings()
_signer = LickSigner(settings)
_verifier = JwtVerifier(settings)
_publisher = EventPublisher(settings)
_engine = ResidencyEngine(settings, _signer)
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
    title="KoreNet Omega 20 — Data Residency & Sovereignty Intelligence",
    version=settings.version,
    description=(
        "Read-only, propose-only residency intelligence: per-store residency "
        "conformance, cross-border data-flow detection, sovereignty-class "
        "violations, and relocate/pin/block/review proposals."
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
    data_stores: List[DataStore] = Field(default_factory=list, alias="dataStores")
    data_flows: List[DataFlow] = Field(default_factory=list, alias="dataFlows")
    policies: List[ResidencyPolicy] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class StoresBody(BaseModel):
    data_stores: List[DataStore] = Field(default_factory=list, alias="dataStores")
    policies: List[ResidencyPolicy] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class FlowsBody(BaseModel):
    data_flows: List[DataFlow] = Field(default_factory=list, alias="dataFlows")
    policies: List[ResidencyPolicy] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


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


@app.post("/api/v1/res/analyze")
async def analyze(
    body: SnapshotBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = ResidencySnapshot(
        dataStores=body.data_stores,
        dataFlows=body.data_flows,
        policies=body.policies,
    )
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "res.report",
        cid,
        {
            "storeCount": report.store_count,
            "flowCount": report.flow_count,
            "overallState": report.overall_state.value,
            "violationCount": len(report.violations),
            "proposalCount": len(report.proposals),
        },
        severity="LOW" if report.all_conformant else "HIGH",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/res/report")
async def report_from_upstream(
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    snapshot = await _upstream.snapshot(cid)
    report = _engine.analyze(snapshot, cid)
    await _store.save(report)
    _publisher.emit(
        "res.report",
        cid,
        {"storeCount": report.store_count, "source": "upstream"},
        severity="LOW",
    )
    return report.model_dump(mode="json", by_alias=True)


@app.post("/api/v1/res/cross-border")
async def cross_border(
    body: FlowsBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    flows, findings = analyze_flows(body.data_flows, body.policies, settings)
    payload = {
        "correlationId": cid,
        "crossBorderFlows": [
            f.model_dump(mode="json", by_alias=True) for f in flows
        ],
        "findings": [f.model_dump(mode="json", by_alias=True) for f in findings],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


@app.post("/api/v1/res/violations")
async def violations(
    body: StoresBody,
    x_correlation_id: Optional[str] = Header(default=None),
    _claims: dict = Depends(require_auth),
):
    cid = _correlation_id(x_correlation_id)
    stores, findings, sovereignty = analyze_conformance(
        body.data_stores, body.policies, settings
    )
    payload = {
        "correlationId": cid,
        "stores": [s.model_dump(mode="json", by_alias=True) for s in stores],
        "findings": [f.model_dump(mode="json", by_alias=True) for f in findings],
        "violations": [
            v.model_dump(mode="json", by_alias=True) for v in sovereignty
        ],
    }
    payload["lickSignature"] = _signer.sign(payload).to_dict()
    return payload


try:  # pragma: no cover
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception as _exc:  # pragma: no cover
    _LOG.info("GraphQL router not mounted: %s", _exc)
