"""Dedicated pod-local fleet heartbeat adapter.

The adapter is deliberately single-agent: it is injected into one agent workload,
continuously verifies that workload's local health surface, and only then emits
that agent's own LICK-signed heartbeat. Unlike a central roster sweep, a failed
or absent local service produces no liveness claim.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
import urllib.request
from typing import Any, Dict, Optional

import agent_self_heartbeat as shared
from fastapi import FastAPI

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fleet-heartbeat-adapter")

app = FastAPI(title="KoreNet Fleet Heartbeat Adapter", version="1.0.0")
_state: Dict[str, Any] = {
    "startedAt": time.time(),
    "lastTargetHealthy": False,
    "lastEmitAt": None,
    "lastError": None,
    "targetHealthUrl": "",
}


def _target_health_urls() -> list[str]:
    configured = os.getenv("FLEET_AGENT_HEALTH_URL", "").strip()
    if configured:
        return [u.strip() for u in configured.split(",") if u.strip()]
    port = os.getenv("FLEET_AGENT_HEALTH_PORT", "8080").strip() or "8080"
    return [
        f"http://127.0.0.1:{port}/health/ready",
        f"http://127.0.0.1:{port}/health",
        f"http://127.0.0.1:{port}/healthz",
    ]


def _probe_target() -> bool:
    for url in _target_health_urls():
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(
                req, timeout=float(os.getenv("FLEET_AGENT_HEALTH_TIMEOUT_SECONDS", "3"))
            ) as resp:
                if 200 <= resp.status < 400:
                    _state["targetHealthUrl"] = url
                    return True
        except Exception:
            continue
    return False


async def _adapter_loop() -> None:
    interval = 120.0
    announced_agent = ""
    while True:
        try:
            cfg = shared.AgentHeartbeatConfig.from_environment()
            cfg.validate()
            interval = cfg.interval_seconds
            if cfg.agent_id != announced_agent:
                log.info(
                    "fleet heartbeat adapter enabled agent=%s interval=%ss health=%s",
                    cfg.agent_id,
                    interval,
                    ",".join(_target_health_urls()),
                )
                announced_agent = cfg.agent_id
            healthy = await asyncio.to_thread(_probe_target)
            _state["lastTargetHealthy"] = healthy
            if healthy:
                result = await asyncio.to_thread(shared.emit_once, cfg)
                if result.succeeded:
                    _state["lastEmitAt"] = time.time()
                    _state["lastError"] = None
                else:
                    _state["lastError"] = (
                        result.http_error
                        or result.bus_error
                        or "heartbeat emission failed"
                    )
            else:
                _state["lastError"] = (
                    "target workload health probe failed; heartbeat suppressed"
                )
        except (
            Exception
        ) as exc:  # keep adapter alive; absence of heartbeat is the fail-closed signal
            _state["lastError"] = str(exc)[:500]
            log.warning(
                "fleet heartbeat adapter cycle failed agent=%s error=%s",
                os.getenv("FLEET_AGENT_ID", ""),
                exc,
            )
        await asyncio.sleep(interval)


_task: Optional[asyncio.Task] = None


@app.on_event("startup")
async def _start() -> None:
    global _task
    if os.getenv("FLEET_SELF_HEARTBEAT_ENABLED", "true").strip().lower() in {
        "0",
        "false",
        "no",
        "off",
    }:
        return
    _task = asyncio.create_task(_adapter_loop(), name="fleet-heartbeat-adapter")


@app.on_event("shutdown")
async def _stop() -> None:
    if _task is not None:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "service": "fleet-heartbeat-adapter",
        "agentId": os.getenv("FLEET_AGENT_ID", ""),
        "targetHealthy": _state["lastTargetHealthy"],
        "lastEmitAt": _state["lastEmitAt"],
        "lastError": _state["lastError"],
        "targetHealthUrl": _state["targetHealthUrl"],
    }
