"""FastAPI surface for the Inward Collector.

    GET  /health                 liveness
    GET  /readyz                 readiness - 503 until bank creds AND sink exist
    POST /api/v1/collect/run     run a collection now (optional from/to dates)

The collector PULLS from a bank's own API and delivers the result to the ICI.
It never pushes money and never fabricates a statement: with no credentials it
reports not-ready and collects nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import AsyncIterator, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .config import Settings, load_settings
from .investec_source import CollectorSourceError, InvestecSource
from .run import run_collection
from .sink import IciSink

logger = logging.getLogger("collector.app")

_settings = load_settings()


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    task: Optional[asyncio.Task] = None
    if _settings.schedule_enabled and _settings.ready:
        task = asyncio.create_task(_scheduler())
        logger.info("collector schedule enabled: every %ss", _settings.interval_s)
    else:
        logger.info(
            "collector schedule NOT running (enabled=%s ready=%s)",
            _settings.schedule_enabled,
            _settings.ready,
        )
    try:
        yield
    finally:
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


async def _scheduler() -> None:
    while True:
        try:
            await asyncio.to_thread(_execute, str(uuid4()), None, None)
        except Exception as exc:  # a scheduled run must never kill the loop
            logger.error("scheduled collection failed: %s", exc)
        await asyncio.sleep(_settings.interval_s)


def _execute(correlation_id: str, from_date: Optional[str], to_date: Optional[str]):
    source = InvestecSource(_settings)
    sink = IciSink(_settings)
    try:
        return run_collection(
            _settings,
            source,
            sink,
            correlation_id=correlation_id,
            from_date=from_date,
            to_date=to_date,
        )
    finally:
        source.close()
        sink.close()


app = FastAPI(title="Inward Collector", version="1.0.0", lifespan=lifespan)


def get_settings() -> Settings:
    return _settings


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "healthy", "service": "inward-collector"})


@app.get("/readyz")
async def readyz(settings: Settings = Depends(get_settings)) -> JSONResponse:
    body = {
        "ready": settings.ready,
        "investecConfigured": settings.investec_configured,
        "sinkConfigured": settings.sink_configured,
        "scheduleEnabled": settings.schedule_enabled,
        "intervalSeconds": settings.interval_s,
    }
    return JSONResponse(body, status_code=200 if settings.ready else 503)


class CollectRequest(BaseModel):
    fromDate: Optional[str] = None
    toDate: Optional[str] = None
    correlationId: Optional[str] = None


@app.post("/api/v1/collect/run")
async def collect_run(
    body: CollectRequest | None = None, settings: Settings = Depends(get_settings)
) -> JSONResponse:
    body = body or CollectRequest()
    cid = (body.correlationId or "").strip() or str(uuid4())
    if not settings.ready:
        return JSONResponse(
            {
                "error": "collector not configured",
                "investecConfigured": settings.investec_configured,
                "sinkConfigured": settings.sink_configured,
                "correlationId": cid,
            },
            status_code=503,
        )
    try:
        result = await asyncio.to_thread(_execute, cid, body.fromDate, body.toDate)
    except CollectorSourceError as exc:
        return JSONResponse({"error": str(exc), "correlationId": cid}, status_code=502)
    return JSONResponse(result.to_dict(), status_code=200 if result.ok else 207)
