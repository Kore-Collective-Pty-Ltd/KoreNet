<<<<<<< HEAD
"""
KoreNet PostgreSQL Persistence Layer
Azure PostgreSQL Flexible Server -- Fabric DB + per-module databases.

Architecture:
- Fabric DB (korenet_fabric): Shared ledger, audit trail, cross-module data
- Persistence DB (korenet_persistence): Transactions, state history, bank slips
- Onboarding DB (korenet_onboarding): Bank onboarding records, checklists
- Topology DB (korenet_topology): Corridors, regional connectivity
- SWIFT DB (korenet_swift): SWIFT messages, gpi trackers, correspondent chains
- Entities DB (korenet_entities): KoreID entity profiles, bank accounts, internet
  banking profiles, vault pairings, credit lines.

Connection string from Azure Key Vault via KORENET_PG_CONNECTION_STRING env var.

When no connection string is configured (local dev without PostgreSQL), a volatile
no-PG store is used automatically. SQLite is NOT used.
"""

import json
import logging
import os
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.PostgreSQL")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip() or default)
    except (TypeError, ValueError):
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except (TypeError, ValueError):
        return default


# Bounded connection-establishment behaviour. Without an explicit
# connect_timeout, libpq blocks indefinitely when the server-side connection
# accept path stalls (e.g. under a connection burst or Azure PostgreSQL gateway
# throttling). An indefinite hang during connect blocks application startup
# forever, so we fail fast and retry transient establishment failures with
# exponential backoff. All values are env-overridable for operational tuning.
_PG_CONNECT_TIMEOUT_SECONDS = _env_int("KORENET_PG_CONNECT_TIMEOUT", 10)
_PG_CONNECT_MAX_ATTEMPTS = _env_int("KORENET_PG_CONNECT_MAX_ATTEMPTS", 5)
_PG_CONNECT_BACKOFF_BASE = _env_float("KORENET_PG_CONNECT_BACKOFF_BASE", 0.5)
_PG_CONNECT_BACKOFF_MAX = _env_float("KORENET_PG_CONNECT_BACKOFF_MAX", 5.0)

def _bootstrap_pg_connection_env() -> str:
    """Normalize KORENET_PG_CONNECTION_STRING to korenetprog at import."""
    raw = (
        os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
        or os.environ.get("POSTGRES_CONNECTION_STRING", "").strip()
        or os.environ.get("ConnectionStrings__PostgresConnection", "").strip()
        or os.environ.get("AZURE_POSTGRESQL_CONNECTION_STRING", "").strip()
        or os.environ.get("DATABASE_CONNECTION_STRING", "").strip()
    )
    if not raw:
        return ""
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_pg_connection_string,
    )

    normalized = normalize_pg_connection_string(raw)
    os.environ["KORENET_PG_CONNECTION_STRING"] = normalized
    return normalized


# Connection string from Key Vault (host always korenetprog when configured)
PG_CONNECTION_STRING = _bootstrap_pg_connection_env()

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


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_store_allowed() -> bool:
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    if _is_production():
        return False
    return not bool(PG_CONNECTION_STRING)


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
DB_ENTITIES = os.environ.get("KORENET_DB_ENTITIES", "korenet_entities")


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
        # Entities module: KoreID-anchored profiles, accounts, internet
        # banking profiles, vault pairings, credit lines.
        self.entity_profiles: Dict[str, Dict[str, Any]] = {}
        self.entity_accounts: Dict[str, Dict[str, Any]] = {}
        self.internet_banking_profiles: Dict[str, Dict[str, Any]] = {}
        self.internet_banking_bindings: List[Dict[str, Any]] = []
        self.vault_pairings: Dict[str, Dict[str, Any]] = {}
        self.credit_lines: Dict[str, Dict[str, Any]] = {}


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
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            normalize_pg_connection_string,
        )

        raw_cs = connection_string or PG_CONNECTION_STRING or ""
        self._connection_string = (
            normalize_pg_connection_string(raw_cs) if raw_cs else ""
        )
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
            skip_boot = os.environ.get("KORENET_SKIP_PG_SCHEMA_ON_BOOT", "").lower() in (
                "1",
                "true",
                "yes",
            )
            if not skip_boot:
                self._initialize_pg_schema()
            logger.info(
                "KoreNetPGDatabase initialized (PostgreSQL) -- db=%s",
                self._database or "default",
            )
        else:
            if _is_production() and not _volatile_store_allowed():
                raise RuntimeError(
                    "KoreNetPGDatabase: production requires KORENET_PG_CONNECTION_STRING "
                    "(volatile in-memory store is dev-only). Set KORENET_DEV_VOLATILE=1 "
                    "only for explicit local development."
                )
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
        dsn = params.pop("dsn", None)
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

        # Enforce a bounded connect timeout so a stalled server-side accept
        # fails fast instead of hanging the caller (and application startup)
        # indefinitely. Only inject when the caller/DSN has not already set one.
        if "connect_timeout" not in params and not (dsn and "connect_timeout" in dsn):
            params["connect_timeout"] = _PG_CONNECT_TIMEOUT_SECONDS

        conn = None
        for attempt in range(1, _PG_CONNECT_MAX_ATTEMPTS + 1):
            try:
                if dsn:
                    conn = psycopg2.connect(dsn, **params)
                else:
                    conn = psycopg2.connect(**params)
                break
            except psycopg2.OperationalError as exc:
                # Transient establishment failure (timeout / connection refused /
                # too many clients). Retry with exponential backoff; re-raise on
                # the final attempt to fail closed honestly.
                if attempt >= _PG_CONNECT_MAX_ATTEMPTS:
                    logger.error(
                        "KoreNetPGDatabase: PostgreSQL connect failed after %d attempts: %s",
                        _PG_CONNECT_MAX_ATTEMPTS,
                        exc,
                    )
                    raise
                delay = min(
                    _PG_CONNECT_BACKOFF_BASE * (2 ** (attempt - 1)),
                    _PG_CONNECT_BACKOFF_MAX,
                )
                logger.warning(
                    "KoreNetPGDatabase: PostgreSQL connect attempt %d/%d failed (%s); "
                    "retrying in %.1fs",
                    attempt,
                    _PG_CONNECT_MAX_ATTEMPTS,
                    exc.__class__.__name__,
                    delay,
                )
                time.sleep(delay)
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
        # Fixed 64-bit key ('KORENET' in ASCII) for the schema-init advisory lock.
        schema_init_lock_key = 0x4B4F52454E4554
        with self._connect() as conn:
            cur = conn.cursor()
            # Single-flight across concurrent replicas / uvicorn workers: a
            # transaction-scoped advisory lock serializes schema initialization
            # so simultaneous boots cannot deadlock on the AccessExclusiveLock
            # that CREATE TABLE ... briefly takes. It is auto-released when this
            # transaction commits in _connect(); waiters then run the idempotent
            # CREATE TABLE IF NOT EXISTS batch as a fast no-op.
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (schema_init_lock_key,))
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
        elif db == DB_ENTITIES:
            return _ENTITIES_SCHEMA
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

    # -----------------------------------------------------------------
    # Entities module — KoreID-anchored profiles, accounts, internet
    # banking profiles, vault pairings, credit lines.
    # -----------------------------------------------------------------

    def save_entity_profile(self, profile: Dict[str, Any]) -> str:
        kore_id = profile["kore_id"]
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO entity_profiles (kore_id, entity_type, full_name, organisation_name, email, country, region, status, kyc_status, lick_signature, created_at, updated_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (kore_id) DO UPDATE SET "
                    "entity_type=EXCLUDED.entity_type, full_name=EXCLUDED.full_name, organisation_name=EXCLUDED.organisation_name, "
                    "email=EXCLUDED.email, country=EXCLUDED.country, region=EXCLUDED.region, status=EXCLUDED.status, "
                    "kyc_status=EXCLUDED.kyc_status, lick_signature=EXCLUDED.lick_signature, updated_at=EXCLUDED.updated_at, "
                    "data=EXCLUDED.data",
                    (
                        kore_id,
                        profile.get("entity_type", "INDIVIDUAL"),
                        profile.get("full_name", ""),
                        profile.get("organisation_name", ""),
                        profile.get("email", ""),
                        profile.get("country", ""),
                        profile.get("region", ""),
                        profile.get("status", "ACTIVE"),
                        profile.get("kyc_status", "VERIFIED"),
                        profile.get("lick_signature", ""),
                        profile.get("created_at", ts),
                        ts,
                        json.dumps(profile.get("data", {}), default=str),
                    ),
                )
        else:
            self._mem.entity_profiles[kore_id] = {
                "kore_id": kore_id,
                "created_at": profile.get("created_at", ts),
                "updated_at": ts,
                **profile,
            }
        return kore_id

    def get_entity_profile(self, kore_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM entity_profiles WHERE kore_id = %s", (kore_id,)
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.entity_profiles.get(kore_id)

    def save_entity_account(self, account: Dict[str, Any]) -> str:
        account_id = account.get("account_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO entity_accounts (account_id, kore_id, bank_bic, bank_name, account_number, account_holder, account_type, currency, country, branch_code, iban, routing_number, swift_address, capacity, company_name, rails, regulators, tier, jurisdiction, status, opened_at, updated_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (bank_bic, account_number) DO UPDATE SET "
                    "account_holder=EXCLUDED.account_holder, account_type=EXCLUDED.account_type, currency=EXCLUDED.currency, "
                    "capacity=EXCLUDED.capacity, company_name=EXCLUDED.company_name, rails=EXCLUDED.rails, "
                    "regulators=EXCLUDED.regulators, tier=EXCLUDED.tier, jurisdiction=EXCLUDED.jurisdiction, "
                    "status=EXCLUDED.status, updated_at=EXCLUDED.updated_at, lick_signature=EXCLUDED.lick_signature, "
                    "data=EXCLUDED.data "
                    "RETURNING account_id",
                    (
                        account_id,
                        account["kore_id"],
                        account["bank_bic"],
                        account["bank_name"],
                        account["account_number"],
                        account["account_holder"],
                        account.get("account_type", "CURRENT"),
                        account.get("currency", "USD"),
                        account.get("country", ""),
                        account.get("branch_code", ""),
                        account.get("iban", ""),
                        account.get("routing_number", ""),
                        account.get("swift_address", ""),
                        account.get("capacity", "INDIVIDUAL"),
                        account.get("company_name", ""),
                        json.dumps(account.get("rails", []), default=str),
                        json.dumps(account.get("regulators", []), default=str),
                        account.get("tier", "TIER_1"),
                        account.get("jurisdiction", ""),
                        account.get("status", "ACTIVE"),
                        account.get("opened_at", ts),
                        ts,
                        account.get("lick_signature", ""),
                        json.dumps(account.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    a
                    for a in self._mem.entity_accounts.values()
                    if a.get("bank_bic") == account["bank_bic"]
                    and a.get("account_number") == account["account_number"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["account_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause: only the mutable
                # fields are overwritten on conflict.  Immutable identity
                # fields (kore_id, bank_bic, bank_name, account_number,
                # country, branch_code, iban, routing_number, swift_address)
                # remain bound to the original row.
                _mutable_fields = (
                    "account_holder",
                    "account_type",
                    "currency",
                    "capacity",
                    "company_name",
                    "rails",
                    "regulators",
                    "tier",
                    "jurisdiction",
                    "status",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in account:
                        updated[_field] = account[_field]
                updated["account_id"] = existing_id
                updated["opened_at"] = existing.get(
                    "opened_at", account.get("opened_at", ts)
                )
                updated["updated_at"] = ts
                self._mem.entity_accounts[existing_id] = updated
                return existing_id
            self._mem.entity_accounts[account_id] = {
                **account,
                "account_id": account_id,
                "opened_at": account.get("opened_at", ts),
                "updated_at": ts,
            }
        return account_id

    def get_entity_accounts(
        self,
        kore_id: str,
        bank_bic: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s"]
                params: List[Any] = [kore_id]
                if bank_bic:
                    conditions.append("bank_bic = %s")
                    params.append(bank_bic)
                if country:
                    conditions.append("country = %s")
                    params.append(country)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM entity_accounts WHERE {where} ORDER BY opened_at",
                    params,
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        results = [
            a
            for a in self._mem.entity_accounts.values()
            if a.get("kore_id") == kore_id
            and (not bank_bic or a.get("bank_bic") == bank_bic)
            and (not country or a.get("country") == country)
        ]
        results.sort(key=lambda x: x.get("opened_at", ""))
        return results

    def save_internet_banking_profile(self, profile: Dict[str, Any]) -> str:
        profile_id = profile.get("profile_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO internet_banking_profiles (profile_id, kore_id, bank_bic, bank_name, profile_type, username, display_name, portal_url, mfa_enrolled, status, created_at, updated_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (bank_bic, username) DO UPDATE SET "
                    "kore_id=EXCLUDED.kore_id, profile_type=EXCLUDED.profile_type, display_name=EXCLUDED.display_name, "
                    "portal_url=EXCLUDED.portal_url, mfa_enrolled=EXCLUDED.mfa_enrolled, status=EXCLUDED.status, "
                    "updated_at=EXCLUDED.updated_at, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data "
                    "RETURNING profile_id",
                    (
                        profile_id,
                        profile["kore_id"],
                        profile["bank_bic"],
                        profile["bank_name"],
                        profile.get("profile_type", "PERSONAL"),
                        profile["username"],
                        profile["display_name"],
                        profile.get("portal_url", ""),
                        bool(profile.get("mfa_enrolled", True)),
                        profile.get("status", "ACTIVE"),
                        profile.get("created_at", ts),
                        ts,
                        profile.get("lick_signature", ""),
                        json.dumps(profile.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    p
                    for p in self._mem.internet_banking_profiles.values()
                    if p.get("bank_bic") == profile["bank_bic"]
                    and p.get("username") == profile["username"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["profile_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause.  Immutable
                # identity fields (bank_bic, bank_name, username,
                # created_at) remain bound to the original row.
                _mutable_fields = (
                    "kore_id",
                    "profile_type",
                    "display_name",
                    "portal_url",
                    "mfa_enrolled",
                    "status",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in profile:
                        updated[_field] = profile[_field]
                updated["profile_id"] = existing_id
                updated["created_at"] = existing.get(
                    "created_at", profile.get("created_at", ts)
                )
                updated["updated_at"] = ts
                self._mem.internet_banking_profiles[existing_id] = updated
                return existing_id
            self._mem.internet_banking_profiles[profile_id] = {
                **profile,
                "profile_id": profile_id,
                "created_at": profile.get("created_at", ts),
                "updated_at": ts,
            }
        return profile_id

    def get_internet_banking_profile(
        self,
        kore_id: str,
        bank_bic: str,
        profile_type: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s", "bank_bic = %s"]
                params: List[Any] = [kore_id, bank_bic]
                if profile_type:
                    conditions.append("profile_type = %s")
                    params.append(profile_type)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM internet_banking_profiles WHERE {where} ORDER BY created_at LIMIT 1",
                    params,
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        for p in self._mem.internet_banking_profiles.values():
            if (
                p.get("kore_id") == kore_id
                and p.get("bank_bic") == bank_bic
                and (not profile_type or p.get("profile_type") == profile_type)
            ):
                return p
        return None

    def bind_account_to_profile(
        self,
        profile_id: str,
        account_id: str,
        kore_id: str,
        role: str = "OWNER",
        lick_signature: str = "",
    ) -> str:
        binding_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO internet_banking_account_bindings (binding_id, profile_id, account_id, kore_id, role, bound_at, lick_signature) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (profile_id, account_id) DO UPDATE SET role=EXCLUDED.role, lick_signature=EXCLUDED.lick_signature "
                    "RETURNING binding_id",
                    (
                        binding_id,
                        profile_id,
                        account_id,
                        kore_id,
                        role,
                        ts,
                        lick_signature,
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            for existing in self._mem.internet_banking_bindings:
                if (
                    existing.get("profile_id") == profile_id
                    and existing.get("account_id") == account_id
                ):
                    existing["role"] = role
                    existing["lick_signature"] = lick_signature
                    return existing["binding_id"]
            self._mem.internet_banking_bindings.append(
                {
                    "binding_id": binding_id,
                    "profile_id": profile_id,
                    "account_id": account_id,
                    "kore_id": kore_id,
                    "role": role,
                    "bound_at": ts,
                    "lick_signature": lick_signature,
                }
            )
        return binding_id

    def get_accounts_for_profile(self, profile_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT a.* FROM entity_accounts a "
                    "INNER JOIN internet_banking_account_bindings b ON b.account_id = a.account_id "
                    "WHERE b.profile_id = %s "
                    "ORDER BY a.opened_at",
                    (profile_id,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        account_ids = {
            b["account_id"]
            for b in self._mem.internet_banking_bindings
            if b.get("profile_id") == profile_id
        }
        return [
            a
            for a in self._mem.entity_accounts.values()
            if a.get("account_id") in account_ids
        ]

    def save_vault_pairing(self, pairing: Dict[str, Any]) -> str:
        pairing_id = pairing.get("pairing_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO vault_pairings (pairing_id, vault_id, account_id, kore_id, bank_bic, pairing_type, status, multi_sig_threshold, authorised_signers, paired_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (vault_id, account_id) DO UPDATE SET "
                    "pairing_type=EXCLUDED.pairing_type, status=EXCLUDED.status, multi_sig_threshold=EXCLUDED.multi_sig_threshold, "
                    "authorised_signers=EXCLUDED.authorised_signers, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data "
                    "RETURNING pairing_id",
                    (
                        pairing_id,
                        pairing["vault_id"],
                        pairing["account_id"],
                        pairing["kore_id"],
                        pairing["bank_bic"],
                        pairing.get("pairing_type", "NOSTRO"),
                        pairing.get("status", "ACTIVE"),
                        int(pairing.get("multi_sig_threshold", 1)),
                        json.dumps(pairing.get("authorised_signers", []), default=str),
                        pairing.get("paired_at", ts),
                        pairing.get("lick_signature", ""),
                        json.dumps(pairing.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    p
                    for p in self._mem.vault_pairings.values()
                    if p.get("vault_id") == pairing["vault_id"]
                    and p.get("account_id") == pairing["account_id"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["pairing_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause.  Immutable
                # identity fields (vault_id, account_id, kore_id, bank_bic,
                # paired_at) remain bound to the original row.
                _mutable_fields = (
                    "pairing_type",
                    "status",
                    "multi_sig_threshold",
                    "authorised_signers",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in pairing:
                        updated[_field] = pairing[_field]
                updated["pairing_id"] = existing_id
                updated["paired_at"] = existing.get(
                    "paired_at", pairing.get("paired_at", ts)
                )
                self._mem.vault_pairings[existing_id] = updated
                return existing_id
            self._mem.vault_pairings[pairing_id] = {
                **pairing,
                "pairing_id": pairing_id,
                "paired_at": pairing.get("paired_at", ts),
            }
        return pairing_id

    def save_credit_line(self, credit_line: Dict[str, Any]) -> str:
        credit_line_id = credit_line.get("credit_line_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO credit_lines (credit_line_id, account_id, kore_id, bank_bic, counterparty_kore_id, counterparty_account_id, direction, limit_amount, currency, utilisation, status, activated_at, expires_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (credit_line_id) DO UPDATE SET "
                    "limit_amount=EXCLUDED.limit_amount, utilisation=EXCLUDED.utilisation, status=EXCLUDED.status, "
                    "expires_at=EXCLUDED.expires_at, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data",
                    (
                        credit_line_id,
                        credit_line["account_id"],
                        credit_line["kore_id"],
                        credit_line["bank_bic"],
                        credit_line.get("counterparty_kore_id", ""),
                        credit_line.get("counterparty_account_id", ""),
                        credit_line.get("direction", "OUTBOUND"),
                        float(credit_line["limit_amount"]),
                        credit_line.get("currency", "USD"),
                        float(credit_line.get("utilisation", 0.0)),
                        credit_line.get("status", "ACTIVE"),
                        credit_line.get("activated_at", ts),
                        credit_line.get("expires_at", ""),
                        credit_line.get("lick_signature", ""),
                        json.dumps(credit_line.get("data", {}), default=str),
                    ),
                )
        else:
            self._mem.credit_lines[credit_line_id] = {
                "credit_line_id": credit_line_id,
                "activated_at": credit_line.get("activated_at", ts),
                **credit_line,
            }
        return credit_line_id

    def get_credit_lines(
        self, kore_id: str, account_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s"]
                params: List[Any] = [kore_id]
                if account_id:
                    conditions.append("account_id = %s")
                    params.append(account_id)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM credit_lines WHERE {where} ORDER BY activated_at",
                    params,
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [
            cl
            for cl in self._mem.credit_lines.values()
            if cl.get("kore_id") == kore_id
            and (not account_id or cl.get("account_id") == account_id)
        ]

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
                        tracker_data.get("status") or "UNKNOWN",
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
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    amount REAL,
    currency TEXT DEFAULT 'ZAR',
    payment_type TEXT DEFAULT 'EFT',
    sync_status TEXT DEFAULT 'SYNCED',
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    rail TEXT,
    label TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS transaction_settlement_parties (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    uetr TEXT,
    sender_bic TEXT,
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    rail TEXT,
    amount NUMERIC(20, 2),
    currency TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS transaction_payment_references (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    label TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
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
    status TEXT DEFAULT 'UNKNOWN',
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
-- Self-heal: an existing crm_contacts may predate this schema (e.g. an early
-- M365-contacts shape with only id/name/company/email/phone/...), and
-- CREATE TABLE IF NOT EXISTS is a no-op on it. Without these idempotent ADD
-- COLUMNs the indexes below would raise 'column "<col>" does not exist' and
-- abort the entire CRM schema init (and every caller that constructs
-- KoreNetPGDatabase(database=DB_CRM), including the scaffold store). Each ADD
-- COLUMN IF NOT EXISTS is additive, nullable/defaulted, and loss-free.
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS contact_type TEXT NOT NULL DEFAULT 'INDIVIDUAL';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'ACTIVE';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS full_name TEXT NOT NULL DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS organization_name TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS email TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS phone TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS mobile TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS country TEXT DEFAULT 'ZA';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_bic TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_account TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_bank_name TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_currency TEXT DEFAULT 'ZAR';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS kyc_status TEXT DEFAULT 'NOT_STARTED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS risk_rating TEXT DEFAULT 'UNRATED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS sanctions_status TEXT DEFAULT 'CLEAR';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS pep_status TEXT DEFAULT 'NOT_CHECKED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS segment TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS tier TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS assigned_to TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_payments INTEGER DEFAULT 0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_payment_value_zar REAL DEFAULT 0.0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_settlements INTEGER DEFAULT 0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS created_by TEXT DEFAULT 'system';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS lick_signature TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS data JSONB;
ALTER TABLE crm_interactions ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_notes ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_relationships ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_beneficiary_links ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_audit_trail ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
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

_ENTITIES_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS entity_profiles (
    kore_id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL DEFAULT 'INDIVIDUAL',
    full_name TEXT NOT NULL,
    organisation_name TEXT DEFAULT '',
    email TEXT DEFAULT '',
    country TEXT DEFAULT '',
    region TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    kyc_status TEXT NOT NULL DEFAULT 'VERIFIED',
    lick_signature TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    data JSONB
);
CREATE TABLE IF NOT EXISTS entity_accounts (
    account_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    account_number TEXT NOT NULL,
    account_holder TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'CURRENT',
    currency TEXT NOT NULL DEFAULT 'USD',
    country TEXT NOT NULL DEFAULT '',
    branch_code TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    routing_number TEXT DEFAULT '',
    swift_address TEXT DEFAULT '',
    capacity TEXT NOT NULL DEFAULT 'INDIVIDUAL',
    company_name TEXT DEFAULT '',
    rails JSONB,
    regulators JSONB,
    tier TEXT DEFAULT 'TIER_1',
    jurisdiction TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    opened_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (bank_bic, account_number)
);
CREATE TABLE IF NOT EXISTS internet_banking_profiles (
    profile_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    profile_type TEXT NOT NULL DEFAULT 'PERSONAL',
    username TEXT NOT NULL,
    display_name TEXT NOT NULL,
    portal_url TEXT DEFAULT '',
    mfa_enrolled BOOLEAN DEFAULT TRUE,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (bank_bic, username)
);
CREATE TABLE IF NOT EXISTS internet_banking_account_bindings (
    binding_id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'OWNER',
    bound_at TEXT NOT NULL,
    lick_signature TEXT DEFAULT '',
    UNIQUE (profile_id, account_id)
);
CREATE TABLE IF NOT EXISTS vault_pairings (
    pairing_id TEXT PRIMARY KEY,
    vault_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    pairing_type TEXT NOT NULL DEFAULT 'NOSTRO',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    multi_sig_threshold INTEGER NOT NULL DEFAULT 1,
    authorised_signers JSONB,
    paired_at TEXT NOT NULL,
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (vault_id, account_id)
);
CREATE TABLE IF NOT EXISTS credit_lines (
    credit_line_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    counterparty_kore_id TEXT DEFAULT '',
    counterparty_account_id TEXT DEFAULT '',
    direction TEXT NOT NULL DEFAULT 'OUTBOUND',
    limit_amount DOUBLE PRECISION NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    utilisation DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    activated_at TEXT NOT NULL,
    expires_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB
);
CREATE INDEX IF NOT EXISTS idx_entity_profiles_email ON entity_profiles(email);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_kore_id ON entity_accounts(kore_id);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_bank ON entity_accounts(bank_bic);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_capacity ON entity_accounts(capacity);
CREATE INDEX IF NOT EXISTS idx_ib_profiles_kore_id ON internet_banking_profiles(kore_id);
CREATE INDEX IF NOT EXISTS idx_ib_profiles_bank ON internet_banking_profiles(bank_bic);
CREATE INDEX IF NOT EXISTS idx_ib_bindings_profile ON internet_banking_account_bindings(profile_id);
CREATE INDEX IF NOT EXISTS idx_ib_bindings_account ON internet_banking_account_bindings(account_id);
CREATE INDEX IF NOT EXISTS idx_vault_pairings_kore_id ON vault_pairings(kore_id);
CREATE INDEX IF NOT EXISTS idx_vault_pairings_account ON vault_pairings(account_id);
CREATE INDEX IF NOT EXISTS idx_credit_lines_account ON credit_lines(account_id);
CREATE INDEX IF NOT EXISTS idx_credit_lines_status ON credit_lines(status);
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
        "entities": DB_ENTITIES,
        "": DB_FABRIC,
    }
    db_name = db_map.get(module, module or DB_FABRIC)
    if db_name not in _db_instances:
        _db_instances[db_name] = KoreNetPGDatabase(database=db_name)
    return _db_instances[db_name]
=======
"""
KoreNet PostgreSQL Persistence Layer
Azure PostgreSQL Flexible Server -- Fabric DB + per-module databases.

Architecture:
- Fabric DB (korenet_fabric): Shared ledger, audit trail, cross-module data
- Persistence DB (korenet_persistence): Transactions, state history, bank slips
- Onboarding DB (korenet_onboarding): Bank onboarding records, checklists
- Topology DB (korenet_topology): Corridors, regional connectivity
- SWIFT DB (korenet_swift): SWIFT messages, gpi trackers, correspondent chains
- Entities DB (korenet_entities): KoreID entity profiles, bank accounts, internet
  banking profiles, vault pairings, credit lines.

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

def _bootstrap_pg_connection_env() -> str:
    """Normalize KORENET_PG_CONNECTION_STRING to korenetprog at import."""
    raw = (
        os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
        or os.environ.get("POSTGRES_CONNECTION_STRING", "").strip()
        or os.environ.get("ConnectionStrings__PostgresConnection", "").strip()
        or os.environ.get("AZURE_POSTGRESQL_CONNECTION_STRING", "").strip()
        or os.environ.get("DATABASE_CONNECTION_STRING", "").strip()
    )
    if not raw:
        return ""
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_pg_connection_string,
    )

    normalized = normalize_pg_connection_string(raw)
    os.environ["KORENET_PG_CONNECTION_STRING"] = normalized
    return normalized


# Connection string from Key Vault (host always korenetprog when configured)
PG_CONNECTION_STRING = _bootstrap_pg_connection_env()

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


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_store_allowed() -> bool:
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    if _is_production():
        return False
    return not bool(PG_CONNECTION_STRING)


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
DB_ENTITIES = os.environ.get("KORENET_DB_ENTITIES", "korenet_entities")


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
        # Entities module: KoreID-anchored profiles, accounts, internet
        # banking profiles, vault pairings, credit lines.
        self.entity_profiles: Dict[str, Dict[str, Any]] = {}
        self.entity_accounts: Dict[str, Dict[str, Any]] = {}
        self.internet_banking_profiles: Dict[str, Dict[str, Any]] = {}
        self.internet_banking_bindings: List[Dict[str, Any]] = []
        self.vault_pairings: Dict[str, Dict[str, Any]] = {}
        self.credit_lines: Dict[str, Dict[str, Any]] = {}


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
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            normalize_pg_connection_string,
        )

        raw_cs = connection_string or PG_CONNECTION_STRING or ""
        self._connection_string = (
            normalize_pg_connection_string(raw_cs) if raw_cs else ""
        )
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
            skip_boot = os.environ.get("KORENET_SKIP_PG_SCHEMA_ON_BOOT", "").lower() in (
                "1",
                "true",
                "yes",
            )
            if not skip_boot:
                self._initialize_pg_schema()
            logger.info(
                "KoreNetPGDatabase initialized (PostgreSQL) -- db=%s",
                self._database or "default",
            )
        else:
            if _is_production() and not _volatile_store_allowed():
                raise RuntimeError(
                    "KoreNetPGDatabase: production requires KORENET_PG_CONNECTION_STRING "
                    "(volatile in-memory store is dev-only). Set KORENET_DEV_VOLATILE=1 "
                    "only for explicit local development."
                )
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
        dsn = params.pop("dsn", None)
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
        if dsn:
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
        # Fixed 64-bit key ('KORENET' in ASCII) for the schema-init advisory lock.
        schema_init_lock_key = 0x4B4F52454E4554
        with self._connect() as conn:
            cur = conn.cursor()
            # Single-flight across concurrent replicas / uvicorn workers: a
            # transaction-scoped advisory lock serializes schema initialization
            # so simultaneous boots cannot deadlock on the AccessExclusiveLock
            # that CREATE TABLE ... briefly takes. It is auto-released when this
            # transaction commits in _connect(); waiters then run the idempotent
            # CREATE TABLE IF NOT EXISTS batch as a fast no-op.
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (schema_init_lock_key,))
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
        elif db == DB_ENTITIES:
            return _ENTITIES_SCHEMA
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

    # -----------------------------------------------------------------
    # Entities module — KoreID-anchored profiles, accounts, internet
    # banking profiles, vault pairings, credit lines.
    # -----------------------------------------------------------------

    def save_entity_profile(self, profile: Dict[str, Any]) -> str:
        kore_id = profile["kore_id"]
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO entity_profiles (kore_id, entity_type, full_name, organisation_name, email, country, region, status, kyc_status, lick_signature, created_at, updated_at, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (kore_id) DO UPDATE SET "
                    "entity_type=EXCLUDED.entity_type, full_name=EXCLUDED.full_name, organisation_name=EXCLUDED.organisation_name, "
                    "email=EXCLUDED.email, country=EXCLUDED.country, region=EXCLUDED.region, status=EXCLUDED.status, "
                    "kyc_status=EXCLUDED.kyc_status, lick_signature=EXCLUDED.lick_signature, updated_at=EXCLUDED.updated_at, "
                    "data=EXCLUDED.data",
                    (
                        kore_id,
                        profile.get("entity_type", "INDIVIDUAL"),
                        profile.get("full_name", ""),
                        profile.get("organisation_name", ""),
                        profile.get("email", ""),
                        profile.get("country", ""),
                        profile.get("region", ""),
                        profile.get("status", "ACTIVE"),
                        profile.get("kyc_status", "VERIFIED"),
                        profile.get("lick_signature", ""),
                        profile.get("created_at", ts),
                        ts,
                        json.dumps(profile.get("data", {}), default=str),
                    ),
                )
        else:
            self._mem.entity_profiles[kore_id] = {
                "kore_id": kore_id,
                "created_at": profile.get("created_at", ts),
                "updated_at": ts,
                **profile,
            }
        return kore_id

    def get_entity_profile(self, kore_id: str) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT * FROM entity_profiles WHERE kore_id = %s", (kore_id,)
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.entity_profiles.get(kore_id)

    def save_entity_account(self, account: Dict[str, Any]) -> str:
        account_id = account.get("account_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO entity_accounts (account_id, kore_id, bank_bic, bank_name, account_number, account_holder, account_type, currency, country, branch_code, iban, routing_number, swift_address, capacity, company_name, rails, regulators, tier, jurisdiction, status, opened_at, updated_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (bank_bic, account_number) DO UPDATE SET "
                    "account_holder=EXCLUDED.account_holder, account_type=EXCLUDED.account_type, currency=EXCLUDED.currency, "
                    "capacity=EXCLUDED.capacity, company_name=EXCLUDED.company_name, rails=EXCLUDED.rails, "
                    "regulators=EXCLUDED.regulators, tier=EXCLUDED.tier, jurisdiction=EXCLUDED.jurisdiction, "
                    "status=EXCLUDED.status, updated_at=EXCLUDED.updated_at, lick_signature=EXCLUDED.lick_signature, "
                    "data=EXCLUDED.data "
                    "RETURNING account_id",
                    (
                        account_id,
                        account["kore_id"],
                        account["bank_bic"],
                        account["bank_name"],
                        account["account_number"],
                        account["account_holder"],
                        account.get("account_type", "CURRENT"),
                        account.get("currency", "USD"),
                        account.get("country", ""),
                        account.get("branch_code", ""),
                        account.get("iban", ""),
                        account.get("routing_number", ""),
                        account.get("swift_address", ""),
                        account.get("capacity", "INDIVIDUAL"),
                        account.get("company_name", ""),
                        json.dumps(account.get("rails", []), default=str),
                        json.dumps(account.get("regulators", []), default=str),
                        account.get("tier", "TIER_1"),
                        account.get("jurisdiction", ""),
                        account.get("status", "ACTIVE"),
                        account.get("opened_at", ts),
                        ts,
                        account.get("lick_signature", ""),
                        json.dumps(account.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    a
                    for a in self._mem.entity_accounts.values()
                    if a.get("bank_bic") == account["bank_bic"]
                    and a.get("account_number") == account["account_number"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["account_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause: only the mutable
                # fields are overwritten on conflict.  Immutable identity
                # fields (kore_id, bank_bic, bank_name, account_number,
                # country, branch_code, iban, routing_number, swift_address)
                # remain bound to the original row.
                _mutable_fields = (
                    "account_holder",
                    "account_type",
                    "currency",
                    "capacity",
                    "company_name",
                    "rails",
                    "regulators",
                    "tier",
                    "jurisdiction",
                    "status",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in account:
                        updated[_field] = account[_field]
                updated["account_id"] = existing_id
                updated["opened_at"] = existing.get(
                    "opened_at", account.get("opened_at", ts)
                )
                updated["updated_at"] = ts
                self._mem.entity_accounts[existing_id] = updated
                return existing_id
            self._mem.entity_accounts[account_id] = {
                **account,
                "account_id": account_id,
                "opened_at": account.get("opened_at", ts),
                "updated_at": ts,
            }
        return account_id

    def get_entity_accounts(
        self,
        kore_id: str,
        bank_bic: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s"]
                params: List[Any] = [kore_id]
                if bank_bic:
                    conditions.append("bank_bic = %s")
                    params.append(bank_bic)
                if country:
                    conditions.append("country = %s")
                    params.append(country)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM entity_accounts WHERE {where} ORDER BY opened_at",
                    params,
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        results = [
            a
            for a in self._mem.entity_accounts.values()
            if a.get("kore_id") == kore_id
            and (not bank_bic or a.get("bank_bic") == bank_bic)
            and (not country or a.get("country") == country)
        ]
        results.sort(key=lambda x: x.get("opened_at", ""))
        return results

    def save_internet_banking_profile(self, profile: Dict[str, Any]) -> str:
        profile_id = profile.get("profile_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO internet_banking_profiles (profile_id, kore_id, bank_bic, bank_name, profile_type, username, display_name, portal_url, mfa_enrolled, status, created_at, updated_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (bank_bic, username) DO UPDATE SET "
                    "kore_id=EXCLUDED.kore_id, profile_type=EXCLUDED.profile_type, display_name=EXCLUDED.display_name, "
                    "portal_url=EXCLUDED.portal_url, mfa_enrolled=EXCLUDED.mfa_enrolled, status=EXCLUDED.status, "
                    "updated_at=EXCLUDED.updated_at, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data "
                    "RETURNING profile_id",
                    (
                        profile_id,
                        profile["kore_id"],
                        profile["bank_bic"],
                        profile["bank_name"],
                        profile.get("profile_type", "PERSONAL"),
                        profile["username"],
                        profile["display_name"],
                        profile.get("portal_url", ""),
                        bool(profile.get("mfa_enrolled", True)),
                        profile.get("status", "ACTIVE"),
                        profile.get("created_at", ts),
                        ts,
                        profile.get("lick_signature", ""),
                        json.dumps(profile.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    p
                    for p in self._mem.internet_banking_profiles.values()
                    if p.get("bank_bic") == profile["bank_bic"]
                    and p.get("username") == profile["username"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["profile_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause.  Immutable
                # identity fields (bank_bic, bank_name, username,
                # created_at) remain bound to the original row.
                _mutable_fields = (
                    "kore_id",
                    "profile_type",
                    "display_name",
                    "portal_url",
                    "mfa_enrolled",
                    "status",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in profile:
                        updated[_field] = profile[_field]
                updated["profile_id"] = existing_id
                updated["created_at"] = existing.get(
                    "created_at", profile.get("created_at", ts)
                )
                updated["updated_at"] = ts
                self._mem.internet_banking_profiles[existing_id] = updated
                return existing_id
            self._mem.internet_banking_profiles[profile_id] = {
                **profile,
                "profile_id": profile_id,
                "created_at": profile.get("created_at", ts),
                "updated_at": ts,
            }
        return profile_id

    def get_internet_banking_profile(
        self,
        kore_id: str,
        bank_bic: str,
        profile_type: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s", "bank_bic = %s"]
                params: List[Any] = [kore_id, bank_bic]
                if profile_type:
                    conditions.append("profile_type = %s")
                    params.append(profile_type)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM internet_banking_profiles WHERE {where} ORDER BY created_at LIMIT 1",
                    params,
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        for p in self._mem.internet_banking_profiles.values():
            if (
                p.get("kore_id") == kore_id
                and p.get("bank_bic") == bank_bic
                and (not profile_type or p.get("profile_type") == profile_type)
            ):
                return p
        return None

    def bind_account_to_profile(
        self,
        profile_id: str,
        account_id: str,
        kore_id: str,
        role: str = "OWNER",
        lick_signature: str = "",
    ) -> str:
        binding_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO internet_banking_account_bindings (binding_id, profile_id, account_id, kore_id, role, bound_at, lick_signature) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (profile_id, account_id) DO UPDATE SET role=EXCLUDED.role, lick_signature=EXCLUDED.lick_signature "
                    "RETURNING binding_id",
                    (
                        binding_id,
                        profile_id,
                        account_id,
                        kore_id,
                        role,
                        ts,
                        lick_signature,
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            for existing in self._mem.internet_banking_bindings:
                if (
                    existing.get("profile_id") == profile_id
                    and existing.get("account_id") == account_id
                ):
                    existing["role"] = role
                    existing["lick_signature"] = lick_signature
                    return existing["binding_id"]
            self._mem.internet_banking_bindings.append(
                {
                    "binding_id": binding_id,
                    "profile_id": profile_id,
                    "account_id": account_id,
                    "kore_id": kore_id,
                    "role": role,
                    "bound_at": ts,
                    "lick_signature": lick_signature,
                }
            )
        return binding_id

    def get_accounts_for_profile(self, profile_id: str) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT a.* FROM entity_accounts a "
                    "INNER JOIN internet_banking_account_bindings b ON b.account_id = a.account_id "
                    "WHERE b.profile_id = %s "
                    "ORDER BY a.opened_at",
                    (profile_id,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        account_ids = {
            b["account_id"]
            for b in self._mem.internet_banking_bindings
            if b.get("profile_id") == profile_id
        }
        return [
            a
            for a in self._mem.entity_accounts.values()
            if a.get("account_id") in account_ids
        ]

    def save_vault_pairing(self, pairing: Dict[str, Any]) -> str:
        pairing_id = pairing.get("pairing_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO vault_pairings (pairing_id, vault_id, account_id, kore_id, bank_bic, pairing_type, status, multi_sig_threshold, authorised_signers, paired_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (vault_id, account_id) DO UPDATE SET "
                    "pairing_type=EXCLUDED.pairing_type, status=EXCLUDED.status, multi_sig_threshold=EXCLUDED.multi_sig_threshold, "
                    "authorised_signers=EXCLUDED.authorised_signers, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data "
                    "RETURNING pairing_id",
                    (
                        pairing_id,
                        pairing["vault_id"],
                        pairing["account_id"],
                        pairing["kore_id"],
                        pairing["bank_bic"],
                        pairing.get("pairing_type", "NOSTRO"),
                        pairing.get("status", "ACTIVE"),
                        int(pairing.get("multi_sig_threshold", 1)),
                        json.dumps(pairing.get("authorised_signers", []), default=str),
                        pairing.get("paired_at", ts),
                        pairing.get("lick_signature", ""),
                        json.dumps(pairing.get("data", {}), default=str),
                    ),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        else:
            existing = next(
                (
                    p
                    for p in self._mem.vault_pairings.values()
                    if p.get("vault_id") == pairing["vault_id"]
                    and p.get("account_id") == pairing["account_id"]
                ),
                None,
            )
            if existing is not None:
                existing_id = existing["pairing_id"]
                # Mirror the PG ON CONFLICT DO UPDATE clause.  Immutable
                # identity fields (vault_id, account_id, kore_id, bank_bic,
                # paired_at) remain bound to the original row.
                _mutable_fields = (
                    "pairing_type",
                    "status",
                    "multi_sig_threshold",
                    "authorised_signers",
                    "lick_signature",
                    "data",
                )
                updated = dict(existing)
                for _field in _mutable_fields:
                    if _field in pairing:
                        updated[_field] = pairing[_field]
                updated["pairing_id"] = existing_id
                updated["paired_at"] = existing.get(
                    "paired_at", pairing.get("paired_at", ts)
                )
                self._mem.vault_pairings[existing_id] = updated
                return existing_id
            self._mem.vault_pairings[pairing_id] = {
                **pairing,
                "pairing_id": pairing_id,
                "paired_at": pairing.get("paired_at", ts),
            }
        return pairing_id

    def save_credit_line(self, credit_line: Dict[str, Any]) -> str:
        credit_line_id = credit_line.get("credit_line_id") or str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO credit_lines (credit_line_id, account_id, kore_id, bank_bic, counterparty_kore_id, counterparty_account_id, direction, limit_amount, currency, utilisation, status, activated_at, expires_at, lick_signature, data) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (credit_line_id) DO UPDATE SET "
                    "limit_amount=EXCLUDED.limit_amount, utilisation=EXCLUDED.utilisation, status=EXCLUDED.status, "
                    "expires_at=EXCLUDED.expires_at, lick_signature=EXCLUDED.lick_signature, data=EXCLUDED.data",
                    (
                        credit_line_id,
                        credit_line["account_id"],
                        credit_line["kore_id"],
                        credit_line["bank_bic"],
                        credit_line.get("counterparty_kore_id", ""),
                        credit_line.get("counterparty_account_id", ""),
                        credit_line.get("direction", "OUTBOUND"),
                        float(credit_line["limit_amount"]),
                        credit_line.get("currency", "USD"),
                        float(credit_line.get("utilisation", 0.0)),
                        credit_line.get("status", "ACTIVE"),
                        credit_line.get("activated_at", ts),
                        credit_line.get("expires_at", ""),
                        credit_line.get("lick_signature", ""),
                        json.dumps(credit_line.get("data", {}), default=str),
                    ),
                )
        else:
            self._mem.credit_lines[credit_line_id] = {
                "credit_line_id": credit_line_id,
                "activated_at": credit_line.get("activated_at", ts),
                **credit_line,
            }
        return credit_line_id

    def get_credit_lines(
        self, kore_id: str, account_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if self._pg_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s"]
                params: List[Any] = [kore_id]
                if account_id:
                    conditions.append("account_id = %s")
                    params.append(account_id)
                where = " AND ".join(conditions)
                cur.execute(
                    f"SELECT * FROM credit_lines WHERE {where} ORDER BY activated_at",
                    params,
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [
            cl
            for cl in self._mem.credit_lines.values()
            if cl.get("kore_id") == kore_id
            and (not account_id or cl.get("account_id") == account_id)
        ]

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
                        tracker_data.get("status") or "UNKNOWN",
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
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    amount REAL,
    currency TEXT DEFAULT 'ZAR',
    payment_type TEXT DEFAULT 'EFT',
    sync_status TEXT DEFAULT 'SYNCED',
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    rail TEXT,
    label TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    data TEXT
);
CREATE TABLE IF NOT EXISTS transaction_settlement_parties (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    uetr TEXT,
    sender_bic TEXT,
    sender_bank TEXT,
    sender_account TEXT,
    receiver_bic TEXT,
    receiver_bank TEXT,
    beneficiary_name TEXT,
    beneficiary_account TEXT,
    beneficiary_bic TEXT,
    beneficiary_bank TEXT,
    rail TEXT,
    amount NUMERIC(20, 2),
    currency TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS transaction_payment_references (
    kore_id TEXT PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    transaction_reference TEXT,
    end_to_end_id TEXT,
    payment_reference TEXT,
    reference_line TEXT,
    remittance_info TEXT,
    runbook_id TEXT,
    purpose_code TEXT,
    gfo_protocol TEXT,
    settlement TEXT,
    correlation_id TEXT,
    payment_key TEXT,
    label TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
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
    status TEXT DEFAULT 'UNKNOWN',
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
-- Self-heal: an existing crm_contacts may predate this schema (e.g. an early
-- M365-contacts shape with only id/name/company/email/phone/...), and
-- CREATE TABLE IF NOT EXISTS is a no-op on it. Without these idempotent ADD
-- COLUMNs the indexes below would raise 'column "<col>" does not exist' and
-- abort the entire CRM schema init (and every caller that constructs
-- KoreNetPGDatabase(database=DB_CRM), including the scaffold store). Each ADD
-- COLUMN IF NOT EXISTS is additive, nullable/defaulted, and loss-free.
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS contact_type TEXT NOT NULL DEFAULT 'INDIVIDUAL';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'ACTIVE';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS full_name TEXT NOT NULL DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS organization_name TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS email TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS phone TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS mobile TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS country TEXT DEFAULT 'ZA';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_bic TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_account TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_bank_name TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS primary_currency TEXT DEFAULT 'ZAR';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS kyc_status TEXT DEFAULT 'NOT_STARTED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS risk_rating TEXT DEFAULT 'UNRATED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS sanctions_status TEXT DEFAULT 'CLEAR';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS pep_status TEXT DEFAULT 'NOT_CHECKED';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS segment TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS tier TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS assigned_to TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_payments INTEGER DEFAULT 0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_payment_value_zar REAL DEFAULT 0.0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS total_settlements INTEGER DEFAULT 0;
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS created_by TEXT DEFAULT 'system';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS lick_signature TEXT DEFAULT '';
ALTER TABLE crm_contacts ADD COLUMN IF NOT EXISTS data JSONB;
ALTER TABLE crm_interactions ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_notes ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_relationships ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_beneficiary_links ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
ALTER TABLE crm_audit_trail ADD COLUMN IF NOT EXISTS tenant_id TEXT DEFAULT '';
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

_ENTITIES_SCHEMA = (
    _METADATA_TABLE
    + """
CREATE TABLE IF NOT EXISTS entity_profiles (
    kore_id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL DEFAULT 'INDIVIDUAL',
    full_name TEXT NOT NULL,
    organisation_name TEXT DEFAULT '',
    email TEXT DEFAULT '',
    country TEXT DEFAULT '',
    region TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    kyc_status TEXT NOT NULL DEFAULT 'VERIFIED',
    lick_signature TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    data JSONB
);
CREATE TABLE IF NOT EXISTS entity_accounts (
    account_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    account_number TEXT NOT NULL,
    account_holder TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'CURRENT',
    currency TEXT NOT NULL DEFAULT 'USD',
    country TEXT NOT NULL DEFAULT '',
    branch_code TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    routing_number TEXT DEFAULT '',
    swift_address TEXT DEFAULT '',
    capacity TEXT NOT NULL DEFAULT 'INDIVIDUAL',
    company_name TEXT DEFAULT '',
    rails JSONB,
    regulators JSONB,
    tier TEXT DEFAULT 'TIER_1',
    jurisdiction TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    opened_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (bank_bic, account_number)
);
CREATE TABLE IF NOT EXISTS internet_banking_profiles (
    profile_id TEXT PRIMARY KEY,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    profile_type TEXT NOT NULL DEFAULT 'PERSONAL',
    username TEXT NOT NULL,
    display_name TEXT NOT NULL,
    portal_url TEXT DEFAULT '',
    mfa_enrolled BOOLEAN DEFAULT TRUE,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TEXT NOT NULL,
    updated_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (bank_bic, username)
);
CREATE TABLE IF NOT EXISTS internet_banking_account_bindings (
    binding_id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'OWNER',
    bound_at TEXT NOT NULL,
    lick_signature TEXT DEFAULT '',
    UNIQUE (profile_id, account_id)
);
CREATE TABLE IF NOT EXISTS vault_pairings (
    pairing_id TEXT PRIMARY KEY,
    vault_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    pairing_type TEXT NOT NULL DEFAULT 'NOSTRO',
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    multi_sig_threshold INTEGER NOT NULL DEFAULT 1,
    authorised_signers JSONB,
    paired_at TEXT NOT NULL,
    lick_signature TEXT DEFAULT '',
    data JSONB,
    UNIQUE (vault_id, account_id)
);
CREATE TABLE IF NOT EXISTS credit_lines (
    credit_line_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    kore_id TEXT NOT NULL,
    bank_bic TEXT NOT NULL,
    counterparty_kore_id TEXT DEFAULT '',
    counterparty_account_id TEXT DEFAULT '',
    direction TEXT NOT NULL DEFAULT 'OUTBOUND',
    limit_amount DOUBLE PRECISION NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    utilisation DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    activated_at TEXT NOT NULL,
    expires_at TEXT DEFAULT '',
    lick_signature TEXT DEFAULT '',
    data JSONB
);
CREATE INDEX IF NOT EXISTS idx_entity_profiles_email ON entity_profiles(email);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_kore_id ON entity_accounts(kore_id);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_bank ON entity_accounts(bank_bic);
CREATE INDEX IF NOT EXISTS idx_entity_accounts_capacity ON entity_accounts(capacity);
CREATE INDEX IF NOT EXISTS idx_ib_profiles_kore_id ON internet_banking_profiles(kore_id);
CREATE INDEX IF NOT EXISTS idx_ib_profiles_bank ON internet_banking_profiles(bank_bic);
CREATE INDEX IF NOT EXISTS idx_ib_bindings_profile ON internet_banking_account_bindings(profile_id);
CREATE INDEX IF NOT EXISTS idx_ib_bindings_account ON internet_banking_account_bindings(account_id);
CREATE INDEX IF NOT EXISTS idx_vault_pairings_kore_id ON vault_pairings(kore_id);
CREATE INDEX IF NOT EXISTS idx_vault_pairings_account ON vault_pairings(account_id);
CREATE INDEX IF NOT EXISTS idx_credit_lines_account ON credit_lines(account_id);
CREATE INDEX IF NOT EXISTS idx_credit_lines_status ON credit_lines(status);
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
        "entities": DB_ENTITIES,
        "": DB_FABRIC,
    }
    db_name = db_map.get(module, module or DB_FABRIC)
    if db_name not in _db_instances:
        _db_instances[db_name] = KoreNetPGDatabase(database=db_name)
    return _db_instances[db_name]
>>>>>>> origin/main
