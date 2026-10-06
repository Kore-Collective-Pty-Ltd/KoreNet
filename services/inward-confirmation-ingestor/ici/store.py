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
from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import (
    AckSource,
    InwardConfirmation,
    InwardStatement,
    StatementEntry,
    SystemAck,
)
from .provenance import require_genuine_statement_source

logger = logging.getLogger("ici.store")


def assert_may_act(cur, action: str) -> None:
    """Autonomy latch — FOR SHARE read on the caller's transaction.

    Standalone service: cannot import korenet_infrastructure at runtime, so the
    check is implemented inline against the same kore_control.autonomy_latch
    row. Fail-closed: no row or a non-ARMED state refuses the write."""
    cur.execute(
        "SELECT state FROM kore_control.autonomy_latch WHERE id = 1 FOR SHARE"
    )
    row = cur.fetchone()
    if not row or str(row[0]).upper() != "ARMED":
        raise RuntimeError(
            f"Refused '{action}': autonomy latch not ARMED"
        )


class InMemoryStore:
    """Process-local store (dev/test). Keyed on UETR (latest capture wins)."""

    def __init__(self) -> None:
        self._by_uetr: Dict[str, InwardConfirmation] = {}
        self._seen: set[Tuple[str, str, str]] = set()
        self._statements: Dict[Tuple[str, str, str, str], InwardStatement] = {}
        self._system_acks: Dict[Tuple[str, str, str], SystemAck] = {}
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

    def upsert_statement(self, stmt: InwardStatement) -> bool:
        require_genuine_statement_source(stmt.source)
        key = (
            stmt.source.value,
            stmt.account,
            stmt.statement_reference,
            stmt.statement_number or "",
        )
        with self._lock:
            is_new = key not in self._statements
            self._statements[key] = stmt
        return is_new

    def get_statements(self, account: str, limit: int = 50) -> List[InwardStatement]:
        account = (account or "").strip()
        with self._lock:
            found = [s for s in self._statements.values() if s.account == account]
        found.sort(key=lambda s: s.captured_at, reverse=True)
        return found[:limit]

    def upsert_system_ack(self, ack: SystemAck) -> bool:
        key = (ack.source.value, ack.mir or "", ack.mur or "")
        with self._lock:
            is_new = key not in self._system_acks
            self._system_acks[key] = ack
        return is_new

    def get_system_ack(self, reference: str) -> Optional[SystemAck]:
        reference = (reference or "").strip()
        if not reference:
            return None
        with self._lock:
            for ack in self._system_acks.values():
                if reference in (ack.mir, ack.mur):
                    return ack
        return None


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
            " captured_at, evidence_ref, raw_payload) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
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
            conf.raw_payload,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                assert_may_act(cur, "inward_confirmation_upsert")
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
            ' to_char(captured_at,\'YYYY-MM-DD"T"HH24:MI:SS"Z"\'), evidence_ref, raw_payload '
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
            # numeric(38,4) comes back as Decimal; money stays an exact string.
            amount=str(row[6]) if row[6] is not None else None,
            currency=row[7],
            ack_status=row[8],
            value_date=row[9],
            related_reference=row[10],
            raw_payload_hash=row[11],
            captured_at=row[12],
            evidence_ref=row[13],
            raw_payload=row[14],
        )

    def upsert_statement(self, stmt: InwardStatement) -> bool:
        """Insert a statement and its entries in ONE transaction.

        A statement without its lines is worse than no statement at all, so the
        header and the entries commit together or not at all.
        """
        # Last gate before the row exists: only a bank-originated statement
        # message may reach settlement.inward_statements.
        require_genuine_statement_source(stmt.source)
        header_sql = (
            "INSERT INTO settlement.inward_statements "
            "(statement_reference, account, source, statement_number, sequence_number, "
            " opening_balance, opening_balance_date, closing_balance, "
            " closing_balance_date, currency, swift, bank_name, entry_count, "
            " raw_payload_hash, captured_at, evidence_ref, raw_payload) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (source, account, statement_reference, "
            "             COALESCE(statement_number, '')) DO NOTHING "
            "RETURNING id"
        )
        entry_sql = (
            "INSERT INTO settlement.inward_statement_entries "
            "(statement_id, line_number, value_date, entry_date, credit_debit, "
            " is_reversal, amount, currency, transaction_type, "
            " account_owner_reference, account_servicer_reference, supplementary, "
            " narrative, uetr, account) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (statement_id, line_number) DO NOTHING"
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    header_sql,
                    (
                        stmt.statement_reference,
                        stmt.account,
                        stmt.source.value,
                        stmt.statement_number,
                        stmt.sequence_number,
                        stmt.opening_balance,
                        stmt.opening_balance_date,
                        stmt.closing_balance,
                        stmt.closing_balance_date,
                        stmt.currency,
                        stmt.swift,
                        stmt.bank_name,
                        len(stmt.entries),
                        stmt.raw_payload_hash,
                        stmt.captured_at,
                        stmt.evidence_ref,
                        stmt.raw_payload,
                    ),
                )
                row = cur.fetchone()
                if row is None:
                    conn.rollback()
                    return False  # already captured — idempotent no-op
                statement_id = row[0]
                for line_no, entry in enumerate(stmt.entries, start=1):
                    cur.execute(
                        entry_sql,
                        (
                            statement_id,
                            line_no,
                            entry.value_date,
                            entry.entry_date,
                            entry.credit_debit,
                            entry.is_reversal,
                            entry.amount,
                            entry.currency,
                            entry.transaction_type,
                            entry.account_owner_reference,
                            entry.account_servicer_reference,
                            entry.supplementary,
                            entry.narrative,
                            entry.uetr,
                            stmt.account,
                        ),
                    )
            conn.commit()
        return True

    def get_statements(self, account: str, limit: int = 50) -> List[InwardStatement]:
        account = (account or "").strip()
        if not account:
            return []
        header_sql = (
            "SELECT id, statement_reference, account, source, statement_number, "
            " sequence_number, opening_balance, opening_balance_date, "
            " closing_balance, closing_balance_date, currency, swift, bank_name, "
            " raw_payload_hash, "
            ' to_char(captured_at,\'YYYY-MM-DD"T"HH24:MI:SS"Z"\'), evidence_ref '
            "FROM settlement.inward_statements WHERE account = %s "
            "ORDER BY captured_at DESC LIMIT %s"
        )
        entry_sql = (
            "SELECT value_date, entry_date, credit_debit, is_reversal, amount, "
            " currency, transaction_type, account_owner_reference, "
            " account_servicer_reference, supplementary, narrative, uetr "
            "FROM settlement.inward_statement_entries WHERE statement_id = %s "
            "ORDER BY line_number"
        )
        out: List[InwardStatement] = []
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(header_sql, (account, int(limit)))
                headers = cur.fetchall()
                for h in headers:
                    cur.execute(entry_sql, (h[0],))
                    entries = tuple(
                        StatementEntry(
                            value_date=e[0],
                            entry_date=e[1],
                            credit_debit=e[2],
                            is_reversal=bool(e[3]),
                            amount=str(e[4]) if e[4] is not None else None,
                            currency=e[5],
                            transaction_type=e[6],
                            account_owner_reference=e[7],
                            account_servicer_reference=e[8],
                            supplementary=e[9],
                            narrative=e[10],
                            uetr=e[11],
                        )
                        for e in cur.fetchall()
                    )
                    out.append(
                        InwardStatement(
                            statement_reference=h[1],
                            account=h[2],
                            source=AckSource(h[3]),
                            statement_number=h[4],
                            sequence_number=h[5],
                            opening_balance=str(h[6]) if h[6] is not None else None,
                            opening_balance_date=h[7],
                            closing_balance=str(h[8]) if h[8] is not None else None,
                            closing_balance_date=h[9],
                            currency=h[10],
                            swift=h[11],
                            bank_name=h[12],
                            raw_payload_hash=h[13],
                            captured_at=h[14],
                            evidence_ref=h[15],
                            entries=entries,
                        )
                    )
        return out

    def upsert_system_ack(self, ack: SystemAck) -> bool:
        sql = (
            "INSERT INTO settlement.inward_system_acks "
            "(source, mir, mur, reason_code, receiver, delivered, raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (source, COALESCE(mir, ''), COALESCE(mur, '')) DO NOTHING"
        )
        params = (
            ack.source.value,
            ack.mir,
            ack.mur,
            ack.reason_code,
            ack.receiver,
            ack.delivered,
            ack.raw_payload_hash,
            ack.captured_at,
            ack.evidence_ref,
            ack.raw_payload,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                inserted = cur.rowcount == 1
            conn.commit()
        return inserted

    def get_system_ack(self, reference: str) -> Optional[SystemAck]:
        reference = (reference or "").strip()
        if not reference:
            return None
        sql = (
            "SELECT source, mir, mur, reason_code, receiver, delivered, "
            " raw_payload_hash, "
            ' to_char(captured_at,\'YYYY-MM-DD"T"HH24:MI:SS"Z"\'), evidence_ref '
            "FROM settlement.inward_system_acks WHERE mir = %s OR mur = %s "
            "ORDER BY captured_at DESC LIMIT 1"
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (reference, reference))
                row = cur.fetchone()
        if not row:
            return None
        return SystemAck(
            source=AckSource(row[0]),
            mir=row[1],
            mur=row[2],
            reason_code=row[3],
            receiver=row[4],
            delivered=bool(row[5]),
            raw_payload_hash=row[6],
            captured_at=row[7],
            evidence_ref=row[8],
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
