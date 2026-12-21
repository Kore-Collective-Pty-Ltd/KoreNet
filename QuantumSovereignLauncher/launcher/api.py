"""FastAPI daemon for continuous fleet health monitoring and launch API."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from prometheus_client import Counter, Gauge, generate_latest
from starlette.responses import PlainTextResponse

from .config import load_boot_sequence
from .fleet_status import FleetStatus

# Prometheus metrics
FLEET_READINESS = Gauge("sovereign_fleet_readiness_pct", "Fleet readiness percentage")
FLEET_HEALTHY = Gauge("sovereign_fleet_healthy_services", "Number of healthy services")
FLEET_TOTAL = Gauge("sovereign_fleet_total_services", "Total services in boot sequence")
HEALTH_CHECKS = Counter("sovereign_health_checks_total", "Total health checks performed")

fleet_status: FleetStatus | None = None
_refresh_task: asyncio.Task | None = None


async def _periodic_refresh():
    """Background task: refresh fleet health every 30 seconds."""
    while True:
        try:
            if fleet_status:
                await fleet_status.refresh()
                FLEET_READINESS.set(fleet_status.readiness_pct)
                FLEET_HEALTHY.set(fleet_status.healthy_count)
                FLEET_TOTAL.set(fleet_status.total_services)
                HEALTH_CHECKS.inc(fleet_status.total_services)
        except Exception:
            pass
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global fleet_status, _refresh_task
    boot_seq = load_boot_sequence()
    fleet_status = FleetStatus(boot_seq)
    _refresh_task = asyncio.create_task(_periodic_refresh())
    yield
    if _refresh_task:
        _refresh_task.cancel()


app = FastAPI(
    title="Quantum Sovereign Global System Launcher",
    version="7.7.7",
    description="Sovereign stack fleet health monitoring and launch orchestration",
    lifespan=lifespan,
)


@app.get("/health/live")
async def health_live():
    """Liveness probe — always returns OK if the process is running."""
    return {"status": "live", "service": "quantum-sovereign-launcher", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/health/ready")
async def health_ready():
    """Readiness probe — ready once first health refresh completes."""
    if fleet_status and fleet_status.healthy_count > 0:
        return {"status": "ready", "readiness_pct": fleet_status.readiness_pct}
    return {"status": "initializing"}


@app.get("/api/v1/fleet/readiness")
async def fleet_readiness():
    """Full fleet readiness report with layer breakdown."""
    if not fleet_status:
        return {"error": "Fleet status not initialized"}
    return fleet_status.get_summary()


@app.get("/api/v1/fleet/layers/{layer_num}")
async def layer_detail(layer_num: int):
    """Detailed health for a specific layer."""
    if not fleet_status:
        return {"error": "Fleet status not initialized"}
    return fleet_status.get_layer_status(layer_num)


@app.post("/api/v1/fleet/refresh")
async def trigger_refresh():
    """Force an immediate health refresh."""
    if fleet_status:
        await fleet_status.refresh()
        return {"refreshed": True, "readiness_pct": fleet_status.readiness_pct}
    return {"error": "Not initialized"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return PlainTextResponse(generate_latest(), media_type="text/plain; charset=utf-8")


def run_daemon():
    """Entry point for running the FastAPI daemon."""
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
