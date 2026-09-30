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

import psycopg2
import psycopg2.extras

from . import engine, pg_source
from .events import EventPublisher

logger = logging.getLogger("pcf.watch")

_INTERVAL = int(os.environ.get("PCF_WATCH_INTERVAL_S", "120"))
_WINDOW_H = int(os.environ.get("PCF_WATCH_WINDOW_H", "72"))

_OPEN_SQL = """
SELECT id, kore_id, uetr FROM railsync.canonical_payment
WHERE updated_at > now() - (%s * interval '1 hour')
   OR finality_state NOT IN ('END_TO_END_RECONCILED', 'CLOSED')
ORDER BY updated_at DESC
LIMIT 500
"""

_last: Dict[str, str] = {}  # uetr -> combined state hash
_last_nostro: Dict[str, str] = {}  # uetr -> last nostro dimension state
_stats = {
    "sweeps": 0,
    "payments": 0,
    "emitted_total": 0,
    "last_sweep_at": None,
    "last_error": None,
}


def status() -> dict:
    return dict(_stats, tracked=len(_last))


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


def _dsn() -> Optional[str]:
    raw = next(
        (
            os.environ.get(e)
            for e in ("KORENET_PG_CONNECTION_STRING", "POSTGRES_CONNECTION_STRING")
        ),
        None,
    )
    return pg_source._normalize_dsn(raw) if raw else None


def sweep(pub: EventPublisher) -> int:
    dsn = _dsn()
    if not dsn:
        logger.warning("no PG DSN — sweep skipped (fail closed)")
        return 0
    conn = psycopg2.connect(
        dsn, options="-c default_transaction_read_only=on " "-c statement_timeout=20000"
    )
    emitted = 0
    seen = 0
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(_OPEN_SQL, [_WINDOW_H])
        rows = cur.fetchall()
        seen = len(rows)
        for row in rows:
            key = row["uetr"] or row["kore_id"]
            try:
                payment, ev = pg_source.collect(key, conn=conn)
                rep = engine.evaluate(payment, ev)
            except Exception as exc:
                logger.error("eval failed %s: %s", key, exc)
                continue
            h = _hash(rep)
            if _last.get(key) != h:
                prev_nostro = _last_nostro.get(key)
                if pub.emit_transition(payment, _last.get(key), rep):
                    emitted += 1
                if rep.nostro_state != "UNKNOWN" and rep.nostro_state != prev_nostro:
                    pub.emit_nostro(rep, prev_nostro)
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
                n = sweep(pub)
                if n:
                    logger.info("emitted %d confirmation transitions", n)
            except Exception as exc:
                _stats["last_error"] = str(exc)
                logger.error("sweep failed: %s", exc)
            time.sleep(_INTERVAL)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return t
