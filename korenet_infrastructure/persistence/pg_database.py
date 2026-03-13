"""
KoreNet PostgreSQL Persistence Layer
Azure PostgreSQL Flexible Server -- Fabric DB + per-module databases.

Architecture:
- Fabric DB (korenet_fabric): Shared ledger, audit trail, cross-module data
- Persistence DB (korenet_persistence): Transactions, state history, bank slips
- Onboarding DB (korenet_onboarding): Bank onboarding records, checklists
- Topology DB (korenet_topology): Corridors, regional connectivity
- SWIFT DB (korenet_swift): SWIFT messages, gpi trackers, correspondent chains

Connection string from Azure Key Vault via KORENET_PG_CONNECTION_STRING env var.

When PostgreSQL is unavailable (psycopg2 not installed or no connection string),
uses an in-memory backend for development and testing. SQLite is NOT used.
"""

import json
import logging
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.PostgreSQL")

# Connection string from Key Vault
PG_CONNECTION_STRING = os.environ.get("KORENET_PG_CONNECTION_STRING", "")

# Per-module database names
DB_FABRIC = os.environ.get("KORENET_DB_FABRIC", "korenet_fabric")
DB_PERSISTENCE = os.environ.get("KORENET_DB_PERSISTENCE", "korenet_persistence")
DB_ONBOARDING = os.environ.get("KORENET_DB_ONBOARDING", "korenet_onboarding")
DB_TOPOLOGY = os.environ.get("KORENET_DB_TOPOLOGY", "korenet_topology")
DB_SWIFT = os.environ.get("KORENET_DB_SWIFT", "korenet_swift")


def _parse_connection_string(conn_str: str) -> Dict[str, str]:
    """Parse an Azure PostgreSQL connection string."""
    params: Dict[str, str] = {}
    if conn_str.startswith("postgresql://") or conn_str.startswith("postgres://"):
        params["dsn"] = conn_str
        return params
    for pair in conn_str.split(";"):
        pair = pair.strip()
        if not pair:
            continue
        if "=" in pair:
            key, _, value = pair.partition("=")
            params[key.strip().lower()] = value.strip()
    return params


def _pg_available() -> bool:
    """Check if psycopg2 is available."""
    try:
        import psycopg2  # noqa: F401
        return True
    except ImportError:
        return False


class _InMemoryStore:
    """In-memory data store that mirrors PostgreSQL tables."""

    def __init__(self) -> None:
        self.transactions: Dict[str, Dict[str, Any]] = {}
        self.state_history: Dict[str, List[Dict[str, Any]]] = {}
        self.ledger_records: Dict[str, Dict[str, Any]] = {}
        self.bank_slips: Dict[str, Dict[str, Any]] = {}
        self.dispatch_history: Dict[str, Dict[str, Any]] = {}
        self.bic_validations: List[Dict[str, Any]] = []
        self.audit_trail: List[Dict[str, Any]] = []
        self.onboarding: Dict[str, Dict[str, Any]] = {}
        self.corridors: Dict[str, Dict[str, Any]] = {}
        self.swift_messages: Dict[str, Dict[str, Any]] = {}
        self.gpi_trackers: Dict[str, Dict[str, Any]] = {}


_mem_stores: Dict[str, _InMemoryStore] = {}


def _get_mem_store(module: str) -> _InMemoryStore:
    if module not in _mem_stores:
        _mem_stores[module] = _InMemoryStore()
    return _mem_stores[module]


class KoreNetPGDatabase:
    """
    PostgreSQL persistence layer for KoreNet.

    Fabric DB + per-module databases on Azure PostgreSQL Flexible Server.
    When PostgreSQL is unavailable, operates in in-memory mode for
    development and testing. SQLite is NOT used anywhere.
    """

    SCHEMA_VERSION = 3

    def __init__(self, connection_string: str = "", database: str = "") -> None:
        self._connection_string = connection_string or PG_CONNECTION_STRING
        self._database = database
        self._pg_available = _pg_available() and bool(self._connection_string)
        self._mem = _get_mem_store(database or "default")

        if self._pg_available:
            self._initialize_pg_schema()
            logger.info("KoreNetPGDatabase initialized (PostgreSQL) -- db=%s", self._database or "default")
        else:
            reason = "psycopg2 not installed" if not _pg_available() else "KORENET_PG_CONNECTION_STRING not set"
            logger.info("KoreNetPGDatabase: PostgreSQL unavailable (%s) -- using in-memory backend for development/testing", reason)

    @property
    def is_pg(self) -> bool:
        return self._pg_available

    @property
    def backend(self) -> str:
        return "postgresql" if self._pg_available else "in_memory"

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        import psycopg2
        import psycopg2.extras
        params = _parse_connection_string(self._connection_string)
        if self._database:
            params["dbname"] = self._database
        if "dsn" in params:
            dsn = params.pop("dsn")
            conn = psycopg2.connect(dsn, **params)
        else:
            conn = psycopg2.connect(**params)
        conn.autocommit = False
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize_pg_schema(self) -> None:
        schema = self._get_schema_for_database()
        if not schema:
            return
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(schema)
            cur.execute("INSERT INTO metadata (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", ("schema_version", str(self.SCHEMA_VERSION)))

    def _get_schema_for_database(self) -> str:
        db = self._database
        if db == DB_FABRIC or not db:
            return _FABRIC_SCHEMA
        elif db == DB_PERSISTENCE:
            return _PERSISTENCE_SCHEMA
        elif db == DB_ONBOARDING:
            return _ONBOARDING_SCHEMA
        elif db == DB_TOPOLOGY:
            return _TOPOLOGY_SCHEMA
        elif db == DB_SWIFT:
            return _SWIFT_SCHEMA
        return _FABRIC_SCHEMA

    def save_audit(self, action: str, entity_id: str, details: str, module: str = "") -> str:
        audit_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp) VALUES (%s, %s, %s, %s, %s, %s)", (audit_id, action, entity_id, details, module, ts))
        else:
            self._mem.audit_trail.append({"id": audit_id, "action": action, "entity_id": entity_id, "details": details, "module": module, "timestamp": ts})
        return audit_id

    def get_audit_trail(self, entity_id: Optional[str] = None, module: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = []
                params: List[Any] = []
                if entity_id:
                    conditions.append("entity_id = %s")
                    params.append(entity_id)
                if module:
                    conditions.append("module = %s")
                    params.append(module)
                where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
                cur.execute(f"SELECT * FROM audit_trail {where} ORDER BY timestamp DESC LIMIT %s", params + [limit])
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        entries = self._mem.audit_trail[:]
        if entity_id:
            entries = [e for e in entries if e["entity_id"] == entity_id]
        if module:
            entries = [e for e in entries if e.get("module") == module]
        entries.sort(key=lambda x: x["timestamp"], reverse=True)
        return entries[:limit]

    def save_ledger_record(self, record: Dict[str, Any]) -> str:
        record_id = record.get("record_id", str(uuid.uuid4()))
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("INSERT INTO ledger_records (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (record_id) DO NOTHING",
                    (record_id, record.get("kore_id", ""), record.get("uetr", ""), record.get("entry_type", ""), record.get("amount", 0.0), record.get("currency", "ZAR"), record.get("account", ""), record.get("posted_at", datetime.now(timezone.utc).isoformat()), record.get("ledger_name", ""), record.get("status", "POSTED")))
        else:
            if record_id not in self._mem.ledger_records:
                self._mem.ledger_records[record_id] = {"record_id": record_id, **record}
        return record_id

    def get_ledger_records(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM ledger_records WHERE kore_id = %s ORDER BY posted_at", (kore_id,))
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [r for r in self._mem.ledger_records.values() if r.get("kore_id") == kore_id]

    def save_transaction(self, kore_id: str, transaction_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO transactions (kore_id, uetr, status, sender_bic, receiver_bic, amount, currency, payment_type, created_at, updated_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (kore_id) DO UPDATE SET status=EXCLUDED.status, updated_at=EXCLUDED.updated_at, data=EXCLUDED.data",
                    (kore_id, transaction_data.get("uetr", ""), transaction_data.get("status", "CREATED"),
                     transaction_data.get("sender_bic", ""), transaction_data.get("receiver_bic", ""),
                     float(transaction_data.get("amount", 0)), transaction_data.get("currency", "ZAR"),
                     transaction_data.get("payment_type", "EFT"), ts, ts,
                     json.dumps(transaction_data, default=str)))
                state = transaction_data.get("status", "CREATED")
                cur.execute(
                    "INSERT INTO state_history (id, kore_id, state, timestamp, details) VALUES (%s, %s, %s, %s, %s)",
                    (str(uuid.uuid4()), kore_id, state, ts, json.dumps({"source": "save_transaction"}, default=str)))
        else:
            is_new = kore_id not in self._mem.transactions
            self._mem.transactions[kore_id] = {
                "kore_id": kore_id,
                "uetr": transaction_data.get("uetr", ""),
                "status": transaction_data.get("status", "CREATED"),
                "sender_bic": transaction_data.get("sender_bic", ""),
                "receiver_bic": transaction_data.get("receiver_bic", ""),
                "amount": float(transaction_data.get("amount", 0)),
                "currency": transaction_data.get("currency", "ZAR"),
                "payment_type": transaction_data.get("payment_type", "EFT"),
                "created_at": ts,
                "updated_at": ts,
                "data": transaction_data,
            }
            state = transaction_data.get("status", "CREATED")
            if kore_id not in self._mem.state_history:
                self._mem.state_history[kore_id] = []
            if is_new or not self._mem.state_history[kore_id] or self._mem.state_history[kore_id][-1]["state"] != state:
                self._mem.state_history[kore_id].append({"id": str(uuid.uuid4()), "kore_id": kore_id, "state": state, "timestamp": ts, "details": {"source": "save_transaction"}})
        return kore_id

    def get_transaction(self, kore_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM transactions WHERE kore_id = %s", (kore_id,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.transactions.get(kore_id)

    def get_all_transactions(self, limit: int = 100, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if status:
                    cur.execute("SELECT * FROM transactions WHERE status = %s ORDER BY updated_at DESC LIMIT %s", (status, limit))
                else:
                    cur.execute("SELECT * FROM transactions ORDER BY updated_at DESC LIMIT %s", (limit,))
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        txns = list(self._mem.transactions.values())
        if status:
            txns = [t for t in txns if t.get("status") == status]
        txns.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return txns[:limit]

    def get_state_history(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM state_history WHERE kore_id = %s ORDER BY timestamp", (kore_id,))
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return self._mem.state_history.get(kore_id, [])

    def save_bank_slip(self, kore_id: str, slip_data: Dict[str, Any]) -> str:
        slip_id = slip_data.get("slip_id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO bank_slips (slip_id, kore_id, uetr, slip_type, captured_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (slip_id) DO NOTHING",
                    (slip_id, kore_id, slip_data.get("uetr", ""), slip_data.get("slip_type", "EFT_CONFIRMATION"),
                     ts, json.dumps(slip_data, default=str)))
        else:
            if slip_id not in self._mem.bank_slips:
                self._mem.bank_slips[slip_id] = {"slip_id": slip_id, "kore_id": kore_id, "captured_at": ts, **slip_data}
        return slip_id

    def get_bank_slips(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM bank_slips WHERE kore_id = %s ORDER BY captured_at", (kore_id,))
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [s for s in self._mem.bank_slips.values() if s.get("kore_id") == kore_id]

    def save_dispatch(self, kore_id: str, dispatch_data: Dict[str, Any]) -> str:
        dispatch_id = dispatch_data.get("dispatch_id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO dispatch_history (dispatch_id, kore_id, rail_type, bank_connector, dispatched_at, status, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (dispatch_id) DO NOTHING",
                    (dispatch_id, kore_id, dispatch_data.get("rail_type", ""),
                     dispatch_data.get("bank_connector", ""), ts,
                     dispatch_data.get("status", "DISPATCHED"), json.dumps(dispatch_data, default=str)))
        else:
            if dispatch_id not in self._mem.dispatch_history:
                self._mem.dispatch_history[dispatch_id] = {"dispatch_id": dispatch_id, "kore_id": kore_id, "dispatched_at": ts, **dispatch_data}
        return dispatch_id

    def save_bic_validation(self, validation: Dict[str, Any]) -> str:
        val_id = validation.get("id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO bic_validations (id, bic, is_valid, reason, validated_at) VALUES (%s, %s, %s, %s, %s)",
                    (val_id, validation.get("bic", ""), validation.get("is_valid", False),
                     validation.get("reason", ""), ts))
        else:
            self._mem.bic_validations.append({"id": val_id, "validated_at": ts, **validation})
        return val_id

    def save_onboarding(self, bic: str, record: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO bank_onboarding (bic, bank_name, country, phase, status, created_at, updated_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (bic) DO UPDATE SET phase=EXCLUDED.phase, status=EXCLUDED.status, updated_at=EXCLUDED.updated_at, data=EXCLUDED.data",
                    (bic, record.get("bank_name", ""), record.get("country", "ZA"),
                     record.get("phase", "ASSESSMENT"), record.get("status", "PENDING"),
                     ts, ts, json.dumps(record, default=str)))
        else:
            self._mem.onboarding[bic] = {"bic": bic, "created_at": ts, "updated_at": ts, **record}
        return bic

    def get_onboarding(self, bic: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM bank_onboarding WHERE bic = %s", (bic,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.onboarding.get(bic)

    def get_all_onboarding(self) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM bank_onboarding ORDER BY created_at")
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.onboarding.values())

    def save_corridor(self, corridor_id: str, corridor_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO corridors (corridor_id, source_country, destination_country, corridor_type, status, supported_rails, created_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (corridor_id) DO UPDATE SET status=EXCLUDED.status, supported_rails=EXCLUDED.supported_rails, data=EXCLUDED.data",
                    (corridor_id, corridor_data.get("source_country", ""),
                     corridor_data.get("destination_country", ""),
                     corridor_data.get("corridor_type", "bilateral"),
                     corridor_data.get("status", "ACTIVE"),
                     json.dumps(corridor_data.get("supported_rails", [])),
                     ts, json.dumps(corridor_data, default=str)))
        else:
            self._mem.corridors[corridor_id] = {"corridor_id": corridor_id, "created_at": ts, **corridor_data}
        return corridor_id

    def get_corridor(self, corridor_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM corridors WHERE corridor_id = %s", (corridor_id,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.corridors.get(corridor_id)

    def get_all_corridors(self) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM corridors ORDER BY created_at")
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.corridors.values())

    def save_swift_message(self, message_id: str, message_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO swift_messages (message_id, kore_id, uetr, message_type, sender_bic, receiver_bic, status, created_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (message_id) DO UPDATE SET status=EXCLUDED.status, data=EXCLUDED.data",
                    (message_id, message_data.get("kore_id", ""), message_data.get("uetr", ""),
                     message_data.get("message_type", "MT103"),
                     message_data.get("sender_bic", ""), message_data.get("receiver_bic", ""),
                     message_data.get("status", "CREATED"), ts, json.dumps(message_data, default=str)))
        else:
            self._mem.swift_messages[message_id] = {"message_id": message_id, "created_at": ts, **message_data}
        return message_id

    def get_swift_messages(self, kore_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if kore_id:
                    cur.execute("SELECT * FROM swift_messages WHERE kore_id = %s ORDER BY created_at", (kore_id,))
                else:
                    cur.execute("SELECT * FROM swift_messages ORDER BY created_at DESC LIMIT 100")
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        msgs = list(self._mem.swift_messages.values())
        if kore_id:
            msgs = [m for m in msgs if m.get("kore_id") == kore_id]
        return msgs

    def save_gpi_tracker(self, tracker_id: str, tracker_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO gpi_trackers (tracker_id, uetr, kore_id, status, last_update, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (tracker_id) DO UPDATE SET status=EXCLUDED.status, last_update=EXCLUDED.last_update, data=EXCLUDED.data",
                    (tracker_id, tracker_data.get("uetr", ""), tracker_data.get("kore_id", ""),
                     tracker_data.get("status", "ACSC"), ts, json.dumps(tracker_data, default=str)))
        else:
            self._mem.gpi_trackers[tracker_id] = {"tracker_id": tracker_id, "last_update": ts, **tracker_data}
        return tracker_id

    def get_gpi_trackers(self, uetr: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if uetr:
                    cur.execute("SELECT * FROM gpi_trackers WHERE uetr = %s ORDER BY last_update", (uetr,))
                else:
                    cur.execute("SELECT * FROM gpi_trackers ORDER BY last_update DESC LIMIT 100")
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        trackers = list(self._mem.gpi_trackers.values())
        if uetr:
            trackers = [t for t in trackers if t.get("uetr") == uetr]
        return trackers

    def list_trackers(self) -> List[Dict[str, Any]]:
        return self.get_gpi_trackers()

    def get_statistics(self) -> Dict[str, Any]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                stats: Dict[str, Any] = {"backend": self.backend}
                table_key_map = [
                    ("transactions", "total_transactions"),
                    ("ledger_records", "total_ledger_records"),
                    ("bank_slips", "total_bank_slips"),
                    ("dispatch_history", "total_dispatches"),
                    ("bic_validations", "total_bic_validations"),
                    ("audit_trail", "total_audit_entries"),
                ]
                for table, key in table_key_map:
                    try:
                        cur.execute(f"SELECT COUNT(*) FROM {table}")
                        row = cur.fetchone()
                        stats[key] = row[0] if row else 0
                    except Exception:
                        stats[key] = 0
                        conn.rollback()
                return stats
        return {
            "total_transactions": len(self._mem.transactions),
            "total_ledger_records": len(self._mem.ledger_records),
            "total_bank_slips": len(self._mem.bank_slips),
            "total_dispatches": len(self._mem.dispatch_history),
            "total_bic_validations": len(self._mem.bic_validations),
            "total_audit_entries": len(self._mem.audit_trail),
            "backend": self.backend,
        }


# ---------------------------------------------------------------------------
# PostgreSQL schema definitions
# ---------------------------------------------------------------------------

_METADATA_TABLE = """
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

_FABRIC_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS audit_trail (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    details TEXT,
    module TEXT,
    timestamp TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ledger_records (
    record_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT,
    entry_type TEXT,
    amount REAL,
    currency TEXT DEFAULT 'ZAR',
    account TEXT,
    posted_at TEXT,
    ledger_name TEXT,
    status TEXT DEFAULT 'POSTED'
);
CREATE INDEX IF NOT EXISTS idx_ledger_kore_id ON ledger_records(kore_id);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_trail(entity_id);
"""

_PERSISTENCE_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS transactions (
    kore_id TEXT PRIMARY KEY,
    uetr TEXT,
    status TEXT NOT NULL DEFAULT 'CREATED',
    sender_bic TEXT,
    receiver_bic TEXT,
    amount REAL,
    currency TEXT DEFAULT 'ZAR',
    payment_type TEXT DEFAULT 'EFT',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS state_history (
    id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    state TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    details TEXT
);
CREATE TABLE IF NOT EXISTS bank_slips (
    slip_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    uetr TEXT,
    slip_type TEXT DEFAULT 'EFT_CONFIRMATION',
    captured_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS dispatch_history (
    dispatch_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    rail_type TEXT,
    bank_connector TEXT,
    dispatched_at TEXT NOT NULL,
    status TEXT DEFAULT 'DISPATCHED',
    data TEXT
);
CREATE TABLE IF NOT EXISTS bic_validations (
    id TEXT PRIMARY KEY,
    bic TEXT NOT NULL,
    is_valid BOOLEAN,
    reason TEXT,
    validated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_txn_status ON transactions(status);
CREATE INDEX IF NOT EXISTS idx_txn_uetr ON transactions(uetr);
CREATE INDEX IF NOT EXISTS idx_state_kore_id ON state_history(kore_id);
CREATE INDEX IF NOT EXISTS idx_slip_kore_id ON bank_slips(kore_id);
"""

_ONBOARDING_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS bank_onboarding (
    bic TEXT PRIMARY KEY,
    bank_name TEXT,
    country TEXT DEFAULT 'ZA',
    phase TEXT DEFAULT 'ASSESSMENT',
    status TEXT DEFAULT 'PENDING',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS onboarding_checklists (
    id TEXT PRIMARY KEY,
    bic TEXT NOT NULL,
    item TEXT NOT NULL,
    completed BOOLEAN DEFAULT FALSE,
    completed_at TEXT,
    FOREIGN KEY (bic) REFERENCES bank_onboarding(bic)
);
"""

_TOPOLOGY_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS corridors (
    corridor_id TEXT PRIMARY KEY,
    source_country TEXT NOT NULL,
    destination_country TEXT NOT NULL,
    corridor_type TEXT DEFAULT 'bilateral',
    status TEXT DEFAULT 'ACTIVE',
    supported_rails TEXT,
    created_at TEXT NOT NULL,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_corridor_countries ON corridors(source_country, destination_country);
"""

_SWIFT_SCHEMA = _METADATA_TABLE + """
CREATE TABLE IF NOT EXISTS swift_messages (
    message_id TEXT PRIMARY KEY,
    kore_id TEXT,
    uetr TEXT,
    message_type TEXT DEFAULT 'MT103',
    sender_bic TEXT,
    receiver_bic TEXT,
    status TEXT DEFAULT 'CREATED',
    created_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS gpi_trackers (
    tracker_id TEXT PRIMARY KEY,
    uetr TEXT,
    kore_id TEXT,
    status TEXT DEFAULT 'ACSC',
    last_update TEXT NOT NULL,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_swift_kore_id ON swift_messages(kore_id);
CREATE INDEX IF NOT EXISTS idx_swift_uetr ON swift_messages(uetr);
CREATE INDEX IF NOT EXISTS idx_gpi_uetr ON gpi_trackers(uetr);
"""


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

_db_instances: Dict[str, "KoreNetPGDatabase"] = {}


def get_database(module: str = "") -> "KoreNetPGDatabase":
    """
    Get or create a KoreNetPGDatabase for the given module.

    Module names map to per-module databases:
      - "fabric"      -> korenet_fabric
      - "persistence"  -> korenet_persistence
      - "onboarding"   -> korenet_onboarding
      - "topology"     -> korenet_topology
      - "swift"        -> korenet_swift
      - ""             -> korenet_fabric (default)

    When PostgreSQL is unavailable, operates in in-memory mode.
    """
    db_map = {
        "fabric": DB_FABRIC,
        "persistence": DB_PERSISTENCE,
        "onboarding": DB_ONBOARDING,
        "topology": DB_TOPOLOGY,
        "swift": DB_SWIFT,
        "": DB_FABRIC,
    }
    db_name = db_map.get(module, module or DB_FABRIC)
    if db_name not in _db_instances:
        _db_instances[db_name] = KoreNetPGDatabase(database=db_name)
    return _db_instances[db_name]
