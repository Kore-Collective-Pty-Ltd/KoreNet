"""Persistent store for the Treasury Token Control Plane.

SQLite (stdlib) so the service is self-contained and fail-closed: every
financial state change, approval, reservation, audit event and reconciliation
exception is durable before the workflow advances. The audit_events table is
append-only — there are no UPDATE/DELETE paths in this module.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from domain import ReleaseRequest, WorkflowState, new_id, utcnow

_SCHEMA = """
CREATE TABLE IF NOT EXISTS release_requests (
    request_id TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    idempotency_key TEXT,
    state TEXT NOT NULL,
    beneficiary_id TEXT,
    legal_entity_id TEXT,
    asset TEXT NOT NULL,
    blockchain_network TEXT,
    transfer_amount TEXT NOT NULL,
    destination_wallet TEXT,
    source_vault TEXT,
    source_wallet TEXT,
    requested_by TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_rr_idem
    ON release_requests(idempotency_key) WHERE idempotency_key IS NOT NULL AND idempotency_key != '';
CREATE INDEX IF NOT EXISTS idx_rr_state ON release_requests(state);
CREATE INDEX IF NOT EXISTS idx_rr_correlation ON release_requests(correlation_id);

CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    approval_type TEXT NOT NULL,
    approver TEXT NOT NULL,
    role TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT,
    correlation_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(request_id, approval_type, approver)
);

CREATE TABLE IF NOT EXISTS reservations (
    reservation_id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    amount TEXT NOT NULL,
    network_fee TEXT NOT NULL,
    state TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    consumed_at TEXT,
    released_at TEXT,
    correlation_id TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    event_id TEXT PRIMARY KEY,
    request_id TEXT,
    correlation_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    actor TEXT,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_request ON audit_events(request_id);
CREATE INDEX IF NOT EXISTS idx_audit_correlation ON audit_events(correlation_id);

CREATE TABLE IF NOT EXISTS reconciliation_exceptions (
    exception_id TEXT PRIMARY KEY,
    request_id TEXT,
    classification TEXT,
    error_code TEXT NOT NULL,
    severity TEXT NOT NULL,
    detail TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'OPEN',
    correlation_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS funds_aggregates (
    classification TEXT NOT NULL,
    currency TEXT NOT NULL,
    authoritative_underlying_balance TEXT NOT NULL,
    eligible_backing TEXT NOT NULL,
    encumbered_balance TEXT NOT NULL,
    reserved_balance TEXT NOT NULL,
    available_balance TEXT NOT NULL,
    tokenized_amount TEXT NOT NULL,
    redeemed_amount TEXT NOT NULL,
    backing_ratio TEXT,
    reconciliation_variance TEXT NOT NULL,
    last_reconciled_at TEXT,
    reconciliation_status TEXT NOT NULL,
    source_ledger TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (classification, currency)
);

CREATE TABLE IF NOT EXISTS ledger_accounts (
    account_id TEXT PRIMARY KEY,
    classification TEXT,
    currency TEXT NOT NULL,
    account_type TEXT NOT NULL,
    balance TEXT NOT NULL,
    encumbered TEXT NOT NULL DEFAULT '0',
    reserved TEXT NOT NULL DEFAULT '0',
    eligible TEXT,
    tokenized TEXT NOT NULL DEFAULT '0',
    redeemed TEXT NOT NULL DEFAULT '0',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS beneficiaries (
    beneficiary_id TEXT PRIMARY KEY,
    legal_entity_id TEXT NOT NULL,
    display_name TEXT,
    kyc_status TEXT NOT NULL DEFAULT 'PENDING',
    kyb_status TEXT NOT NULL DEFAULT 'PENDING',
    aml_result TEXT NOT NULL DEFAULT 'PENDING',
    sanctions_result TEXT NOT NULL DEFAULT 'PENDING',
    transaction_monitoring TEXT NOT NULL DEFAULT 'PENDING',
    source_of_funds TEXT NOT NULL DEFAULT 'UNCONFIRMED',
    compliance_hold TEXT NOT NULL DEFAULT 'NONE',
    approved_purposes TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS beneficiary_wallets (
    wallet_id TEXT PRIMARY KEY,
    beneficiary_id TEXT NOT NULL,
    legal_entity_id TEXT NOT NULL,
    network TEXT NOT NULL,
    address TEXT NOT NULL,
    ownership_verified INTEGER NOT NULL DEFAULT 0,
    allowlisted INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'PENDING',
    evidence_ref TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(network, address)
);

CREATE TABLE IF NOT EXISTS event_outbox (
    outbox_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    payload TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    state TEXT NOT NULL DEFAULT 'PENDING',
    created_at TEXT NOT NULL,
    published_at TEXT
);
"""


class Store:
    """Thread-safe SQLite store. One connection per thread via check_same_thread=False
    is avoided; instead a single connection guarded by a lock (control-plane write
    volume is low and correctness > concurrency here)."""

    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def healthy(self) -> bool:
        try:
            self._query_one("SELECT 1")
            return True
        except Exception:
            return False

    # -- helpers ---------------------------------------------------------

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql: str, params: tuple = ()) -> List[sqlite3.Row]:
        with self._lock:
            return list(self._conn.execute(sql, params).fetchall())

    def _query_one(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        rows = self._query(sql, params)
        return rows[0] if rows else None

    # -- release requests --------------------------------------------------

    def save_request(self, req: ReleaseRequest) -> None:
        payload = json.dumps(req.as_dict())
        now = utcnow().isoformat()
        req.updated_at = now
        payload = json.dumps(req.as_dict())
        self._execute(
            """INSERT INTO release_requests
               (request_id, correlation_id, idempotency_key, state, beneficiary_id,
                legal_entity_id, asset, blockchain_network, transfer_amount,
                destination_wallet, source_vault, source_wallet, requested_by,
                created_at, updated_at, payload)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(request_id) DO UPDATE SET
                 state=excluded.state, payload=excluded.payload,
                 updated_at=excluded.updated_at""",
            (
                req.request_id,
                req.correlation_id,
                req.idempotency_key or None,
                req.state.value,
                req.beneficiary_id,
                req.legal_entity_id,
                req.asset,
                req.blockchain_network,
                str(req.transfer_amount),
                req.destination_wallet,
                req.source_vault,
                req.source_wallet,
                req.requested_by,
                req.created_at or now,
                now,
                payload,
            ),
        )

    def get_request(self, request_id: str) -> Optional[ReleaseRequest]:
        row = self._query_one(
            "SELECT payload FROM release_requests WHERE request_id=?", (request_id,)
        )
        return self._hydrate(row["payload"]) if row else None

    def find_by_idempotency_key(self, key: str) -> Optional[ReleaseRequest]:
        if not key:
            return None
        row = self._query_one(
            "SELECT payload FROM release_requests WHERE idempotency_key=?", (key,)
        )
        return self._hydrate(row["payload"]) if row else None

    def list_requests(
        self, state: Optional[str] = None, limit: int = 100
    ) -> List[ReleaseRequest]:
        if state:
            rows = self._query(
                "SELECT payload FROM release_requests WHERE state=? ORDER BY created_at DESC LIMIT ?",
                (state, limit),
            )
        else:
            rows = self._query(
                "SELECT payload FROM release_requests ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        return [self._hydrate(r["payload"]) for r in rows]

    @staticmethod
    def _hydrate(payload: str) -> ReleaseRequest:
        data = json.loads(payload)
        data["transfer_amount"] = Decimal(data["transfer_amount"])
        data["estimated_network_fee"] = Decimal(data.get("estimated_network_fee", "0"))
        data["state"] = WorkflowState(data["state"])
        return ReleaseRequest(
            **{
                k: v
                for k, v in data.items()
                if k in ReleaseRequest.__dataclass_fields__
            }
        )

    # -- approvals ---------------------------------------------------------

    def record_approval(
        self,
        request_id: str,
        approval_type: str,
        approver: str,
        role: str,
        decision: str,
        reason: Optional[str],
        correlation_id: str,
    ) -> None:
        self._execute(
            """INSERT INTO approvals
               (request_id, approval_type, approver, role, decision, reason,
                correlation_id, created_at)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(request_id, approval_type, approver)
               DO UPDATE SET decision=excluded.decision, reason=excluded.reason,
                             created_at=excluded.created_at""",
            (
                request_id,
                approval_type,
                approver,
                role,
                decision,
                reason,
                correlation_id,
                utcnow().isoformat(),
            ),
        )

    def approvals_for(self, request_id: str) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT * FROM approvals WHERE request_id=? ORDER BY created_at",
            (request_id,),
        )
        return [dict(r) for r in rows]

    # -- reservations --------------------------------------------------------

    def create_reservation(
        self,
        request_id: str,
        amount: Decimal,
        network_fee: Decimal,
        ttl_seconds: int,
        correlation_id: str,
    ) -> str:
        reservation_id = new_id("res")
        from datetime import timedelta

        expires = (utcnow() + timedelta(seconds=ttl_seconds)).isoformat()
        self._execute(
            """INSERT INTO reservations
               (reservation_id, request_id, amount, network_fee, state,
                expires_at, created_at, correlation_id)
               VALUES (?,?,?,?, 'ACTIVE', ?,?,?)""",
            (
                reservation_id,
                request_id,
                str(amount),
                str(network_fee),
                expires,
                utcnow().isoformat(),
                correlation_id,
            ),
        )
        return reservation_id

    def get_reservation(self, request_id: str) -> Optional[Dict[str, Any]]:
        row = self._query_one(
            "SELECT * FROM reservations WHERE request_id=?", (request_id,)
        )
        return dict(row) if row else None

    def consume_reservation(self, request_id: str) -> bool:
        """Consume exactly once. Returns False if already consumed/released/missing."""
        with self._lock:
            cur = self._conn.execute(
                "UPDATE reservations SET state='CONSUMED', consumed_at=? "
                "WHERE request_id=? AND state='ACTIVE'",
                (utcnow().isoformat(), request_id),
            )
            self._conn.commit()
            return cur.rowcount == 1

    def release_reservation(self, request_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE reservations SET state='RELEASED', released_at=? "
                "WHERE request_id=? AND state='ACTIVE'",
                (utcnow().isoformat(), request_id),
            )
            self._conn.commit()
            return cur.rowcount == 1

    def expire_reservations(self) -> int:
        now = utcnow().isoformat()
        with self._lock:
            cur = self._conn.execute(
                "UPDATE reservations SET state='EXPIRED' "
                "WHERE state='ACTIVE' AND expires_at < ?",
                (now,),
            )
            self._conn.commit()
            return cur.rowcount

    def active_reserved_total(self, asset: str = "USDT") -> Decimal:
        rows = self._query(
            "SELECT amount, network_fee FROM reservations WHERE state='ACTIVE'"
        )
        total = Decimal("0")
        for r in rows:
            total += Decimal(r["amount"]) + Decimal(r["network_fee"])
        return total

    # -- audit events (append-only) ------------------------------------------

    def append_audit(
        self,
        event_type: str,
        correlation_id: str,
        payload: Dict[str, Any],
        request_id: Optional[str] = None,
        severity: str = "INFO",
        actor: Optional[str] = None,
    ) -> str:
        event_id = new_id("aud")
        self._execute(
            """INSERT INTO audit_events
               (event_id, request_id, correlation_id, event_type, severity,
                actor, payload, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                event_id,
                request_id,
                correlation_id,
                event_type,
                severity,
                actor,
                json.dumps(payload, default=str),
                utcnow().isoformat(),
            ),
        )
        return event_id

    def audit_trail(self, request_id: str) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT * FROM audit_events WHERE request_id=? ORDER BY created_at, event_id",
            (request_id,),
        )
        return [dict(r) for r in rows]

    # -- reconciliation exceptions --------------------------------------------

    def add_exception(
        self,
        error_code: str,
        severity: str,
        detail: str,
        correlation_id: str,
        request_id: Optional[str] = None,
        classification: Optional[str] = None,
    ) -> str:
        exception_id = new_id("exc")
        self._execute(
            """INSERT INTO reconciliation_exceptions
               (exception_id, request_id, classification, error_code, severity,
                detail, state, correlation_id, created_at)
               VALUES (?,?,?,?,?,?,'OPEN',?,?)""",
            (
                exception_id,
                request_id,
                classification,
                error_code,
                severity,
                detail,
                correlation_id,
                utcnow().isoformat(),
            ),
        )
        return exception_id

    def list_exceptions(
        self, state: str = "OPEN", limit: int = 200
    ) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT * FROM reconciliation_exceptions WHERE state=? ORDER BY created_at DESC LIMIT ?",
            (state, limit),
        )
        return [dict(r) for r in rows]

    def resolve_exception(self, exception_id: str) -> bool:
        cur = self._execute(
            "UPDATE reconciliation_exceptions SET state='RESOLVED', resolved_at=? "
            "WHERE exception_id=? AND state='OPEN'",
            (utcnow().isoformat(), exception_id),
        )
        return cur.rowcount == 1

    # -- funds aggregates ------------------------------------------------------

    def upsert_funds_aggregate(self, row: Dict[str, Any]) -> None:
        self._execute(
            """INSERT INTO funds_aggregates
               (classification, currency, authoritative_underlying_balance,
                eligible_backing, encumbered_balance, reserved_balance,
                available_balance, tokenized_amount, redeemed_amount,
                backing_ratio, reconciliation_variance, last_reconciled_at,
                reconciliation_status, source_ledger, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(classification, currency) DO UPDATE SET
                 authoritative_underlying_balance=excluded.authoritative_underlying_balance,
                 eligible_backing=excluded.eligible_backing,
                 encumbered_balance=excluded.encumbered_balance,
                 reserved_balance=excluded.reserved_balance,
                 available_balance=excluded.available_balance,
                 tokenized_amount=excluded.tokenized_amount,
                 redeemed_amount=excluded.redeemed_amount,
                 backing_ratio=excluded.backing_ratio,
                 reconciliation_variance=excluded.reconciliation_variance,
                 last_reconciled_at=excluded.last_reconciled_at,
                 reconciliation_status=excluded.reconciliation_status,
                 source_ledger=excluded.source_ledger,
                 updated_at=excluded.updated_at""",
            (
                row["classification"],
                row["currency"],
                str(row["authoritative_underlying_balance"]),
                str(row["eligible_backing"]),
                str(row["encumbered_balance"]),
                str(row["reserved_balance"]),
                str(row["available_balance"]),
                str(row["tokenized_amount"]),
                str(row["redeemed_amount"]),
                (
                    str(row["backing_ratio"])
                    if row.get("backing_ratio") is not None
                    else None
                ),
                str(row["reconciliation_variance"]),
                row.get("last_reconciled_at"),
                row["reconciliation_status"],
                row["source_ledger"],
                utcnow().isoformat(),
            ),
        )

    def get_funds_aggregates(
        self, classification: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if classification:
            rows = self._query(
                "SELECT * FROM funds_aggregates WHERE classification=?",
                (classification,),
            )
        else:
            rows = self._query("SELECT * FROM funds_aggregates")
        return [dict(r) for r in rows]

    # -- ledger accounts (authoritative backing) -------------------------------

    def upsert_ledger_account(self, account: Dict[str, Any]) -> None:
        self._execute(
            """INSERT INTO ledger_accounts
               (account_id, classification, currency, account_type, balance,
                encumbered, reserved, eligible, tokenized, redeemed, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(account_id) DO UPDATE SET
                 balance=excluded.balance, encumbered=excluded.encumbered,
                 reserved=excluded.reserved, eligible=excluded.eligible,
                 tokenized=excluded.tokenized, redeemed=excluded.redeemed,
                 updated_at=excluded.updated_at""",
            (
                account["account_id"],
                account.get("classification"),
                account["currency"],
                account["account_type"],
                str(account["balance"]),
                str(account.get("encumbered", "0")),
                str(account.get("reserved", "0")),
                (
                    str(account.get("eligible"))
                    if account.get("eligible") is not None
                    else None
                ),
                str(account.get("tokenized", "0")),
                str(account.get("redeemed", "0")),
                utcnow().isoformat(),
            ),
        )

    def get_ledger_accounts(
        self, classification: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if classification:
            rows = self._query(
                "SELECT * FROM ledger_accounts WHERE classification=?",
                (classification,),
            )
        else:
            rows = self._query("SELECT * FROM ledger_accounts")
        return [dict(r) for r in rows]

    # -- beneficiaries / wallets (CRM evidence) ---------------------------------

    def upsert_beneficiary(self, record: Dict[str, Any]) -> None:
        now = utcnow().isoformat()
        self._execute(
            """INSERT INTO beneficiaries
               (beneficiary_id, legal_entity_id, display_name, kyc_status, kyb_status,
                aml_result, sanctions_result, transaction_monitoring, source_of_funds,
                compliance_hold, approved_purposes, created_at, updated_at, payload)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(beneficiary_id) DO UPDATE SET
                 legal_entity_id=excluded.legal_entity_id,
                 display_name=excluded.display_name,
                 kyc_status=excluded.kyc_status, kyb_status=excluded.kyb_status,
                 aml_result=excluded.aml_result,
                 sanctions_result=excluded.sanctions_result,
                 transaction_monitoring=excluded.transaction_monitoring,
                 source_of_funds=excluded.source_of_funds,
                 compliance_hold=excluded.compliance_hold,
                 approved_purposes=excluded.approved_purposes,
                 updated_at=excluded.updated_at, payload=excluded.payload""",
            (
                record["beneficiary_id"],
                record["legal_entity_id"],
                record.get("display_name"),
                record.get("kyc_status", "PENDING"),
                record.get("kyb_status", "PENDING"),
                record.get("aml_result", "PENDING"),
                record.get("sanctions_result", "PENDING"),
                record.get("transaction_monitoring", "PENDING"),
                record.get("source_of_funds", "UNCONFIRMED"),
                record.get("compliance_hold", "NONE"),
                json.dumps(record.get("approved_purposes", [])),
                now,
                now,
                json.dumps(record, default=str),
            ),
        )

    def get_beneficiary(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        row = self._query_one(
            "SELECT * FROM beneficiaries WHERE beneficiary_id=?", (beneficiary_id,)
        )
        return dict(row) if row else None

    def upsert_wallet(self, record: Dict[str, Any]) -> None:
        now = utcnow().isoformat()
        self._execute(
            """INSERT INTO beneficiary_wallets
               (wallet_id, beneficiary_id, legal_entity_id, network, address,
                ownership_verified, allowlisted, status, evidence_ref,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(network, address) DO UPDATE SET
                 beneficiary_id=excluded.beneficiary_id,
                 legal_entity_id=excluded.legal_entity_id,
                 ownership_verified=excluded.ownership_verified,
                 allowlisted=excluded.allowlisted,
                 status=excluded.status,
                 evidence_ref=excluded.evidence_ref,
                 updated_at=excluded.updated_at""",
            (
                record.get("wallet_id") or new_id("wal"),
                record["beneficiary_id"],
                record["legal_entity_id"],
                record["network"],
                record["address"],
                1 if record.get("ownership_verified") else 0,
                1 if record.get("allowlisted") else 0,
                record.get("status", "PENDING"),
                record.get("evidence_ref"),
                now,
                now,
            ),
        )

    def find_wallet(self, network: str, address: str) -> Optional[Dict[str, Any]]:
        row = self._query_one(
            "SELECT * FROM beneficiary_wallets WHERE network=? AND address=?",
            (network.lower(), address),
        )
        return dict(row) if row else None

    def wallets_for_beneficiary(self, beneficiary_id: str) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT * FROM beneficiary_wallets WHERE beneficiary_id=?",
            (beneficiary_id,),
        )
        return [dict(r) for r in rows]

    # -- event outbox (EventBus retry) -------------------------------------------

    def enqueue_event(self, topic: str, payload: Dict[str, Any]) -> str:
        outbox_id = new_id("evt")
        self._execute(
            "INSERT INTO event_outbox (outbox_id, topic, payload, created_at) VALUES (?,?,?,?)",
            (outbox_id, topic, json.dumps(payload, default=str), utcnow().isoformat()),
        )
        return outbox_id

    def pending_events(self, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self._query(
            "SELECT * FROM event_outbox WHERE state='PENDING' ORDER BY created_at LIMIT ?",
            (limit,),
        )
        return [dict(r) for r in rows]

    def mark_event_published(self, outbox_id: str) -> None:
        self._execute(
            "UPDATE event_outbox SET state='PUBLISHED', published_at=? WHERE outbox_id=?",
            (utcnow().isoformat(), outbox_id),
        )

    def mark_event_failed(self, outbox_id: str, error: str) -> None:
        self._execute(
            "UPDATE event_outbox SET attempts=attempts+1, last_error=? WHERE outbox_id=?",
            (error[:1000], outbox_id),
        )
