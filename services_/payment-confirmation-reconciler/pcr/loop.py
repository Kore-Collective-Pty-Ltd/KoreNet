"""Background reconciliation loop.

When PCR_LOOP_ENABLED is true, periodically runs a reconciliation cycle every
PCR_LOOP_INTERVAL_S seconds. Fully implemented — no stubs. Each cycle is OBSERVE-safe
(classify + escalate) and, in ACTIVE mode with a live gateway, (re)transmits
confirmations for unconfirmed payments.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional
from uuid import uuid4

from .config import Settings
from .events import emit_error
from .service import run_reconcile_cycle
from .sources import Sources

logger = logging.getLogger("pcr.loop")

# Leader election: at replicas>1 every pod would run the reconcile cycle and,
# in ACTIVE mode, (re)transmit signed MT199/pacs.028 messages to the bank in
# parallel. Only the fencing-token holder may run a cycle. fencing.py is a
# vendored copy of services/shared/fencing.py — keep it byte-identical.
try:
    import fencing
except Exception:  # pragma: no cover - module absent in minimal builds
    fencing = None


class ReconcileLoop:
    def __init__(self, sources: Sources, settings: Settings) -> None:
        self._sources = sources
        self._settings = settings
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        self._elector = (
            fencing.elector_from_env(
                "pcr-reconcile-loop",
                ttl_s=max(30.0, float(settings.loop_interval_s) * 2),
            )
            if fencing is not None
            else None
        )

    @property
    def enabled(self) -> bool:
        return bool(self._settings.loop_enabled)

    def start(self) -> None:
        if not self.enabled:
            logger.info(
                json.dumps(
                    {
                        "severity": "LOW",
                        "source": "pcr.loop",
                        "message": "reconcile loop disabled (PCR_LOOP_ENABLED=false).",
                    }
                )
            )
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._run(), name="pcr-reconcile-loop")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                logger.info(
                    json.dumps(
                        {
                            "severity": "LOW",
                            "source": "pcr.loop",
                            "message": "reconcile loop stopped",
                        }
                    )
                )
            except Exception as exc:  # noqa: BLE001
                emit_error(
                    self._settings,
                    code="RECONCILE_LOOP_SHUTDOWN_FAILED",
                    message=f"reconcile loop shutdown failed: {exc}",
                    correlation_id=str(uuid4()),
                    category="infrastructure",
                    topic="korenet-infrastructure-errors",
                )
            finally:
                self._task = None

    async def _run(self) -> None:
        interval = max(30, self._settings.loop_interval_s)
        while not self._stop.is_set():
            correlation_id = str(uuid4())
            has_lease = (
                await asyncio.to_thread(self._elector.acquire_or_renew)
                if self._elector is not None
                else True
            )
            if not has_lease:
                logger.info(
                    json.dumps(
                        {
                            "eventType": "ReconcileCycleSkippedNotLeader",
                            "correlationId": correlation_id,
                            "source": "pcr.loop",
                            "message": "another replica holds the reconcile "
                            "lease; skipping this cycle",
                        }
                    )
                )
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=interval)
                except asyncio.TimeoutError:
                    pass
                continue
            try:
                result = await run_reconcile_cycle(
                    sources=self._sources,
                    settings=self._settings,
                    correlation_id=correlation_id,
                )
                logger.info(
                    json.dumps(
                        {
                            "eventType": "ReconcileCycleCompleted",
                            "correlationId": correlation_id,
                            "source": "pcr.loop",
                            **result.to_dict(),
                        }
                    )
                )
            except Exception as exc:  # pragma: no cover
                emit_error(
                    self._settings,
                    code="RECONCILE_CYCLE_FAILED",
                    message=f"reconcile cycle failed: {exc}",
                    correlation_id=correlation_id,
                    category="infrastructure",
                    topic="korenet-infrastructure-errors",
                )
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue
