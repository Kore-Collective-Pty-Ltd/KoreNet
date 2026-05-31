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

When no connection string is configured (local dev without PostgreSQL), a volatile
no-PG store is used automatically. SQLite is NOT used.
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
PG_CONNECTION_STRING = os.environ.get("KORENET_PG_CONNECTION_STRING")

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


# Per-module database names for new features
DB_MONITORING = os.environ.get("KORENET_DB_MONITORING", "korenet_monitoring")
DB_FX = os.environ.get("KORENET_DB_FX", "korenet_fx")
DB_AUTH = os.environ.get("KORENET_DB_AUTH", "korenet_auth")
DB_CRM = os.environ.get("KORENET_DB_CRM", "korenet_crm")


class _InMemoryStore:
    """Volatile dev store: mirrors PostgreSQL tables without a database connection."""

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
        # Feature 2: New tables for monitoring, FX, auth
        self.monitoring_alerts: Dict[str, Dict[str, Any]] = {}
        self.monitoring_metrics: List[Dict[str, Any]] = []
        self.fx_settlements: Dict[str, Dict[str, Any]] = {}
        self.fx_rate_cache: Dict[str, Dict[str, Any]] = {}
        self.auth_users: Dict[str, Dict[str, Any]] = {}
        self.auth_tokens: Dict[str, Dict[str, Any]] = {}
        self.auth_events: List[Dict[str, Any]] = []
        self.repair_scans: List[Dict[str, Any]] = []
        self.repair_results: Dict[str, Dict[str, Any]] = {}


_mem_stores: Dict[str, _InMemoryStore] = {}


def _get_mem_store(module: str) -> _InMemoryStore:
    if module not in _mem_stores:
        _mem_stores[module] = _InMemoryStore()
    return _mem_stores[module]


class KoreNetPGDatabase:
    """
    PostgreSQL persistence layer for KoreNet.

    Fabric DB + per-module databases on Azure PostgreSQL Flexible Server.
    Requires psycopg2 when a connection string is configured; raises RuntimeError
    (fail-closed) if the driver is missing in a configured environment.
    Falls back to a volatile no-PG store only when NO connection string is provided
    (development without a PostgreSQL instance). SQLite is NOT used anywhere.
    """

    SCHEMA_VERSION = 4

    def __init__(self, connection_string: str = "", database: str = "") -> None:
        self._connection_string = connection_string or PG_CONNECTION_STRING
        self._database = database
        # Fail-closed: if a connection string is configured but psycopg2 is
        # absent, refuse to fall back to volatile store in a configured environment.
        if self._connection_string and not _pg_available():
            raise RuntimeError(
                "KoreNetPGDatabase: connection string is configured but psycopg2 is not "
                "installed — refusing to fall back to volatile store in a configured "
                "environment (fail-closed). Install psycopg2-binary to restore "
                "connectivity."
            )
        self._pg_available = _pg_available() and bool(self._connection_string)
        self._mem = _get_mem_store(database or "default")

        if self._pg_available:
            self._initialize_pg_schema()
            logger.info(
                "KoreNetPGDatabase initialized (PostgreSQL) -- db=%s",
                self._database or "default",
            )
        else:
            logger.info(
                "KoreNetPGDatabase: no connection string configured -- using volatile dev store (no-PG mode)",
            )

    @property
    def is_pg(self) -> bool:
        return self._pg_available

    @property
    def backend(self) -> str:
        return "postgresql" if self._pg_available else "dev_volatile"

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        import psycopg2
        import psycopg2.extras

        params = _parse_connection_string(self._connection_string)
        # Normalize ADO.NET / non-standard key names to libpq key names that
        # psycopg2 accepts.  _parse_connection_string lowercases all keys, so
        # we only need to handle the lower-cased variants here.
        _ado_to_libpq: dict[str, str] = {
            "database": "dbname",
            "username": "user",
            "server": "host",
            "ssl mode": "sslmode",
            "ssl_mode": "sslmode",
            "sslmode": "sslmode",
        }
        _libpq_keys = frozenset(
            {
                "host",
                "port",
                "dbname",
                "user",
                "password",
                "sslmode",
                "connect_timeout",
                "application_name",
                "options",
            }
        )
        _ignored_ado_keys = frozenset(
            {
                "trust server certificate",
                "trust_server_certificate",
                "include error detail",
            }
        )
        normalized: dict[str, str] = {}
        for k, v in params.items():
            if k in _ignored_ado_keys:
                continue
            mapped_key = _ado_to_libpq.get(k, k)
            if mapped_key not in _libpq_keys:
                continue
            # sslmode values must be lowercase for libpq (ADO.NET uses "Require").
            if mapped_key == "sslmode":
                v = v.lower()
            normalized[mapped_key] = v
        params = normalized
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
            cur.execute(
                "INSERT INTO metadata (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                ("schema_version", str(self.SCHEMA_VERSION)),
            )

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
        elif db == DB_MONITORING:
            return _MONITORING_SCHEMA
        elif db == DB_FX:
            return _FX_SCHEMA
        elif db == DB_AUTH:
            return _AUTH_SCHEMA
        elif db == DB_CRM:
            return _CRM_SCHEMA
        return _FABRIC_SCHEMA

    def save_audit(
        self, action: str, entity_id: str, details: str, module: str = ""
    ) -> str:
        audit_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO audit_trail (id, action, entity_id, details, module, timestamp) VALUES (%s, %s, %s, %s, %s, %s)",
                    (audit_id, action, entity_id, details, module, ts),
                )
        else:
            self._mem.audit_trail.append(
                {
                    "id": audit_id,
                    "action": action,
                    "entity_id": entity_id,
                    "details": details,
                    "module": module,
                    "timestamp": ts,
                }
            )
        return audit_id

    def get_audit_trail(
        self,
        entity_id: Optional[str] = None,
        module: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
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
                cur.execute(
                    f"SELECT * FROM audit_trail {where} ORDER BY timestamp DESC LIMIT %s",
                    params + [limit],
                )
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
                cur.execute(
                    "INSERT INTO ledger_records (record_id, kore_id, uetr, entry_type, amount, currency, account, posted_at, ledger_name, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (record_id) DO NOTHING",
                    (
                        record_id,
                        record.get("kore_id", ""),
                        record.get("uetr", ""),
                        record.get("entry_type", ""),
                        record.get("amount", 0.0),
                        record.get("currency", "ZAR"),
                        record.get("account", ""),
                        record.get("posted_at", datetime.now(timezone.utc).isoformat()),
                        record.get("ledger_name", ""),
                        record.get("status", "POSTED"),
                    ),
                )
        else:
            if record_id not in self._mem.ledger_records:
                self._mem.ledger_records[record_id] = {"record_id": record_id, **record}
        return record_id

    def get_ledger_records(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM ledger_records WHERE kore_id = %s ORDER BY posted_at",
                    (kore_id,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [
            r for r in self._mem.ledger_records.values() if r.get("kore_id") == kore_id
        ]

    def save_transaction(self, kore_id: str, transaction_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO transactions (kore_id, uetr, status, sender_bic, receiver_bic, amount, currency, payment_type, created_at, updated_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (kore_id) DO UPDATE SET status=EXCLUDED.status, updated_at=EXCLUDED.updated_at, data=EXCLUDED.data",
                    (
                        kore_id,
                        transaction_data.get("uetr", ""),
                        transaction_data.get("status", "CREATED"),
                        transaction_data.get("sender_bic", ""),
                        transaction_data.get("receiver_bic", ""),
                        float(transaction_data.get("amount", 0)),
                        transaction_data.get("currency", "ZAR"),
                        transaction_data.get("payment_type", "EFT"),
                        ts,
                        ts,
                        json.dumps(transaction_data, default=str),
                    ),
                )
                state = transaction_data.get("status", "CREATED")
                cur.execute(
                    "INSERT INTO state_history (id, kore_id, state, timestamp, details) VALUES (%s, %s, %s, %s, %s)",
                    (
                        str(uuid.uuid4()),
                        kore_id,
                        state,
                        ts,
                        json.dumps({"source": "save_transaction"}, default=str),
                    ),
                )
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
            if (
                is_new
                or not self._mem.state_history[kore_id]
                or self._mem.state_history[kore_id][-1]["state"] != state
            ):
                self._mem.state_history[kore_id].append(
                    {
                        "id": str(uuid.uuid4()),
                        "kore_id": kore_id,
                        "state": state,
                        "timestamp": ts,
                        "details": {"source": "save_transaction"},
                    }
                )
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

    def get_all_transactions(
        self, limit: int = 100, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if status:
                    cur.execute(
                        "SELECT * FROM transactions WHERE status = %s ORDER BY updated_at DESC LIMIT %s",
                        (status, limit),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM transactions ORDER BY updated_at DESC LIMIT %s",
                        (limit,),
                    )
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
                cur.execute(
                    "SELECT * FROM state_history WHERE kore_id = %s ORDER BY timestamp",
                    (kore_id,),
                )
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
                    (
                        slip_id,
                        kore_id,
                        slip_data.get("uetr", ""),
                        slip_data.get("slip_type", "EFT_CONFIRMATION"),
                        ts,
                        json.dumps(slip_data, default=str),
                    ),
                )
        else:
            if slip_id not in self._mem.bank_slips:
                self._mem.bank_slips[slip_id] = {
                    "slip_id": slip_id,
                    "kore_id": kore_id,
                    "captured_at": ts,
                    **slip_data,
                }
        return slip_id

    def get_bank_slips(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM bank_slips WHERE kore_id = %s ORDER BY captured_at",
                    (kore_id,),
                )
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
                    (
                        dispatch_id,
                        kore_id,
                        dispatch_data.get("rail_type", ""),
                        dispatch_data.get("bank_connector", ""),
                        ts,
                        dispatch_data.get("status", "DISPATCHED"),
                        json.dumps(dispatch_data, default=str),
                    ),
                )
        else:
            if dispatch_id not in self._mem.dispatch_history:
                self._mem.dispatch_history[dispatch_id] = {
                    "dispatch_id": dispatch_id,
                    "kore_id": kore_id,
                    "dispatched_at": ts,
                    **dispatch_data,
                }
        return dispatch_id

    def save_bic_validation(self, validation: Dict[str, Any]) -> str:
        val_id = validation.get("id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO bic_validations (id, bic, is_valid, reason, validated_at) VALUES (%s, %s, %s, %s, %s)",
                    (
                        val_id,
                        validation.get("bic", ""),
                        validation.get("is_valid", False),
                        validation.get("reason", ""),
                        ts,
                    ),
                )
        else:
            self._mem.bic_validations.append(
                {"id": val_id, "validated_at": ts, **validation}
            )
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
                    (
                        bic,
                        record.get("bank_name", ""),
                        record.get("country", "ZA"),
                        record.get("phase", "ASSESSMENT"),
                        record.get("status", "PENDING"),
                        ts,
                        ts,
                        json.dumps(record, default=str),
                    ),
                )
        else:
            self._mem.onboarding[bic] = {
                "bic": bic,
                "created_at": ts,
                "updated_at": ts,
                **record,
            }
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
                    (
                        corridor_id,
                        corridor_data.get("source_country", ""),
                        corridor_data.get("destination_country", ""),
                        corridor_data.get("corridor_type", "bilateral"),
                        corridor_data.get("status", "ACTIVE"),
                        json.dumps(corridor_data.get("supported_rails", [])),
                        ts,
                        json.dumps(corridor_data, default=str),
                    ),
                )
        else:
            self._mem.corridors[corridor_id] = {
                "corridor_id": corridor_id,
                "created_at": ts,
                **corridor_data,
            }
        return corridor_id

    def get_corridor(self, corridor_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM corridors WHERE corridor_id = %s", (corridor_id,)
                )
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
                    (
                        message_id,
                        message_data.get("kore_id", ""),
                        message_data.get("uetr", ""),
                        message_data.get("message_type", "MT103"),
                        message_data.get("sender_bic", ""),
                        message_data.get("receiver_bic", ""),
                        message_data.get("status", "CREATED"),
                        ts,
                        json.dumps(message_data, default=str),
                    ),
                )
        else:
            self._mem.swift_messages[message_id] = {
                "message_id": message_id,
                "created_at": ts,
                **message_data,
            }
        return message_id

    def get_swift_messages(self, kore_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if kore_id:
                    cur.execute(
                        "SELECT * FROM swift_messages WHERE kore_id = %s ORDER BY created_at",
                        (kore_id,),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM swift_messages ORDER BY created_at DESC LIMIT 100"
                    )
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
                    (
                        tracker_id,
                        tracker_data.get("uetr", ""),
                        tracker_data.get("kore_id", ""),
                        tracker_data.get("status", "ACSC"),
                        ts,
                        json.dumps(tracker_data, default=str),
                    ),
                )
        else:
            self._mem.gpi_trackers[tracker_id] = {
                "tracker_id": tracker_id,
                "last_update": ts,
                **tracker_data,
            }
        return tracker_id

    def get_gpi_trackers(self, uetr: Optional[str] = None) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if uetr:
                    cur.execute(
                        "SELECT * FROM gpi_trackers WHERE uetr = %s ORDER BY last_update",
                        (uetr,),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM gpi_trackers ORDER BY last_update DESC LIMIT 100"
                    )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        trackers = list(self._mem.gpi_trackers.values())
        if uetr:
            trackers = [t for t in trackers if t.get("uetr") == uetr]
        return trackers

    def list_trackers(self) -> List[Dict[str, Any]]:
        return self.get_gpi_trackers()

    # Feature 2: Monitoring persistence
    def save_monitoring_alert(self, alert_id: str, alert_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO monitoring_alerts (alert_id, rule_name, severity, status, metric_value, threshold, triggered_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (alert_id) DO UPDATE SET status=EXCLUDED.status, data=EXCLUDED.data",
                    (
                        alert_id,
                        alert_data.get("rule_name", ""),
                        alert_data.get("severity", "WARNING"),
                        alert_data.get("status", "OPEN"),
                        float(alert_data.get("metric_value", 0)),
                        float(alert_data.get("threshold", 0)),
                        ts,
                        json.dumps(alert_data, default=str),
                    ),
                )
        else:
            self._mem.monitoring_alerts[alert_id] = {
                "alert_id": alert_id,
                "triggered_at": ts,
                **alert_data,
            }
        return alert_id

    def get_monitoring_alerts(
        self, status: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if status:
                    cur.execute(
                        "SELECT * FROM monitoring_alerts WHERE status = %s ORDER BY triggered_at DESC LIMIT %s",
                        (status, limit),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM monitoring_alerts ORDER BY triggered_at DESC LIMIT %s",
                        (limit,),
                    )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        alerts = list(self._mem.monitoring_alerts.values())
        if status:
            alerts = [a for a in alerts if a.get("status") == status]
        alerts.sort(key=lambda x: x.get("triggered_at", ""), reverse=True)
        return alerts[:limit]

    def save_monitoring_metric(self, metric_data: Dict[str, Any]) -> str:
        metric_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO monitoring_metrics (metric_id, metric_type, value, recorded_at, data) VALUES (%s, %s, %s, %s, %s)",
                    (
                        metric_id,
                        metric_data.get("metric_type", ""),
                        float(metric_data.get("value", 0)),
                        ts,
                        json.dumps(metric_data, default=str),
                    ),
                )
        else:
            self._mem.monitoring_metrics.append(
                {"metric_id": metric_id, "recorded_at": ts, **metric_data}
            )
        return metric_id

    # Feature 2: FX settlement persistence
    def save_fx_settlement(
        self, settlement_id: str, settlement_data: Dict[str, Any]
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO fx_settlements (settlement_id, source_currency, target_currency, source_amount, target_amount, "
                    "fx_rate, corridor_type, fee_bps, settled_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (settlement_id) DO NOTHING",
                    (
                        settlement_id,
                        settlement_data.get("source_currency", ""),
                        settlement_data.get("target_currency", ""),
                        float(settlement_data.get("source_amount", 0)),
                        float(settlement_data.get("target_amount", 0)),
                        float(settlement_data.get("fx_rate", 0)),
                        settlement_data.get("corridor_type", ""),
                        int(settlement_data.get("fee_bps", 0)),
                        ts,
                        json.dumps(settlement_data, default=str),
                    ),
                )
        else:
            if settlement_id not in self._mem.fx_settlements:
                self._mem.fx_settlements[settlement_id] = {
                    "settlement_id": settlement_id,
                    "settled_at": ts,
                    **settlement_data,
                }
        return settlement_id

    def get_fx_settlements(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM fx_settlements ORDER BY settled_at DESC LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        settlements = list(self._mem.fx_settlements.values())
        settlements.sort(key=lambda x: x.get("settled_at", ""), reverse=True)
        return settlements[:limit]

    def save_fx_rate(self, pair: str, rate_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO fx_rate_cache (pair, rate, source, cached_at, expires_at) "
                    "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (pair) DO UPDATE SET rate=EXCLUDED.rate, source=EXCLUDED.source, cached_at=EXCLUDED.cached_at, expires_at=EXCLUDED.expires_at",
                    (
                        pair,
                        float(rate_data.get("rate", 0)),
                        rate_data.get("source", "INTERNAL"),
                        ts,
                        rate_data.get("expires_at", ""),
                    ),
                )
        else:
            self._mem.fx_rate_cache[pair] = {"pair": pair, "cached_at": ts, **rate_data}
        return pair

    def get_fx_rates(self) -> Dict[str, Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM fx_rate_cache ORDER BY pair")
                columns = [desc[0] for desc in cur.description]
                return {row[0]: dict(zip(columns, row)) for row in cur.fetchall()}
        return dict(self._mem.fx_rate_cache)

    # Feature 2: Auth persistence
    def save_auth_user(self, user_id: str, user_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO auth_users (user_id, username, role, is_active, created_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (user_id) DO UPDATE SET role=EXCLUDED.role, is_active=EXCLUDED.is_active, data=EXCLUDED.data",
                    (
                        user_id,
                        user_data.get("username", ""),
                        user_data.get("role", "VIEWER"),
                        user_data.get("is_active", True),
                        ts,
                        json.dumps(user_data, default=str),
                    ),
                )
        else:
            self._mem.auth_users[user_id] = {
                "user_id": user_id,
                "created_at": ts,
                **user_data,
            }
        return user_id

    def get_auth_users(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM auth_users ORDER BY created_at DESC LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.auth_users.values())[:limit]

    def save_auth_event(self, event_data: Dict[str, Any]) -> str:
        event_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO auth_events (event_id, event_type, user_id, username, timestamp, data) VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        event_id,
                        event_data.get("event_type", ""),
                        event_data.get("user_id", ""),
                        event_data.get("username", ""),
                        ts,
                        json.dumps(event_data, default=str),
                    ),
                )
        else:
            self._mem.auth_events.append(
                {"event_id": event_id, "timestamp": ts, **event_data}
            )
        return event_id

    # Feature 9: Transaction repair persistence
    def save_repair_scan(self, scan_data: Dict[str, Any]) -> str:
        scan_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO repair_scans (scan_id, total_scanned, needs_repair, clean, scanned_at) VALUES (%s, %s, %s, %s, %s)",
                    (
                        scan_id,
                        int(scan_data.get("total_scanned", 0)),
                        int(scan_data.get("needs_repair", 0)),
                        int(scan_data.get("clean", 0)),
                        ts,
                    ),
                )
        else:
            self._mem.repair_scans.append(
                {"scan_id": scan_id, "scanned_at": ts, **scan_data}
            )
        return scan_id

    def save_repair_result(self, kore_id: str, result_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO repair_results (kore_id, status, repaired_issues, remaining_issues, repaired_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (kore_id) DO UPDATE SET status=EXCLUDED.status, data=EXCLUDED.data",
                    (
                        kore_id,
                        result_data.get("status", ""),
                        json.dumps(result_data.get("repaired_issues", []), default=str),
                        json.dumps(
                            result_data.get("remaining_issues", []), default=str
                        ),
                        ts,
                        json.dumps(result_data, default=str),
                    ),
                )
        else:
            self._mem.repair_results[kore_id] = {
                "kore_id": kore_id,
                "repaired_at": ts,
                **result_data,
            }
        return kore_id

    def get_repair_results(self, limit: int = 100) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM repair_results ORDER BY repaired_at DESC LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        results = list(self._mem.repair_results.values())
        results.sort(key=lambda x: x.get("repaired_at", ""), reverse=True)
        return results[:limit]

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
                    ("monitoring_alerts", "total_monitoring_alerts"),
                    ("fx_settlements", "total_fx_settlements"),
                    ("auth_users", "total_auth_users"),
                    ("repair_results", "total_repair_results"),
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
            "total_monitoring_alerts": len(self._mem.monitoring_alerts),
            "total_fx_settlements": len(self._mem.fx_settlements),
            "total_auth_users": len(self._mem.auth_users),
            "total_repair_results": len(self._mem.repair_results),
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

_FABRIC_SCHEMA = (
    _METADATA_TABLE
    + """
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
)

_PERSISTENCE_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS transactions (
    kore_id TEXT PRIMARY KEY,
    uetr TEXT,
    status TEXT NOT NULL DEFAULT 'CREATED',
    core_status TEXT,
    kore_status TEXT,
    sender_bic TEXT,
    receiver_bic TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    amount REAL,
    currency TEXT DEFAULT 'ZAR',
    payment_type TEXT DEFAULT 'EFT',
    sync_status TEXT DEFAULT 'SYNCED',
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
CREATE INDEX IF NOT EXISTS idx_txn_core_kore_status ON transactions(core_status, kore_status);
CREATE INDEX IF NOT EXISTS idx_state_kore_id ON state_history(kore_id);
CREATE INDEX IF NOT EXISTS idx_slip_kore_id ON bank_slips(kore_id);

CREATE TABLE IF NOT EXISTS uetr_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    sync_status TEXT NOT NULL DEFAULT 'SYNCED',
    correlation_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS uv_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    uetr TEXT,
    current_state TEXT NOT NULL DEFAULT 'SETTLED',
    transition_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS rail_sync_ledger (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    rail_name TEXT NOT NULL,
    is_synced BOOLEAN NOT NULL DEFAULT TRUE,
    last_ack_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (service_name, rail_name)
);
CREATE TABLE IF NOT EXISTS ledger_sync_status (
    id BIGSERIAL PRIMARY KEY,
    service_name TEXT NOT NULL,
    drift_score NUMERIC(10, 6) NOT NULL DEFAULT 0,
    unreconciled_count INTEGER NOT NULL DEFAULT 0,
    last_reconciled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS persistence_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
);
CREATE INDEX IF NOT EXISTS idx_uetr_sync_service ON uetr_sync_ledger(service_name);
CREATE INDEX IF NOT EXISTS idx_uetr_sync_service_status ON uetr_sync_ledger(service_name, sync_status);
CREATE INDEX IF NOT EXISTS idx_uv_sync_service ON uv_sync_ledger(service_name);
CREATE INDEX IF NOT EXISTS idx_rail_sync_service ON rail_sync_ledger(service_name);
CREATE INDEX IF NOT EXISTS idx_ledger_sync_service_updated ON ledger_sync_status(service_name, updated_at DESC);
"""
)

_ONBOARDING_SCHEMA = (
    _METADATA_TABLE
    + """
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
)

_TOPOLOGY_SCHEMA = (
    _METADATA_TABLE
    + """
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
)

_SWIFT_SCHEMA = (
    _METADATA_TABLE
    + """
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
)

_MONITORING_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS monitoring_alerts (
    alert_id TEXT PRIMARY KEY,
    rule_name TEXT,
    severity TEXT DEFAULT 'WARNING',
    status TEXT DEFAULT 'OPEN',
    metric_value REAL,
    threshold REAL,
    triggered_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS monitoring_metrics (
    metric_id TEXT PRIMARY KEY,
    metric_type TEXT,
    value REAL,
    recorded_at TEXT NOT NULL,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_alert_status ON monitoring_alerts(status);
CREATE INDEX IF NOT EXISTS idx_alert_severity ON monitoring_alerts(severity);
"""
)

_FX_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS fx_settlements (
    settlement_id TEXT PRIMARY KEY,
    source_currency TEXT,
    target_currency TEXT,
    source_amount REAL,
    target_amount REAL,
    fx_rate REAL,
    corridor_type TEXT,
    fee_bps INTEGER DEFAULT 0,
    settled_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS fx_rate_cache (
    pair TEXT PRIMARY KEY,
    rate REAL,
    source TEXT DEFAULT 'INTERNAL',
    cached_at TEXT NOT NULL,
    expires_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_fx_corridor ON fx_settlements(corridor_type);
"""
)

_AUTH_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS auth_users (
    user_id TEXT PRIMARY KEY,
    username TEXT UNIQUE,
    role TEXT DEFAULT 'VIEWER',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS auth_tokens (
    token_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    token_type TEXT DEFAULT 'access',
    issued_at TEXT NOT NULL,
    expires_at TEXT,
    revoked BOOLEAN DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS auth_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT,
    user_id TEXT,
    username TEXT,
    timestamp TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS repair_scans (
    scan_id TEXT PRIMARY KEY,
    total_scanned INTEGER DEFAULT 0,
    needs_repair INTEGER DEFAULT 0,
    clean INTEGER DEFAULT 0,
    scanned_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS repair_results (
    kore_id TEXT PRIMARY KEY,
    status TEXT,
    repaired_issues TEXT,
    remaining_issues TEXT,
    repaired_at TEXT NOT NULL,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_auth_username ON auth_users(username);
CREATE INDEX IF NOT EXISTS idx_auth_events_user ON auth_events(user_id);
CREATE INDEX IF NOT EXISTS idx_repair_status ON repair_results(status);
"""
)

_CRM_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS crm_contacts (
    contact_id TEXT PRIMARY KEY,
    contact_type TEXT NOT NULL DEFAULT 'INDIVIDUAL',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    full_name TEXT NOT NULL,
    organization_name TEXT DEFAULT '',
    email TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    mobile TEXT DEFAULT '',
    country TEXT DEFAULT 'ZA',
    primary_bic TEXT DEFAULT '',
    primary_account TEXT DEFAULT '',
    primary_bank_name TEXT DEFAULT '',
    primary_currency TEXT DEFAULT 'ZAR',
    kyc_status TEXT DEFAULT 'NOT_STARTED',
    risk_rating TEXT DEFAULT 'UNRATED',
    sanctions_status TEXT DEFAULT 'CLEAR',
    pep_status TEXT DEFAULT 'NOT_CHECKED',
    segment TEXT DEFAULT '',
    tier TEXT DEFAULT '',
    tenant_id TEXT DEFAULT '',
    assigned_to TEXT DEFAULT '',
    total_payments INTEGER DEFAULT 0,
    total_payment_value_zar REAL DEFAULT 0.0,
    total_settlements INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    created_by TEXT DEFAULT 'system',
    lick_signature TEXT DEFAULT '',
    data JSONB
);
CREATE TABLE IF NOT EXISTS crm_interactions (
    interaction_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    interaction_type TEXT NOT NULL DEFAULT 'NOTE',
    subject TEXT DEFAULT '',
    description TEXT DEFAULT '',
    outcome TEXT DEFAULT '',
    reference_id TEXT DEFAULT '',
    reference_type TEXT DEFAULT '',
    performed_by TEXT DEFAULT 'system',
    tenant_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    data JSONB
);
CREATE TABLE IF NOT EXISTS crm_notes (
    note_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    title TEXT DEFAULT '',
    body TEXT DEFAULT '',
    author TEXT DEFAULT 'system',
    pinned BOOLEAN DEFAULT FALSE,
    tenant_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS crm_relationships (
    relationship_id TEXT PRIMARY KEY,
    source_contact_id TEXT NOT NULL,
    target_contact_id TEXT NOT NULL,
    relationship_type TEXT NOT NULL DEFAULT 'PARTNER',
    description TEXT DEFAULT '',
    effective_from TEXT DEFAULT '',
    effective_to TEXT DEFAULT '',
    tenant_id TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS crm_beneficiary_links (
    link_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    beneficiary_id TEXT NOT NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    linked_at TEXT NOT NULL,
    linked_by TEXT DEFAULT 'system',
    tenant_id TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS crm_audit_trail (
    audit_id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    actor TEXT DEFAULT 'system',
    tenant_id TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    timestamp TEXT NOT NULL,
    data JSONB
);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_tenant ON crm_contacts(tenant_id);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_email ON crm_contacts(email);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_bic ON crm_contacts(primary_bic);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_kyc ON crm_contacts(kyc_status);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_risk ON crm_contacts(risk_rating);
CREATE INDEX IF NOT EXISTS idx_crm_contacts_status ON crm_contacts(status);
CREATE INDEX IF NOT EXISTS idx_crm_interactions_contact ON crm_interactions(contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_interactions_type ON crm_interactions(interaction_type);
CREATE INDEX IF NOT EXISTS idx_crm_notes_contact ON crm_notes(contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_relationships_source ON crm_relationships(source_contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_relationships_target ON crm_relationships(target_contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_benlinks_contact ON crm_beneficiary_links(contact_id);
CREATE INDEX IF NOT EXISTS idx_crm_benlinks_ben ON crm_beneficiary_links(beneficiary_id);
CREATE INDEX IF NOT EXISTS idx_crm_audit_entity ON crm_audit_trail(entity_id);
CREATE INDEX IF NOT EXISTS idx_crm_audit_action ON crm_audit_trail(action);
"""
)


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

    When no connection string is configured, operates with a volatile dev store.
    """
    db_map = {
        "fabric": DB_FABRIC,
        "persistence": DB_PERSISTENCE,
        "onboarding": DB_ONBOARDING,
        "topology": DB_TOPOLOGY,
        "swift": DB_SWIFT,
        "monitoring": DB_MONITORING,
        "fx": DB_FX,
        "auth": DB_AUTH,
        "crm": DB_CRM,
        "": DB_FABRIC,
    }
    db_name = db_map.get(module, module or DB_FABRIC)
    if db_name not in _db_instances:
        _db_instances[db_name] = KoreNetPGDatabase(database=db_name)
    return _db_instances[db_name]
