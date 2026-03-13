"""
KoreNet Database Persistence Layer
SQLite-based storage for transactions, ledger records, and audit trails.

Provides:
- Transaction CRUD (create, read, update, list, search)
- Ledger record storage
- Bank slip archival
- BIC validation history
- Dispatch history
- Audit trail logging
- Schema migration support

Uses sqlite3 from the standard library (no external dependencies).
"""

import json
import logging
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.Database")

# Default database path
DEFAULT_DB_PATH = os.environ.get("KORENET_DB_PATH", "korenet.db")


class KoreNetDatabase:
    """
    SQLite persistence layer for KoreNet.

    Thread-safe via per-call connections.
    Supports WAL mode for concurrent reads.
    """

    SCHEMA_VERSION = 1

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self._db_path = db_path
        self._ensure_directory()
        self._initialize_schema()
        logger.info("KoreNetDatabase initialized at %s", db_path)

    @property
    def db_path(self) -> str:
        return self._db_path

    def _ensure_directory(self) -> None:
        """Ensure the parent directory exists."""
        parent = os.path.dirname(self._db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for database connections."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize_schema(self) -> None:
        """Create tables if they don't exist."""
        with self._connect() as conn:
            conn.executescript(_SCHEMA_SQL)
            # Check/set schema version
            cur = conn.execute(
                "SELECT value FROM metadata WHERE key = 'schema_version'"
            )
            row = cur.fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO metadata (key, value) VALUES (?, ?)",
                    ("schema_version", str(self.SCHEMA_VERSION)),
                )

    # ── Transaction CRUD ─────────────────────────────────────────────

    def save_transaction(self, txn_data: Dict[str, Any]) -> str:
        """
        Save or update a transaction.

        Args:
            txn_data: Transaction dict (from Transaction.to_dict())

        Returns:
            The kore_id of the saved transaction.
        """
        kore_id = txn_data["kore_id"]
        uetr = txn_data.get("uetr", "")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO transactions (
                    kore_id, uetr, amount, currency,
                    sender_bic, receiver_bic, sender_name, beneficiary_name,
                    beneficiary_account, beneficiary_country, payment_type,
                    current_state, risk_classification, created_at,
                    compliance_result, route, escrow, settlement,
                    reconciliation, paypack_path, visibility_broadcast,
                    metadata, full_data
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                ON CONFLICT(kore_id) DO UPDATE SET
                    current_state = excluded.current_state,
                    compliance_result = excluded.compliance_result,
                    route = excluded.route,
                    escrow = excluded.escrow,
                    settlement = excluded.settlement,
                    reconciliation = excluded.reconciliation,
                    paypack_path = excluded.paypack_path,
                    visibility_broadcast = excluded.visibility_broadcast,
                    metadata = excluded.metadata,
                    full_data = excluded.full_data,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    kore_id,
                    uetr,
                    txn_data.get("amount", 0.0),
                    txn_data.get("currency", "ZAR"),
                    txn_data.get("sender_bic", ""),
                    txn_data.get("receiver_bic", ""),
                    txn_data.get("sender_name", ""),
                    txn_data.get("beneficiary_name", ""),
                    txn_data.get("beneficiary_account", ""),
                    txn_data.get("beneficiary_country", "ZA"),
                    txn_data.get("payment_type", "EFT"),
                    txn_data.get("current_state", "CREATED"),
                    txn_data.get("risk_classification", "domestic"),
                    txn_data.get("created_at", datetime.now(timezone.utc).isoformat()),
                    json.dumps(txn_data.get("compliance_result")),
                    json.dumps(txn_data.get("route")),
                    json.dumps(txn_data.get("escrow")),
                    json.dumps(txn_data.get("settlement")),
                    json.dumps(txn_data.get("reconciliation")),
                    txn_data.get("paypack_path"),
                    json.dumps(txn_data.get("visibility_broadcast")),
                    json.dumps(txn_data.get("metadata", {})),
                    json.dumps(txn_data),
                ),
            )

            # Save ledger records
            for lr in txn_data.get("ledger_records", []):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ledger_records (
                        record_id, kore_id, uetr, entry_type,
                        amount, currency, account, posted_at,
                        ledger_name, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lr["record_id"],
                        kore_id,
                        uetr,
                        lr["entry_type"],
                        lr["amount"],
                        lr["currency"],
                        lr["account"],
                        lr["posted_at"],
                        lr["ledger_name"],
                        lr.get("status", "POSTED"),
                    ),
                )

            # Save bank slip
            slip = txn_data.get("bank_slip")
            if slip:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO bank_slips (
                        slip_id, kore_id, uetr, slip_type,
                        captured_at, artifact_path, artifact_hash
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        slip["slip_id"],
                        kore_id,
                        uetr,
                        slip["slip_type"],
                        slip["captured_at"],
                        slip.get("artifact_path"),
                        slip.get("artifact_hash"),
                    ),
                )

            # Save state history — delete existing entries first to avoid
            # duplicates on upsert (INSERT OR IGNORE with random UUIDs
            # would never deduplicate).
            conn.execute(
                "DELETE FROM state_history WHERE kore_id = ?", (kore_id,)
            )
            for sh in txn_data.get("state_history", []):
                conn.execute(
                    """
                    INSERT INTO state_history (
                        id, kore_id, from_state, to_state,
                        reason, transitioned_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        kore_id,
                        sh.get("from_state", ""),
                        sh.get("to_state", ""),
                        sh.get("reason", ""),
                        sh.get("transitioned_at", ""),
                    ),
                )

            # Audit trail
            self._audit(conn, "TRANSACTION_SAVED", kore_id, f"State: {txn_data.get('current_state')}")

        return kore_id

    def get_transaction(self, kore_id: str) -> Optional[Dict[str, Any]]:
        """Get a transaction by Kore ID."""
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT full_data FROM transactions WHERE kore_id = ?",
                (kore_id,),
            )
            row = cur.fetchone()
            if row:
                return json.loads(row["full_data"])
        return None

    def get_transaction_by_uetr(self, uetr: str) -> Optional[Dict[str, Any]]:
        """Get a transaction by UETR."""
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT full_data FROM transactions WHERE uetr = ?",
                (uetr,),
            )
            row = cur.fetchone()
            if row:
                return json.loads(row["full_data"])
        return None

    def list_transactions(
        self,
        limit: int = 50,
        offset: int = 0,
        state: Optional[str] = None,
        currency: Optional[str] = None,
        sender_bic: Optional[str] = None,
        beneficiary_country: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        List transactions with optional filtering.

        Returns:
            Dict with total count and paginated results.
        """
        conditions = []
        params: List[Any] = []

        if state:
            conditions.append("current_state = ?")
            params.append(state)
        if currency:
            conditions.append("currency = ?")
            params.append(currency)
        if sender_bic:
            conditions.append("sender_bic = ?")
            params.append(sender_bic)
        if beneficiary_country:
            conditions.append("beneficiary_country = ?")
            params.append(beneficiary_country)

        where = ""
        if conditions:
            where = "WHERE " + " AND ".join(conditions)

        with self._connect() as conn:
            # Total count
            cur = conn.execute(f"SELECT COUNT(*) as cnt FROM transactions {where}", params)
            total = cur.fetchone()["cnt"]

            # Paginated results
            cur = conn.execute(
                f"""
                SELECT kore_id, uetr, amount, currency, sender_bic, receiver_bic,
                       sender_name, beneficiary_name, current_state,
                       risk_classification, created_at
                FROM transactions {where}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                params + [limit, offset],
            )
            rows = [dict(r) for r in cur.fetchall()]

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "transactions": rows,
        }

    def search_transactions(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search transactions by Kore ID, UETR, sender/beneficiary name.
        """
        pattern = f"%{query}%"
        with self._connect() as conn:
            cur = conn.execute(
                """
                SELECT kore_id, uetr, amount, currency, sender_name,
                       beneficiary_name, current_state, created_at
                FROM transactions
                WHERE kore_id LIKE ? OR uetr LIKE ?
                   OR sender_name LIKE ? OR beneficiary_name LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (pattern, pattern, pattern, pattern, limit),
            )
            return [dict(r) for r in cur.fetchall()]

    # ── Ledger Records ───────────────────────────────────────────────

    def get_ledger_records(self, kore_id: str) -> List[Dict[str, Any]]:
        """Get all ledger records for a transaction."""
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT * FROM ledger_records WHERE kore_id = ? ORDER BY posted_at",
                (kore_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    # ── Bank Slips ───────────────────────────────────────────────────

    def get_bank_slip(self, kore_id: str) -> Optional[Dict[str, Any]]:
        """Get bank slip for a transaction."""
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT * FROM bank_slips WHERE kore_id = ?",
                (kore_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    # ── Dispatch History ─────────────────────────────────────────────

    def save_dispatch(self, dispatch_data: Dict[str, Any]) -> str:
        """Save a rail dispatch record."""
        dispatch_id = dispatch_data.get("dispatch_id", str(uuid.uuid4()))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO dispatch_history (
                    dispatch_id, kore_id, uetr, sender_bic,
                    beneficiary_bic, amount, currency, rail_type,
                    rail_payment_id, status, dispatched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dispatch_id,
                    dispatch_data.get("kore_id", ""),
                    dispatch_data.get("uetr", ""),
                    dispatch_data.get("sender_bic", ""),
                    dispatch_data.get("beneficiary_bic", ""),
                    dispatch_data.get("amount", 0.0),
                    dispatch_data.get("currency", "ZAR"),
                    dispatch_data.get("rail_type", ""),
                    dispatch_data.get("rail_payment_id", ""),
                    dispatch_data.get("status", ""),
                    dispatch_data.get("dispatched_at", datetime.now(timezone.utc).isoformat()),
                ),
            )
        return dispatch_id

    # ── BIC Validation History ───────────────────────────────────────

    def save_bic_validation(self, result: Dict[str, Any]) -> None:
        """Save a BIC validation result."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO bic_validations (
                    id, bic, valid, bank_code, country_code,
                    error_message, validated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    result.get("bic", ""),
                    1 if result.get("valid", False) else 0,
                    result.get("bank_code", ""),
                    result.get("country_code", ""),
                    result.get("error_message", ""),
                    result.get("validated_at", datetime.now(timezone.utc).isoformat()),
                ),
            )

    # ── Onboarding Records ───────────────────────────────────────────

    def save_onboarding(self, record: Dict[str, Any]) -> str:
        """Save a bank onboarding record."""
        onboarding_id = record.get("onboarding_id", str(uuid.uuid4()))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO bank_onboarding (
                    onboarding_id, bank_name, bic, country_code,
                    status, phase, contact_name, contact_email,
                    rail_types, integration_notes, metadata,
                    started_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(onboarding_id) DO UPDATE SET
                    status = excluded.status,
                    phase = excluded.phase,
                    integration_notes = excluded.integration_notes,
                    metadata = excluded.metadata,
                    completed_at = excluded.completed_at,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    onboarding_id,
                    record.get("bank_name", ""),
                    record.get("bic", ""),
                    record.get("country_code", "ZA"),
                    record.get("status", "INITIATED"),
                    record.get("phase", "ASSESSMENT"),
                    record.get("contact_name", ""),
                    record.get("contact_email", ""),
                    json.dumps(record.get("rail_types", [])),
                    record.get("integration_notes", ""),
                    json.dumps(record.get("metadata", {})),
                    record.get("started_at", datetime.now(timezone.utc).isoformat()),
                    record.get("completed_at"),
                ),
            )
        return onboarding_id

    # ── Corridor Records ──────────────────────────────────────────────

    def save_corridor(self, record: Dict[str, Any]) -> str:
        """Save a corridor record."""
        corridor_id = record.get("corridor_id", str(uuid.uuid4()))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO corridors (
                    corridor_id, name, source_country, destination_country,
                    source_region, destination_region, status,
                    rail_types, metadata, created_at, activated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(corridor_id) DO UPDATE SET
                    status = excluded.status,
                    rail_types = excluded.rail_types,
                    metadata = excluded.metadata,
                    activated_at = excluded.activated_at,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    corridor_id,
                    record.get("name", ""),
                    record.get("source_country", "ZA"),
                    record.get("destination_country", ""),
                    record.get("source_region", "SADC"),
                    record.get("destination_region", "SADC"),
                    record.get("status", "PLANNED"),
                    json.dumps(record.get("supported_rails", record.get("rail_types", []))),
                    json.dumps(record.get("metadata", {})),
                    record.get("created_at", datetime.now(timezone.utc).isoformat()),
                    record.get("activated_at"),
                ),
            )
        return corridor_id

    # ── Audit Trail ──────────────────────────────────────────────────

    def _audit(
        self, conn: sqlite3.Connection, action: str, entity_id: str, details: str
    ) -> None:
        """Write an audit log entry."""
        conn.execute(
            """
            INSERT INTO audit_trail (id, action, entity_id, details, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                action,
                entity_id,
                details,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    def get_audit_trail(
        self, entity_id: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get audit trail entries."""
        with self._connect() as conn:
            if entity_id:
                cur = conn.execute(
                    "SELECT * FROM audit_trail WHERE entity_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (entity_id, limit),
                )
            else:
                cur = conn.execute(
                    "SELECT * FROM audit_trail ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                )
            return [dict(r) for r in cur.fetchall()]

    # ── Statistics ───────────────────────────────────────────────────

    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        with self._connect() as conn:
            stats: Dict[str, Any] = {}

            cur = conn.execute("SELECT COUNT(*) as cnt FROM transactions")
            stats["total_transactions"] = cur.fetchone()["cnt"]

            cur = conn.execute(
                "SELECT COUNT(*) as cnt FROM transactions WHERE current_state = 'FINAL_SETTLED'"
            )
            stats["settled_transactions"] = cur.fetchone()["cnt"]

            cur = conn.execute(
                "SELECT COUNT(*) as cnt FROM transactions WHERE current_state = 'FAILED'"
            )
            stats["failed_transactions"] = cur.fetchone()["cnt"]

            cur = conn.execute("SELECT COUNT(*) as cnt FROM ledger_records")
            stats["total_ledger_records"] = cur.fetchone()["cnt"]

            cur = conn.execute("SELECT COUNT(*) as cnt FROM bank_slips")
            stats["total_bank_slips"] = cur.fetchone()["cnt"]

            cur = conn.execute("SELECT COUNT(*) as cnt FROM dispatch_history")
            stats["total_dispatches"] = cur.fetchone()["cnt"]

            cur = conn.execute("SELECT COUNT(*) as cnt FROM audit_trail")
            stats["total_audit_entries"] = cur.fetchone()["cnt"]

            cur = conn.execute(
                "SELECT COUNT(*) as cnt FROM bank_onboarding"
            )
            stats["total_onboarding_records"] = cur.fetchone()["cnt"]

            cur = conn.execute("SELECT COUNT(*) as cnt FROM corridors")
            stats["total_corridors"] = cur.fetchone()["cnt"]

            # State distribution
            cur = conn.execute(
                "SELECT current_state, COUNT(*) as cnt FROM transactions GROUP BY current_state"
            )
            stats["state_distribution"] = {
                row["current_state"]: row["cnt"] for row in cur.fetchall()
            }

            # Currency distribution
            cur = conn.execute(
                "SELECT currency, SUM(amount) as total, COUNT(*) as cnt "
                "FROM transactions GROUP BY currency"
            )
            stats["currency_distribution"] = {
                row["currency"]: {"total_amount": row["total"], "count": row["cnt"]}
                for row in cur.fetchall()
            }

            stats["db_path"] = self._db_path
            stats["schema_version"] = self.SCHEMA_VERSION

        return stats

    def close(self) -> None:
        """No persistent connection to close (connections are per-call)."""
        pass


# ── Schema SQL ───────────────────────────────────────────────────────

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    kore_id TEXT PRIMARY KEY,
    uetr TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0.0,
    currency TEXT NOT NULL DEFAULT 'ZAR',
    sender_bic TEXT DEFAULT '',
    receiver_bic TEXT DEFAULT '',
    sender_name TEXT DEFAULT '',
    beneficiary_name TEXT DEFAULT '',
    beneficiary_account TEXT DEFAULT '',
    beneficiary_country TEXT DEFAULT 'ZA',
    payment_type TEXT DEFAULT 'EFT',
    current_state TEXT NOT NULL DEFAULT 'CREATED',
    risk_classification TEXT DEFAULT 'domestic',
    created_at TEXT NOT NULL,
    compliance_result TEXT,
    route TEXT,
    escrow TEXT,
    settlement TEXT,
    reconciliation TEXT,
    paypack_path TEXT,
    visibility_broadcast TEXT,
    metadata TEXT DEFAULT '{}',
    full_data TEXT NOT NULL,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_transactions_uetr ON transactions(uetr);
CREATE INDEX IF NOT EXISTS idx_transactions_state ON transactions(current_state);
CREATE INDEX IF NOT EXISTS idx_transactions_sender_bic ON transactions(sender_bic);
CREATE INDEX IF NOT EXISTS idx_transactions_country ON transactions(beneficiary_country);
CREATE INDEX IF NOT EXISTS idx_transactions_created ON transactions(created_at);

CREATE TABLE IF NOT EXISTS ledger_records (
    record_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    account TEXT NOT NULL,
    posted_at TEXT NOT NULL,
    ledger_name TEXT NOT NULL,
    status TEXT DEFAULT 'POSTED',
    FOREIGN KEY (kore_id) REFERENCES transactions(kore_id)
);

CREATE INDEX IF NOT EXISTS idx_ledger_kore_id ON ledger_records(kore_id);

CREATE TABLE IF NOT EXISTS bank_slips (
    slip_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    slip_type TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    artifact_path TEXT,
    artifact_hash TEXT,
    FOREIGN KEY (kore_id) REFERENCES transactions(kore_id)
);

CREATE TABLE IF NOT EXISTS state_history (
    id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    reason TEXT DEFAULT '',
    transitioned_at TEXT NOT NULL,
    FOREIGN KEY (kore_id) REFERENCES transactions(kore_id)
);

CREATE INDEX IF NOT EXISTS idx_state_history_kore_id ON state_history(kore_id);

CREATE TABLE IF NOT EXISTS dispatch_history (
    dispatch_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT NOT NULL,
    sender_bic TEXT NOT NULL,
    beneficiary_bic TEXT DEFAULT '',
    amount REAL NOT NULL,
    currency TEXT NOT NULL,
    rail_type TEXT NOT NULL,
    rail_payment_id TEXT DEFAULT '',
    status TEXT NOT NULL,
    dispatched_at TEXT NOT NULL,
    FOREIGN KEY (kore_id) REFERENCES transactions(kore_id)
);

CREATE TABLE IF NOT EXISTS bic_validations (
    id TEXT PRIMARY KEY,
    bic TEXT NOT NULL,
    valid INTEGER NOT NULL,
    bank_code TEXT DEFAULT '',
    country_code TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    validated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bank_onboarding (
    onboarding_id TEXT PRIMARY KEY,
    bank_name TEXT NOT NULL,
    bic TEXT NOT NULL,
    country_code TEXT NOT NULL DEFAULT 'ZA',
    status TEXT NOT NULL DEFAULT 'INITIATED',
    phase TEXT NOT NULL DEFAULT 'ASSESSMENT',
    contact_name TEXT DEFAULT '',
    contact_email TEXT DEFAULT '',
    rail_types TEXT DEFAULT '[]',
    integration_notes TEXT DEFAULT '',
    metadata TEXT DEFAULT '{}',
    started_at TEXT NOT NULL,
    completed_at TEXT,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_onboarding_bic ON bank_onboarding(bic);
CREATE INDEX IF NOT EXISTS idx_onboarding_status ON bank_onboarding(status);

CREATE TABLE IF NOT EXISTS corridors (
    corridor_id TEXT PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    source_country TEXT NOT NULL DEFAULT 'ZA',
    destination_country TEXT NOT NULL DEFAULT '',
    source_region TEXT NOT NULL DEFAULT 'SADC',
    destination_region TEXT NOT NULL DEFAULT 'SADC',
    status TEXT NOT NULL DEFAULT 'PLANNED',
    rail_types TEXT DEFAULT '[]',
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    activated_at TEXT,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_corridors_status ON corridors(status);
CREATE INDEX IF NOT EXISTS idx_corridors_source ON corridors(source_country);
CREATE INDEX IF NOT EXISTS idx_corridors_dest ON corridors(destination_country);

CREATE TABLE IF NOT EXISTS audit_trail (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    details TEXT DEFAULT '',
    timestamp TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_trail(entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_trail(timestamp);
"""
