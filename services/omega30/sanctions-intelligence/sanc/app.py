"""FastAPI application for the Sanctions & Watchlist Screening Intelligence service.

Read-only / propose-only. It screens subjects against watchlist entries, emits a
LICK-signed report, and proposes gated remediation runbooks. It never blocks a
party, moves money, or executes a runbook.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import sanc as domain
from .config import get_settings
from .engine import SanctionsEngine
from .events import EventPublisher
from .models import (
    ScreeningSubject,
    SubjectScreen,
    WatchlistBatch,
    WatchlistEntry,
)
from .persistence import get_store
from .security import JwtVerifier, LickSigner, SecurityError, new_correlation_id
from .telemetry import configure_telemetry, instrument_fastapi
from .upstream import UpstreamClient, UpstreamError

_settings = get_settings()
_signer = LickSigner(_settings)
_verifier = JwtVerifier(_settings)
_publisher = EventPublisher(_settings)
_engine = SanctionsEngine(_settings, _signer)
_upstream = UpstreamClient(_settings)
_store = get_store()


class _BatchBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    subjects: List[ScreeningSubject] = Field(default_factory=list)
    entries: List[WatchlistEntry] = Field(default_factory=list)
    captured_at: str = Field(default="", alias="capturedAt")

    def to_batch(self) -> WatchlistBatch:
        return WatchlistBatch(
            subjects=self.subjects,
            entries=self.entries,
            captured_at=self.captured_at,
        )


@asynccontextmanager
async def _lifespan(app: FastAPI):
    configure_telemetry(_settings)
    await _store.start()
    try:
        yield
    finally:
        await _store.stop()
        await _publisher.close()


app = FastAPI(
    title="KoreNet Omega 30 — Sanctions & Watchlist Screening Intelligence",
    version=_settings.version,
    lifespan=_lifespan,
)
instrument_fastapi(app)


def _require_auth(authorization: Optional[str]) -> None:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    _verifier.verify(token)


@app.exception_handler(SecurityError)
async def _security_handler(request: Request, exc: SecurityError) -> JSONResponse:
    correlation_id = request.headers.get("x-correlation-id", new_correlation_id())
    await _publisher.route_error(
        exc.code, exc.message, correlation_id, severity="HIGH"
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.exception_handler(UpstreamError)
async def _upstream_handler(request: Request, exc: UpstreamError) -> JSONResponse:
    correlation_id = request.headers.get("x-correlation-id", new_correlation_id())
    await _publisher.route_error(
        exc.code, exc.message, correlation_id, severity="MEDIUM"
    )
    return JSONResponse(
        status_code=exc.http_status,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "correlationId": correlation_id,
        },
    )


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": _settings.service_name, "version": _settings.version}


@app.get("/readyz")
async def readyz() -> dict:
    return {
        "status": "ready",
        "lickSigning": _signer.enabled,
        "authEnforced": _verifier.enforced,
        "persistence": _store.enabled,
        "upstreamConfigured": _upstream.configured,
    }


@app.post("/api/v1/sanc/screen")
async def screen(
    body: _BatchBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    """Screen the supplied subjects against the supplied entries (no LICK)."""

    _require_auth(authorization)
    correlation_id = x_correlation_id or new_correlation_id()
    batch = body.to_batch()
    screens: List[SubjectScreen] = domain.screen_subjects(batch, _settings)
    return {
        "correlationId": correlation_id,
        "subjectCount": len(screens),
        "subjects": [
            s.model_dump(mode="json", by_alias=True) for s in screens
        ],
    }


@app.post("/api/v1/sanc/analyze")
async def analyze(
    body: _BatchBody,
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    """Screen the supplied batch and return a LICK-signed report."""

    _require_auth(authorization)
    correlation_id = x_correlation_id or new_correlation_id()
    report = _engine.analyze(body.to_batch(), correlation_id)
    await _store.save(report)
    severity = "LOW" if report.all_clear else "HIGH"
    await _publisher.emit(
        "sanc.report",
        correlation_id,
        {
            "subjectCount": report.subject_count,
            "allClear": report.all_clear,
            "hitCount": report.hit_count,
            "reviewCount": report.review_count,
            "staleListCount": report.stale_list_count,
            "proposalCount": len(report.proposals),
        },
        severity=severity,
    )
    return report.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/sanc/report")
async def report(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    """Fetch the upstream batch, screen it and return a signed report."""

    _require_auth(authorization)
    correlation_id = x_correlation_id or new_correlation_id()
    batch = await _upstream.batch(correlation_id)
    signed = _engine.analyze(batch, correlation_id)
    await _store.save(signed)
    severity = "LOW" if signed.all_clear else "HIGH"
    await _publisher.emit(
        "sanc.report",
        correlation_id,
        {
            "subjectCount": signed.subject_count,
            "allClear": signed.all_clear,
            "hitCount": signed.hit_count,
            "reviewCount": signed.review_count,
            "staleListCount": signed.stale_list_count,
            "proposalCount": len(signed.proposals),
        },
        severity=severity,
    )
    return signed.model_dump(mode="json", by_alias=True)


@app.get("/api/v1/sanc/list-freshness")
async def list_freshness(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    """Fetch the upstream batch and return per-list freshness only."""

    _require_auth(authorization)
    correlation_id = x_correlation_id or new_correlation_id()
    batch = await _upstream.batch(correlation_id)
    freshness = domain.list_freshness(batch.entries, _settings)
    stale = sum(1 for f in freshness if f.stale)
    return {
        "correlationId": correlation_id,
        "staleListCount": stale,
        "listSourceCount": len(freshness),
        "listFreshness": [
            f.model_dump(mode="json", by_alias=True) for f in freshness
        ],
    }


@app.get("/api/v1/sanc/false-positives")
async def false_positives(
    authorization: Optional[str] = Header(default=None),
    x_correlation_id: Optional[str] = Header(default=None),
) -> dict:
    """Fetch the upstream batch and return disambiguated (false-positive) hits."""

    _require_auth(authorization)
    correlation_id = x_correlation_id or new_correlation_id()
    batch = await _upstream.batch(correlation_id)
    signed = _engine.analyze(batch, correlation_id)
    entries = []
    for screen_result in signed.subjects:
        fps = [m for m in screen_result.matches if m.disambiguated]
        if not fps:
            continue
        entries.append(
            {
                "subjectId": screen_result.subject_id,
                "name": screen_result.name,
                "matches": [
                    m.model_dump(mode="json", by_alias=True) for m in fps
                ],
            }
        )
    return {
        "correlationId": correlation_id,
        "count": len(entries),
        "falsePositives": entries,
    }


try:  # pragma: no cover - GraphQL wiring is optional
    from strawberry.fastapi import GraphQLRouter

    from .graphql_schema import schema as _graphql_schema

    app.include_router(GraphQLRouter(_graphql_schema), prefix="/graphql")
except Exception:  # pragma: no cover
    pass
