"""Persistence for captured inward confirmations.

Durable store is SQL Server. Evidence and audit rows commit atomically, with
tenant-scoped keys and changed-content replay rejection. Source money and dates
remain exact strings. In-memory operation requires explicit development opt-in.

This module NEVER creates or migrates schema at runtime and NEVER writes to any
payment/settlement/ledger table â€” only to its own evidence table.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from contextlib import contextmanager
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from .config import Settings
from .models import (
    AckSource,
    BankRole,
    InwardConfirmation,
    InwardStatement,
    StatementEntry,
    SystemAck,
)
from .provenance import exact_money, require_genuine_statement_source
from .scoped_evidence import build_event

logger = logging.getLogger("ici.store")


class EvidenceConflictError(ValueError):
    """A replay claims an existing evidence key with different content."""


def assert_may_act(cur, action: str) -> None:
    """Autonomy latch read locked until the caller's transaction completes.

    Standalone service: cannot import korenet_infrastructure at runtime, so the
    check is implemented inline against the same kore_control.autonomy_latch
    row. Fail-closed: no row or a non-ARMED state refuses the write."""
    cur.execute(
        "SELECT state FROM kore_control.autonomy_latch WITH (HOLDLOCK) WHERE id = 1"
    )
    row = cur.fetchone()
    if not row or str(row[0]).upper() != "ARMED":
        raise RuntimeError(f"Refused '{action}': autonomy latch not ARMED")


class InMemoryStore:
    """Process-local store (dev/test). Keyed on UETR (latest capture wins)."""

    def __init__(self) -> None:
        self._by_uetr: Dict[str, InwardConfirmation] = {}
        self._seen: set[Tuple[str, str, str]] = set()
        self._statements: Dict[Tuple[str, str, str, str], InwardStatement] = {}
        self._system_acks: Dict[Tuple[str, str, str], SystemAck] = {}
        self._lock = threading.Lock()

    def upsert(self, conf: InwardConfirmation, correlation_id: str = "") -> bool:
        key = (conf.uetr, conf.source.value, conf.bank_reference)
        with self._lock:
            is_new = key not in self._seen
            self._seen.add(key)
            self._by_uetr[conf.uetr] = conf
        return is_new

    def get(self, uetr: str) -> Optional[InwardConfirmation]:
        return self._by_uetr.get((uetr or "").strip().lower())

    def upsert_statement(self, stmt: InwardStatement, correlation_id: str = "") -> bool:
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

    def upsert_system_ack(self, ack: SystemAck, correlation_id: str = "") -> bool:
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


class SqlServerStore:
    """Tenant-bound, append-only evidence persistence via pyodbc."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if not settings.sql_connection_string:
            raise ValueError("ICI_SQL_CONNECTION_STRING is required")
        self._tenant_id = str(UUID(settings.tenant_id or ""))
        if settings.sql_timeout_s <= 0:
            raise ValueError("ICI_SQL_TIMEOUT_S must be positive")

    @contextmanager
    def _connect(self):
        import pyodbc

        conn = pyodbc.connect(
            self._settings.sql_connection_string,
            timeout=self._settings.sql_timeout_s,
            autocommit=False,
        )
        try:
            conn.timeout = self._settings.sql_timeout_s
            conn.execute("SET XACT_ABORT ON")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def _cursor(self, conn):
        cur = conn.cursor()
        try:
            yield cur
        finally:
            cur.close()

    def _fingerprint(self, evidence) -> str:
        if isinstance(evidence, InwardConfirmation):
            if evidence.amount != exact_money(
                evidence.amount, field="confirmation amount"
            ):
                raise ValueError(
                    "Confirmation amount must be an exact canonical source string"
                )
        data = asdict(evidence)
        data.pop("captured_at")
        if evidence.raw_payload is not None:
            actual = hashlib.sha256(evidence.raw_payload.encode("utf-8")).hexdigest()
            if evidence.raw_payload_hash != actual:
                raise ValueError("Source payload hash mismatch")
        return hashlib.sha256(
            json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    def _is_duplicate(self, cur, sql, params, fingerprint) -> bool:
        cur.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            return False
        if row[0] != fingerprint:
            raise EvidenceConflictError("Conflicting evidence replay refused")
        return True

    def _audit(self, cur, kind, fingerprint, correlation_id):
        cur.execute(
            "INSERT INTO settlement.inward_evidence_audit "
            "(tenant_id, evidence_kind, content_hash, correlation_id) VALUES (?,?,?,?)",
            (self._tenant_id, kind, fingerprint, correlation_id),
        )

    def upsert(self, conf: InwardConfirmation, correlation_id: str = "") -> bool:
        fingerprint = self._fingerprint(conf)
        sql = (
            "INSERT INTO settlement.inward_confirmations "
            "(tenant_id, content_hash, uetr, source, bank_reference, swift, bank_name, bank_role, amount, "
            " currency, ack_status, value_date, related_reference, raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
        )
        params = (
            self._tenant_id,
            fingerprint,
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
            with self._cursor(conn) as cur:
                assert_may_act(cur, "inward_confirmation_upsert")
                if self._is_duplicate(
                    cur,
                    "SELECT content_hash FROM settlement.inward_confirmations WITH (UPDLOCK,HOLDLOCK) "
                    "WHERE tenant_id = ? AND uetr = ? AND source = ? AND bank_reference = ?",
                    (
                        self._tenant_id,
                        conf.uetr,
                        conf.source.value,
                        conf.bank_reference,
                    ),
                    fingerprint,
                ):
                    self._audit(
                        cur, "confirmation_duplicate", fingerprint, correlation_id
                    )
                    return False
                cur.execute(sql, params)
                self._audit(cur, "confirmation", fingerprint, correlation_id)
        return True

    def capture_scoped_confirmation(
        self, conf: InwardConfirmation, reporting_bank: str
    ) -> bool:
        if not conf.raw_payload or not conf.raw_payload_hash:
            raise ValueError(
                "Scoped evidence requires original source bytes and digest"
            )
        fingerprint = self._fingerprint(conf)
        event = build_event(self._tenant_id, reporting_bank, conf, fingerprint)
        source_key = hashlib.sha256(
            json.dumps(
                [
                    self._tenant_id,
                    reporting_bank,
                    conf.uetr,
                    conf.source.value,
                    conf.bank_reference,
                ],
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                assert_may_act(cur, "inward_confirmation_upsert")
                # Allocate sequences in commit order within each scoped feed.
                cur.execute(
                    "SET NOCOUNT ON; DECLARE @result int; EXEC @result = sys.sp_getapplock "
                    "@Resource=?, @LockMode='Exclusive', @LockOwner='Transaction', "
                    "@LockTimeout=?; SELECT @result;",
                    (
                        f"ici-feed:{self._tenant_id}:{reporting_bank}",
                        self._settings.sql_timeout_s * 1000,
                    ),
                )
                if cur.fetchone()[0] < 0:
                    raise RuntimeError("Could not serialize inward evidence feed")
                if self._is_duplicate(
                    cur,
                    "SELECT content_hash FROM settlement.inward_confirmation_events "
                    "WHERE tenant_id=? AND reporting_bank_bic=? AND source_key=?",
                    (self._tenant_id, reporting_bank, source_key),
                    fingerprint,
                ):
                    return False
                cur.execute(
                    "INSERT INTO settlement.inward_confirmation_events "
                    "(tenant_id, reporting_bank_bic, source_key, content_hash, event_id, envelope, raw_payload) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (
                        self._tenant_id,
                        reporting_bank,
                        source_key,
                        fingerprint,
                        event["eventId"],
                        json.dumps(event, separators=(",", ":")),
                        conf.raw_payload,
                    ),
                )
        return True

    def read_confirmation_events(
        self, reporting_bank: str, after: int, limit: int
    ) -> list[dict]:
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                cur.execute(
                    "SELECT TOP (?) sequence_id, envelope FROM settlement.inward_confirmation_events "
                    "WHERE tenant_id=? AND reporting_bank_bic=? AND sequence_id>? ORDER BY sequence_id",
                    (limit, self._tenant_id, reporting_bank, after),
                )
                return [
                    {"sequence": row[0], **json.loads(row[1])} for row in cur.fetchall()
                ]

    def get(self, uetr: str) -> Optional[InwardConfirmation]:
        uetr = (uetr or "").strip().lower()
        if not uetr:
            return None
        sql = (
            "SELECT TOP (1) uetr, source, bank_reference, swift, bank_name, bank_role, amount, "
            " currency, ack_status, value_date, related_reference, raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload "
            "FROM settlement.inward_confirmations WHERE tenant_id = ? AND uetr = ? "
            "ORDER BY captured_at DESC, id DESC"
        )
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                cur.execute(sql, (self._tenant_id, uetr))
                row = cur.fetchone()
        if not row:
            return None
        return InwardConfirmation(
            uetr=row[0],
            source=AckSource(row[1]),
            bank_reference=row[2],
            swift=row[3],
            bank_name=row[4],
            bank_role=BankRole(row[5]),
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

    def upsert_statement(self, stmt: InwardStatement, correlation_id: str = "") -> bool:
        """Insert a statement and its entries in ONE transaction.

        A statement without its lines is worse than no statement at all, so the
        header and the entries commit together or not at all.
        """
        # Last gate before the row exists: only a bank-originated statement
        # message may reach settlement.inward_statements.
        require_genuine_statement_source(stmt.source)
        fingerprint = self._fingerprint(stmt)
        header_sql = (
            "INSERT INTO settlement.inward_statements "
            "(tenant_id, content_hash, statement_reference, account, source, statement_number, sequence_number, "
            " opening_balance, opening_balance_date, closing_balance, "
            " closing_balance_date, currency, swift, bank_name, entry_count, "
            " raw_payload_hash, captured_at, evidence_ref, raw_payload) "
            "OUTPUT INSERTED.id VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
        )
        entry_sql = (
            "INSERT INTO settlement.inward_statement_entries "
            "(tenant_id, statement_id, line_number, value_date, entry_date, credit_debit, "
            " is_reversal, amount, currency, transaction_type, "
            " account_owner_reference, account_servicer_reference, supplementary, "
            " narrative, uetr, account) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)"
        )
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                if self._is_duplicate(
                    cur,
                    "SELECT content_hash FROM settlement.inward_statements WITH (UPDLOCK,HOLDLOCK) "
                    "WHERE tenant_id = ? AND source = ? AND account = ? AND statement_reference = ? "
                    "AND statement_number_key = ?",
                    (
                        self._tenant_id,
                        stmt.source.value,
                        stmt.account,
                        stmt.statement_reference,
                        stmt.statement_number or "",
                    ),
                    fingerprint,
                ):
                    self._audit(cur, "statement_duplicate", fingerprint, correlation_id)
                    return False
                cur.execute(
                    header_sql,
                    (
                        self._tenant_id,
                        fingerprint,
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
                    raise RuntimeError("Statement insert returned no identity")
                statement_id = row[0]
                for line_no, entry in enumerate(stmt.entries, start=1):
                    cur.execute(
                        entry_sql,
                        (
                            self._tenant_id,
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
                self._audit(cur, "statement", fingerprint, correlation_id)
        return True

    def get_statements(self, account: str, limit: int = 50) -> List[InwardStatement]:
        account = (account or "").strip()
        if not account:
            return []
        header_sql = (
            "SELECT TOP (?) id, statement_reference, account, source, statement_number, "
            " sequence_number, opening_balance, opening_balance_date, "
            " closing_balance, closing_balance_date, currency, swift, bank_name, "
            " raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload "
            "FROM settlement.inward_statements WHERE tenant_id = ? AND account = ? "
            "ORDER BY captured_at DESC, id DESC"
        )
        entry_sql = (
            "SELECT value_date, entry_date, credit_debit, is_reversal, amount, "
            " currency, transaction_type, account_owner_reference, "
            " account_servicer_reference, supplementary, narrative, uetr "
            "FROM settlement.inward_statement_entries WHERE tenant_id = ? AND statement_id = ? "
            "ORDER BY line_number"
        )
        out: List[InwardStatement] = []
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                if not 1 <= int(limit) <= 500:
                    raise ValueError("Statement limit must be between 1 and 500")
                cur.execute(header_sql, (int(limit), self._tenant_id, account))
                headers = cur.fetchall()
                for h in headers:
                    cur.execute(entry_sql, (self._tenant_id, h[0]))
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
                            raw_payload=h[16],
                            entries=entries,
                        )
                    )
        return out

    def upsert_system_ack(self, ack: SystemAck, correlation_id: str = "") -> bool:
        fingerprint = self._fingerprint(ack)
        if not (ack.mir or ack.mur):
            raise ValueError("MIR or MUR required")
        sql = (
            "INSERT INTO settlement.inward_system_acks "
            "(tenant_id, content_hash, source, mir, mur, reason_code, receiver, delivered, raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
        )
        params = (
            self._tenant_id,
            fingerprint,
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
            with self._cursor(conn) as cur:
                if self._is_duplicate(
                    cur,
                    "SELECT content_hash FROM settlement.inward_system_acks WITH (UPDLOCK,HOLDLOCK) "
                    "WHERE tenant_id = ? AND source = ? AND mir_key = ? AND mur_key = ?",
                    (self._tenant_id, ack.source.value, ack.mir or "", ack.mur or ""),
                    fingerprint,
                ):
                    self._audit(
                        cur, "system_ack_duplicate", fingerprint, correlation_id
                    )
                    return False
                cur.execute(sql, params)
                self._audit(cur, "system_ack", fingerprint, correlation_id)
        return True

    def get_system_ack(self, reference: str) -> Optional[SystemAck]:
        reference = (reference or "").strip()
        if not reference:
            return None
        sql = (
            "SELECT TOP (1) source, mir, mur, reason_code, receiver, delivered, "
            " raw_payload_hash, "
            " captured_at, evidence_ref, raw_payload "
            "FROM settlement.inward_system_acks WHERE tenant_id = ? AND (mir = ? OR mur = ?) "
            "ORDER BY captured_at DESC, id DESC"
        )
        with self._connect() as conn:
            with self._cursor(conn) as cur:
                cur.execute(sql, (self._tenant_id, reference, reference))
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
            raw_payload=row[9],
        )


def build_store(settings: Settings):
    """Return SQL Server persistence or an explicitly enabled development store."""
    if settings.persistence_enabled:
        return SqlServerStore(settings)
    if not settings.allow_in_memory:
        raise ValueError(
            "ICI_SQL_CONNECTION_STRING required; development needs ICI_ALLOW_IN_MEMORY=true"
        )
    logger.warning(
        json.dumps(
            {
                "severity": "MEDIUM",
                "source": "ici.store.build_store",
                "message": "Development in-memory store enabled; not durably persisted.",
            }
        )
    )
    return InMemoryStore()
