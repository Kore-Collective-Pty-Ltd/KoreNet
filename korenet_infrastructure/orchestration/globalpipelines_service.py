"""HTTP host for the GlobalPipelines shadow-only orchestration loop."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from korenet_infrastructure.orchestration.globalpipelines_orchestrator import (
    GlobalPipelinesOrchestrator,
)
from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore,
)

orchestrator = GlobalPipelinesOrchestrator()
state_store: AzureManagedPipelineStateStore | None = None


def _validate_runtime_config() -> None:
    if os.environ.get("KORENET_ENVIRONMENT", "").lower() != "production":
        return
    missing: list[str] = []
    if not os.environ.get("LICK_HMAC_KEY", "").strip():
        missing.append("LICK_HMAC_KEY")
    if not os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "").strip():
        missing.append("SERVICE_BUS_NAMESPACE_FQDN")
    if not os.environ.get("TEAMS_WEBHOOK_URL", "").strip():
        missing.append("TEAMS_WEBHOOK_URL")
    if not os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip():
        missing.append("KORENET_PG_CONNECTION_STRING")
    if not os.environ.get("KORENET_REDIS_URL", "").strip():
        missing.append("KORENET_REDIS_URL")
    if missing:
        raise RuntimeError(
            "GlobalPipelines production configuration missing: " + ", ".join(missing)
        )


def _core_cycles_enabled() -> bool:
    """True only for the literal "true" -- anything else stays shadow-only."""
    return os.environ.get("GLOBALPIPELINES_CORE_CYCLES", "") == "true"


@asynccontextmanager
async def lifespan(_: FastAPI):
    global state_store
    _validate_runtime_config()
    postgres_dsn = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    redis_url = os.environ.get("KORENET_REDIS_URL", "").strip()
    if postgres_dsn and redis_url:
        state_store = AzureManagedPipelineStateStore(
            postgres_dsn,
            redis_url,
            cache_ttl_seconds=int(
                os.environ.get("GLOBALPIPELINES_CACHE_TTL_SECONDS", "300")
            ),
        )
        await state_store.initialize()
        orchestrator.set_state_store(state_store)
    # run() additionally drives the 13 core cycles. They are individually
    # fail-closed on SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT, so with that unset they
    # measure what they would change and write nothing -- that measurement is
    # the whole point of enabling this. Off by default; flipping the env and
    # restarting is enough, no rebuild.
    if _core_cycles_enabled():
        task = asyncio.create_task(orchestrator.run())
    else:
        task = asyncio.create_task(orchestrator.run_shadow())
    try:
        yield
    finally:
        orchestrator.stop()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        if state_store is not None:
            await state_store.close()
            state_store = None


app = FastAPI(
    title="KoreNet GlobalPipelines Shadow Service",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, object]:
    return {
        "status": "healthy",
        "service": "globalpipelines",
        "shadowMode": True,
        "armed": False,
    }


@app.get("/readyz")
async def readiness() -> dict[str, object]:
    status = orchestrator.status()
    extended = status["extended_domains"]
    storage_ready = True
    if state_store is not None:
        storage_ready = (await state_store.health()).ready
    ready = (
        status["running"]
        and status["cycle_count"] > 0
        and status["publication_healthy"]
        and status["persistence_healthy"]
        and storage_ready
        and all(item["status"] != "ERROR" for item in extended.values())
    )
    return {
        "ready": ready,
        "service": "globalpipelines",
        "shadowMode": True,
        "cycleCount": status["cycle_count"],
        "publicationHealthy": status["publication_healthy"],
        "persistenceHealthy": status["persistence_healthy"],
        "storageReady": storage_ready,
    }


@app.get("/api/v1/globalpipelines/status")
async def globalpipelines_status() -> dict[str, object]:
    status = orchestrator.status()
    # Surfaced so an operator can tell a real rehearsal from a stopped core
    # loop without reading the deployment env.
    status["core_cycles_enabled"] = _core_cycles_enabled()
    status["core_writes_enabled"] = (
        os.environ.get("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "") == "true"
    )
    return status


@app.get("/api/v1/globalpipelines/state/latest")
async def latest_durable_state() -> dict[str, object]:
    if state_store is None:
        return {"available": False, "state": None}
    return {"available": True, "state": await state_store.latest()}
