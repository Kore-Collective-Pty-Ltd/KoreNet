"""KALEF continuous-loop worker.

Runs the learning fabric maintenance cycle on durable infrastructure —
independent of any interactive session (Omega-50 §4):

  sweep 1: knowledge freshness (INDEXED → STALE on validUntil expiry)
  sweep 2: memory retention (expiresAtUtc → expired flag)
  sweep 3: outcome backlog — recorded outcomes still unverified for
           financial domains get surfaced as audit events, never silently
           reinforced.
  sweep 4: drift report emission for the control plane.

The worker shares the same MSSQL store as the API — pods scale and die
independently. KALEF_REQUIRE_MSSQL=1 fails closed without durable storage.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone

import store as storemod
from essl_worker import configured_inbox, process_one
from events import EventPublisher, new_correlation_id
from knowledge import KnowledgeEngine, MemoryGovernor
from predictive import PredictiveEngine

import db as dbmod

SERVICE = "kalef-worker"
VERSION = "0.1.1"
SLEEP = int(os.getenv("KALEF_WORKER_SLEEP_SECONDS", "60"))

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


def sweep(store: storemod.MemoryStore, publisher: EventPublisher) -> dict:
    knowledge = KnowledgeEngine(store, publisher)
    memory = MemoryGovernor(store, publisher)
    predictive = PredictiveEngine(store, publisher)

    result = {"atUtc": datetime.now(timezone.utc).isoformat()}

    result["freshness"] = knowledge.freshness_sweep()
    result["memory"] = memory.expire_sweep()

    unverified_financial = [
        o["id"]
        for o in store.find("outcome")
        if not o.get("verified")
        and set(o.get("domains") or [])
        & {
            "settlement",
            "liquidity",
            "crypto",
            "banking",
            "treasury",
            "financial",
            "payments",
            "custody",
        }
    ]
    result["unverifiedFinancialOutcomes"] = unverified_financial
    if unverified_financial:
        publisher.emit(
            "kalef.outcomes.unverified_financial",
            new_correlation_id(),
            {"outcomeIds": unverified_financial},
            severity="MEDIUM",
        )

    drift = predictive.drift_report()
    result["driftedModels"] = [d["modelId"] for d in drift]
    if drift:
        publisher.emit(
            "kalef.models.drift_detected",
            new_correlation_id(),
            {"models": drift},
            severity="MEDIUM",
        )
    return result


def main() -> None:
    dbmod.require_satisfied()
    store = storemod.get_store()
    publisher = EventPublisher(service=SERVICE, version=VERSION, logger=_log)
    inbox = configured_inbox()
    _log.info(
        json.dumps(
            {
                "service": SERVICE,
                "version": VERSION,
                "backend": type(store).__name__,
                "sleep": SLEEP,
                "msg": "kalef worker started",
            }
        )
    )
    while True:
        try:
            result = sweep(store, publisher)
            _log.info(json.dumps({"service": SERVICE, "sweep": result}))
        except Exception as exc:  # surface, keep looping — NO_SILENT_FAILURES
            _log.error(
                json.dumps(
                    {
                        "service": SERVICE,
                        "error": str(exc),
                        "msg": "sweep failed; retrying next cycle",
                    }
                )
            )
        if inbox is not None:
            try:
                # One bounded claim per maintenance cycle; no raw artifacts in logs.
                _log.info(json.dumps({"service": SERVICE, "essl": process_one(inbox)}))
            except Exception:
                _log.error(
                    json.dumps(
                        {
                            "service": SERVICE,
                            "essl": "TECHNICALLY_BLOCKED",
                            "msg": "inbox unavailable or lease uncertain; reconcile next cycle",
                        }
                    )
                )
        time.sleep(SLEEP)


if __name__ == "__main__":
    main()
