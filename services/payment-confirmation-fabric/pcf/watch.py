"""Confirmation watch loop — re-evaluates open payments, emits transitions.

Scans railsync.canonical_payment for payments updated inside the watch
window (or not yet terminal), evaluates the dimensioned state, and emits a
krpt.payment.* event to payment.confirmation.events whenever the dimensioned
state CHANGES. Read-only on the DB; dedupe via deterministic message IDs.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from typing import Dict, Optional

from . import engine, source_factory
from .events import EventPublisher

logger = logging.getLogger("pcf.watch")

_INTERVAL = int(os.environ.get("PCF_WATCH_INTERVAL_S", "120"))
_WINDOW_H = int(os.environ.get("PCF_WATCH_WINDOW_H", "72"))

# Leader election: at replicas>1 every pod would sweep and emit the same
# transitions. Downstream dedupe uses deterministic message ids, but only the
# fencing-token holder should sweep at all — it halves the DB read load and
# removes the duplicate-emit window entirely. Without a shared lease backend
# the local file store keeps today's behaviour (each replica leads itself —
# see KORENET_SQL_CONNECTION_STRING / KORENET_LEASE_DIR before relying on
# multi-replica dedupe).
try:
    import fencing

    _elector = fencing.elector_from_env(
        "pcf-confirmation-watch", ttl_s=max(30.0, _INTERVAL * 2)
    )
except Exception as _fencing_exc:  # pragma: no cover - module absent pre-deploy
    logger.warning("fencing unavailable (%s) — watch loop unfenced", _fencing_exc)
    _elector = None


def _is_sweep_leader() -> bool:
    if _elector is None:
        return True
    return _elector.acquire_or_renew()


_last: Dict[str, str] = {}  # uetr -> combined state hash
_last_nostro: Dict[str, str] = {}  # uetr -> last nostro dimension state
_stats = {
    "sweeps": 0,
    "payments": 0,
    "emitted_total": 0,
    "coverage_processed_total": 0,
    "coverage_errors_total": 0,
    "last_sweep_at": None,
    "last_error": None,
}

_RESPONSE_COORDINATOR = None


def status() -> dict:
    return dict(_stats, tracked=len(_last))


def response_coordinator():
    """Durable v1.4 failed-response coordinator, fail-closed in production.

    The coordinator is deliberately separate from the payment-state transition
    publisher: it writes coverage/incident evidence state and publishes the
    Payment/Settlement Errors incident topics. It has no payment execution or
    resend authority.
    """
    global _RESPONSE_COORDINATOR
    if os.environ.get("PCF_FAILED_RESPONSE_ENABLED", "true").lower() != "true":
        return None
    if _RESPONSE_COORDINATOR is not None:
        return _RESPONSE_COORDINATOR
    try:
        from .payment_response import coordinator_from_env
        from .state_mssql import STATE as OPERATIONAL_STATE

        discrepancy_register = None
        try:
            from .ledger_api import DISCREPANCIES

            discrepancy_register = DISCREPANCIES
        except Exception as exc:
            logger.warning(
                "ledger discrepancy register unavailable for failed-response handling: %s",
                exc,
            )
        _RESPONSE_COORDINATOR = coordinator_from_env(
            OPERATIONAL_STATE.store(),
            discrepancy_register=discrepancy_register,
            case_register=OPERATIONAL_STATE.cases(),
        )
        return _RESPONSE_COORDINATOR
    except Exception as exc:
        logger.error("failed-payment response coordinator unavailable: %s", exc)
        return None


def reset_response_coordinator() -> None:
    """Test hook: clear the lazily constructed coordinator."""
    global _RESPONSE_COORDINATOR
    _RESPONSE_COORDINATOR = None


def _hash(report) -> str:
    return hashlib.sha256(
        "|".join(
            getattr(report, f"{n}_state")
            for n in (
                "source",
                "nostro",
                "settlement",
                "destination",
                "beneficiary",
                "reconciliation",
            )
        ).encode()
    ).hexdigest()


def _nostro_account(payment: dict) -> Optional[str]:
    """Nostro-side account for krpt.nostro.* events — same resolution as
    ``nostro.expectation``; None when the payment row carries neither."""
    acct = (payment or {}).get("nostro_account_id") or (payment or {}).get(
        "receiving_account"
    )
    return str(acct) if acct else None


def _finality_vector(payment: dict, ev: dict, report, key: str):
    """Evaluate the Payment Finality Vector for emission. Computed lazily —
    only when a transition is actually emitted — and failures degrade to
    'no vector fields', never a fabricated one."""
    try:
        from .convergence import evaluate_convergence
        from .finality_vector import build_finality_vector
        from .profiles import profile_for_payment

        return build_finality_vector(
            evaluate_convergence(payment, ev, profile_for_payment(payment), report)
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("finality vector unavailable for %s: %s", key, exc)
        return None


def sweep(pub: EventPublisher) -> int:
    src = source_factory.adapter()
    if not source_factory.has_dsn():
        logger.warning(
            "no %s DSN — sweep skipped (fail closed)", source_factory.provider()
        )
        return 0
    conn = source_factory.connect(
        timeout_s=int(os.environ.get("PCF_SQL_CONNECT_TIMEOUT_S", "45"))
    )
    emitted = 0
    seen = 0
    try:
        rows = src.open_payments(conn, _WINDOW_H, 500)
        seen = len(rows)
        for row in rows:
            key = row["uetr"] or row["kore_id"]
            try:
                payment, ev = src.collect(key, conn=conn)
                rep = engine.evaluate(payment, ev)
            except Exception as exc:
                logger.error("eval failed %s: %s", key, exc)
                continue

            coordinator = response_coordinator()
            if coordinator is not None:
                try:
                    coordinator.process(payment, ev)
                    _stats["coverage_processed_total"] += 1
                except Exception as exc:
                    _stats["coverage_errors_total"] += 1
                    _stats["last_error"] = str(exc)
                    logger.error(
                        "failed-payment response handling failed %s: %s", key, exc
                    )
            else:
                # In production app startup verifies operational state before the
                # loop can lead; absence here means local/test configuration or a
                # startup failure already reflected by readiness. It is counted,
                # never silently ignored.
                _stats["coverage_errors_total"] += 1

            h = _hash(rep)
            if _last.get(key) != h:
                prev_nostro = _last_nostro.get(key)
                fv = _finality_vector(payment, ev, rep, key)
                if pub.emit_transition(
                    payment, _last.get(key), rep, finality_vector=fv
                ):
                    emitted += 1
                if rep.nostro_state != "UNKNOWN" and rep.nostro_state != prev_nostro:
                    pub.emit_nostro(
                        rep, prev_nostro, account_id=_nostro_account(payment)
                    )
                _last[key] = h
                _last_nostro[key] = rep.nostro_state
    finally:
        conn.close()
        from datetime import datetime, timezone

        _stats.update(
            sweeps=_stats["sweeps"] + 1,
            payments=seen,
            emitted_total=_stats["emitted_total"] + emitted,
            last_sweep_at=datetime.now(timezone.utc).isoformat(),
        )
    return emitted


def start() -> Optional[threading.Thread]:
    if os.environ.get("PCF_WATCH_ENABLED", "false").lower() != "true":
        logger.info("watch loop disabled (PCF_WATCH_ENABLED != true)")
        return None
    pub = EventPublisher()

    def _loop():
        logger.info("confirmation watch loop started (interval=%ss)", _INTERVAL)
        while True:
            try:
                if _is_sweep_leader():
                    n = sweep(pub)
                    if n:
                        logger.info("emitted %d confirmation transitions", n)
                else:
                    logger.debug("sweep skipped: not leader")
            except Exception as exc:
                _stats["last_error"] = str(exc)
                logger.error("sweep failed: %s", exc)
            time.sleep(_INTERVAL)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return t
