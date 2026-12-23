"""HTTP host for the GlobalPipelines shadow-only orchestration loop."""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from korenet_infrastructure.korebank_pipeline_contract import (
    KoreBankPipelineContractError,
    load_korebank_pipeline_status,
)
from korenet_infrastructure.orchestration.globalpipelines_orchestrator import (
    GlobalPipelinesOrchestrator,
)
from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore,
    _resolve_sql_dsn,
)

logger = logging.getLogger(__name__)
orchestrator = GlobalPipelinesOrchestrator()
state_store: AzureManagedPipelineStateStore | None = None
startup_error: str | None = None
PIPELINE_PROJECT_MAP = Path(
    os.environ.get(
        "GLOBALPIPELINES_PIPELINE_PROJECT_MAP",
        "/app/config/pipeline-project-domain-map.yaml",
    )
)
KOREBANK_RELEASE = Path(
    os.environ.get(
        "GLOBALPIPELINES_KOREBANK_RELEASE",
        "/app/config/releases/korebank-uma-kma-korechain-payroll.v1.yaml",
    )
)


async def _initialize_and_run() -> None:
    """Supervised startup: init the state store, then run the orchestrator.

    A transient store-init failure or a raised orchestrator cycle must not
    brick the pod — /readyz 503s forever otherwise. Report the error, back
    off, and retry. Only a clean run() exit (stop()) or cancellation ends
    the loop.
    """
    global state_store, startup_error
    while True:
        candidate_store: AzureManagedPipelineStateStore | None = None
        try:
            sql_dsn = _resolve_sql_dsn()
            redis_url = os.environ.get("KORENET_REDIS_URL", "").strip()
            if sql_dsn and redis_url and state_store is None:
                candidate_store = AzureManagedPipelineStateStore(
                    sql_dsn,
                    redis_url,
                    cache_ttl_seconds=int(
                        os.environ.get("GLOBALPIPELINES_CACHE_TTL_SECONDS", "300")
                    ),
                )
                timeout_seconds = float(
                    os.environ.get("GLOBALPIPELINES_STARTUP_TIMEOUT_SECONDS", "30")
                )
                await asyncio.wait_for(
                    candidate_store.initialize(), timeout=timeout_seconds
                )
                state_store = candidate_store
                orchestrator.set_state_store(candidate_store)
            startup_error = None
            if _core_cycles_enabled():
                await orchestrator.run()
            else:
                await orchestrator.run_shadow()
            return  # clean exit — orchestrator.stop() was called
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            startup_error = f"{type(exc).__name__}: {exc}"
            logger.error(
                "[globalpipelines] orchestrator failed, retrying in 30s: %s",
                startup_error,
            )
            try:
                await orchestrator.report_runtime_error(
                    startup_error, str(uuid.uuid4())
                )
            except Exception:
                logger.exception("[globalpipelines] error-report failed")
            if candidate_store is not None and state_store is not candidate_store:
                try:
                    await candidate_store.close()
                except Exception:
                    pass
            await asyncio.sleep(30)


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
    if not _resolve_sql_dsn():
        missing.append("KORENET_SQL_CONNECTION_STRING")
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
    global state_store, startup_error
    _validate_runtime_config()
    startup_error = None
    task = asyncio.create_task(_initialize_and_run())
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
        "status": "degraded" if startup_error else "healthy",
        "service": "globalpipelines",
        "shadowMode": not getattr(orchestrator, "_live_effect", False),
        "armed": getattr(orchestrator, "_live_effect", False),
        "initializing": not orchestrator.status()["running"],
        "startupError": startup_error is not None,
    }


@app.get("/readyz")
async def readiness() -> JSONResponse:
    status = orchestrator.status()
    extended = status["extended_domains"]
    core_results = (status.get("core") or {}).get("last_results") or {}
    core_blockers = [
        {
            "domain": domain,
            "status": result.get("status"),
            "errors": result.get("errors") or [],
        }
        for domain, result in core_results.items()
        if result.get("status") in {"ERROR", "WARN", "SKIPPED"}
    ]
    storage_ready = state_store is not None or not (
        _resolve_sql_dsn()
        and os.environ.get("KORENET_REDIS_URL", "").strip()
    )
    if state_store is not None:
        storage_ready = (await state_store.health()).ready

    # Readiness contract (owner directive 2026-09-30): a failed connector auth
    # or domain check is a DEGRADED FUNCTION, not a dead pod. The pod stays
    # Ready and keeps cycling while reporting exactly which checks failed, so
    # callers/observability see the failure and the affected function can retry
    # or reroute. 503 only when the orchestrator itself is not doing its job
    # (startup failure, not running, or has never completed a cycle).
    fatal = (
        startup_error is not None or not status["running"] or status["cycle_count"] == 0
    )
    degraded_checks: dict[str, object] = {}
    if not status["publication_healthy"]:
        degraded_checks["publication"] = "unhealthy"
    if not status["persistence_healthy"]:
        degraded_checks["persistence"] = "unhealthy"
    if not storage_ready:
        degraded_checks["storage"] = "unhealthy"
    for name, item in extended.items():
        if item.get("status") == "ERROR":
            degraded_checks[f"domain:{name}"] = item.get("status")
    if core_blockers:
        degraded_checks["core"] = core_blockers

    payload = {
        "ready": not fatal,
        "status": (
            "not-ready" if fatal else ("degraded" if degraded_checks else "ready")
        ),
        "service": "globalpipelines",
        "shadowMode": not getattr(orchestrator, "_live_effect", False),
        "initializing": not status["running"] and startup_error is None,
        "startupError": startup_error is not None,
        "cycleCount": status["cycle_count"],
        "publicationHealthy": status["publication_healthy"],
        "persistenceHealthy": status["persistence_healthy"],
        "storageReady": storage_ready,
        "coreHealthy": not core_blockers,
        "coreBlockers": core_blockers,
        "degradedChecks": degraded_checks,
    }
    return JSONResponse(payload, status_code=503 if fatal else 200)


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


@app.get("/api/v1/globalpipelines/integrations/korebank")
async def korebank_pipeline_integration() -> JSONResponse:
    try:
        return JSONResponse(
            {
                "available": True,
                "integration": load_korebank_pipeline_status(
                    PIPELINE_PROJECT_MAP, KOREBANK_RELEASE
                ),
            }
        )
    except KoreBankPipelineContractError as error:
        return JSONResponse(
            {
                "available": False,
                "integration": None,
                "error": f"{type(error).__name__}: {error}",
            },
            status_code=503,
        )
