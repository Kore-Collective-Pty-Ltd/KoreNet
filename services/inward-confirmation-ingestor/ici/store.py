"""Persistence for captured inward confirmations.

Durable store is PostgreSQL (table ``inward_confirmations``, see the migration in
db/migrations). Writes are parameterized and idempotent on ``(uetr, source,
bank_reference)``. When no DSN is configured the service uses an in-memory store
(dev/test only) and logs that captures are not durably persisted — it never
silently drops a real capture without an audit line.

This module NEVER creates or migrates schema at runtime and NEVER writes to any
payment/settlement/ledger table — only to its own evidence table.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Dict, Optional, Tuple

from .config import Settings
from .models import AckSource, InwardConfirmation

logger = logging.getLogger("ici.store")


class InMemoryStore:
    """Process-local store (dev/test). Keyed on UETR (latest capture wins)."""

    def __init__(self) -> None:
        self._by_uetr: Dict[str, InwardConfirmation] = {}
        self._seen: set[Tuple[str, str, str]] = set()
        self._lock = threading.Lock()

    def upsert(self, conf: InwardConfirmation) -> bool:
        key = (conf.uetr, conf.source.value, conf.bank_reference)
        with self._lock:
            is_new = key not in self._seen
            self._seen.add(key)
            self._by_uetr[conf.uetr] = conf
        return is_new

    def get(self, uetr: str) -> Optional[InwardConfirmation]:
        return self._by_uetr.get((uetr or "").strip().lower())


class PostgresStore:
    """Durable store backed by PostgreSQL via psycopg (parameterized, idempotent)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _connect(self):
        import psycopg  # imported lazily so in-memory/dev needs no driver

        return psycopg.connect(
            self._settings.pg_dsn, connect_timeout=int(self._settings.pg_timeout_s)
        )

    def upsert(self, conf: InwardConfirmation) -> bool:
        sql = (
            "INSERT INTO settlement.inward_confirmations "
            "(uetr, source, bank_reference, swift, bank_name, bank_role, amount, "
            " currency, ack_status, value_date, related_reference, raw_payload_hash, "
            " captured_at, evidence_ref) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (uetr, source, bank_reference) DO NOTHING"
        )
        params = (
            conf.uetr,
            conf.source.value,
            conf.bank_reference,
            conf.swift,
            conf.bank_name,
            conf.bank_role.value,
            conf.amount,
            conf.currency,
            conf.ack_status,
            conf.value_date,
            conf.related_reference,
            conf.raw_payload_hash,
            conf.captured_at,
            conf.evidence_ref,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                inserted = cur.rowcount == 1
            conn.commit()
        return inserted

    def get(self, uetr: str) -> Optional[InwardConfirmation]:
        uetr = (uetr or "").strip().lower()
        if not uetr:
            return None
        sql = (
            "SELECT uetr, source, bank_reference, swift, bank_name, bank_role, amount, "
            " currency, ack_status, value_date, related_reference, raw_payload_hash, "
            ' to_char(captured_at,\'YYYY-MM-DD"T"HH24:MI:SS"Z"\'), evidence_ref '
            "FROM settlement.inward_confirmations WHERE uetr = %s "
            "ORDER BY captured_at DESC LIMIT 1"
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (uetr,))
                row = cur.fetchone()
        if not row:
            return None
        return InwardConfirmation(
            uetr=row[0],
            source=AckSource(row[1]),
            bank_reference=row[2],
            swift=row[3],
            bank_name=row[4],
            bank_role=row[5],
            amount=row[6],
            currency=row[7],
            ack_status=row[8],
            value_date=row[9],
            related_reference=row[10],
            raw_payload_hash=row[11],
            captured_at=row[12],
            evidence_ref=row[13],
        )


def build_store(settings: Settings):
    """Return the durable Postgres store when configured, else in-memory (dev)."""
    if settings.persistence_enabled:
        return PostgresStore(settings)
    logger.warning(
        json.dumps(
            {
                "severity": "MEDIUM",
                "source": "ici.store.build_store",
                "message": "ICI_PG_CONNECTION_STRING unset; captures are in-memory only "
                "(not durably persisted). Configure PG for production.",
            }
        )
    )
    return InMemoryStore()
