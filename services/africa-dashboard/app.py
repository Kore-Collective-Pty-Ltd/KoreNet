"""KoreNet Africa Dashboard — dedicated read-only service.

Serves the Pan-African payment-intelligence dashboard HTML plus its read-only
``/api/africa-dashboard/*`` data API, DECOUPLED from the settlement gateway.

It runs ONLY the africa read router — it does NOT call ``create_app`` and so does
NOT start the rail dispatcher, bank connectors, or mount any payment/settlement
endpoints. The public surface is limited to the dashboard, and boot is fast.

All data is read-only: the router is backed by ``dashboard_live`` (forced
read-only PostgreSQL session, real canonical ``public.transactions`` counts,
``ProductionLiveError`` fail-close in production, no fabrication). The
state-changing POST actions of ``api/fastapi/africa_dashboard_endpoints.py``
(/gfo/execute, /corridor/enable, /lick/authenticate, /cross-integration/sync)
are NOT part of this service — only the GET router is mounted.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from korenet_infrastructure.api.africa_dashboard_read import (
    router as africa_dashboard_read_router,
)
from korenet_infrastructure.dashboard.africa_dashboard import (
    generate_africa_dashboard_html,
)

app = FastAPI(
    title="KoreNet Africa Dashboard",
    version="7.7.7",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(africa_dashboard_read_router)


def _page() -> HTMLResponse:
    return HTMLResponse(content=generate_africa_dashboard_html())


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root() -> HTMLResponse:
    return _page()


@app.get("/africa-dashboard", response_class=HTMLResponse, include_in_schema=False)
async def africa_dashboard() -> HTMLResponse:
    return _page()


@app.get("/health", include_in_schema=False)
async def health() -> dict:
    return {"status": "ok", "service": "africa-dashboard"}


@app.get("/healthz", include_in_schema=False)
async def healthz() -> dict:
    return {"status": "ok", "service": "africa-dashboard"}


@app.get("/readyz", include_in_schema=False)
async def readyz() -> dict:
    return {"status": "ok", "service": "africa-dashboard"}
