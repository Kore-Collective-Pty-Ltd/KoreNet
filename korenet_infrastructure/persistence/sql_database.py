"""
KoreNet Azure SQL Persistence Layer
KoreNetProd (Azure SQL) -- per-domain schemas in a single database.

Architecture:
- fabric schema: Shared ledger, audit trail, cross-module data
- persistence schema: Transactions, state history, bank slips
- onboarding schema: Bank onboarding records, checklists
- topology schema: Corridors, regional connectivity
- swift schema: SWIFT messages, gpi trackers, correspondent chains
- entities schema: KoreID entity profiles, bank accounts, internet
  banking profiles, vault pairings, credit lines.

Connection string from Azure Key Vault via KORENET_SQL_CONNECTION_STRING env var.

When no connection string is configured (local dev without Azure SQL), a volatile
no-SQL store is used automatically. SQLite is NOT used.
"""

# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG /
# PROCESSING / PENDING). truthNote: kwargs are inputs, not defaults;
# asserted outcomes carried no rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W20-BOOL -- schema-template sync-gate fabrications removed (mirrors
# sync_ledger_schema.py / W19-MICRO PG fix): sync_status DEFAULT 'SYNCED' ->
# 'UNVERIFIED', rail is_synced DEFAULT 1 -> 0, ledger_sync_status
# drift_score/unreconciled_count NOT NULL DEFAULT 0 -> nullable (NULL =
# never measured, fail-closed).
# ---------------------------------------------------------------------------

import json
import logging
import os
import re
import time
import uuid
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, Generator, List, Optional

logger = logging.getLogger("KoreNet.AzureSQL")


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


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _sql_schema_boot_skipped() -> bool:
    return _env_truthy("KORENET_SKIP_SQL_SCHEMA_ON_BOOT") or _env_truthy(
        "KORENET_SKIP_PG_SCHEMA_ON_BOOT"
    )


# Bounded connection-establishment behaviour. Without an explicit
# connect_timeout, libpq blocks indefinitely when the server-side connection
# accept path stalls (e.g. under a connection burst or Azure PostgreSQL gateway
# throttling). An indefinite hang during connect blocks application startup
# forever, so we fail fast and retry transient establishment failures with
# exponential backoff. All values are env-overridable for operational tuning.
_SQL_CONNECT_TIMEOUT_SECONDS = _env_int("KORENET_SQL_CONNECT_TIMEOUT", 15)
_SQL_CONNECT_MAX_ATTEMPTS = _env_int("KORENET_SQL_CONNECT_MAX_ATTEMPTS", 5)
_SQL_CONNECT_BACKOFF_BASE = _env_float("KORENET_SQL_CONNECT_BACKOFF_BASE", 0.5)
_SQL_CONNECT_BACKOFF_MAX = _env_float("KORENET_SQL_CONNECT_BACKOFF_MAX", 5.0)


def _bootstrap_sql_connection_env() -> str:
    """Resolve and normalize the configured Azure SQL connection string."""
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_sql_connection_string,
        resolve_sql_connection_string,
    )

    raw = resolve_sql_connection_string()
    if not raw:
        return ""
    normalized = normalize_sql_connection_string(raw)
    os.environ["KORENET_SQL_CONNECTION_STRING"] = normalized
    return normalized


# Connection string from Key Vault (KoreNetProd on Azure SQL when configured)
SQL_CONNECTION_STRING = _bootstrap_sql_connection_env()

# Per-module database names
DB_FABRIC = os.environ.get("KORENET_SCHEMA_FABRIC", "fabric")
DB_PERSISTENCE = os.environ.get("KORENET_SCHEMA_PERSISTENCE", "persistence")
DB_ONBOARDING = os.environ.get("KORENET_SCHEMA_ONBOARDING", "onboarding")
DB_TOPOLOGY = os.environ.get("KORENET_SCHEMA_TOPOLOGY", "topology")
DB_SWIFT = os.environ.get("KORENET_SCHEMA_SWIFT", "swift")


_SCHEMA_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")

# Columns the schema DDL intentionally declares NVARCHAR(MAX) — exempt from the
# drift-shrink pass that narrows ported MAX columns to NVARCHAR(255).
_MAX_COLUMN_ALLOWLIST = frozenset({
    "authorised_signers", "body", "data", "description", "details", "payload",
    "rails", "regulators", "remaining_issues", "remittance_info",
    "repaired_issues", "supported_rails",
})


def _parse_connection_string(conn_str: str) -> Dict[str, str]:
    """Parse a legacy key/value connection string for compatibility tests."""
    params: Dict[str, str] = {}
    if conn_str.startswith(("postgresql://", "postgres://")):
        return {"dsn": conn_str}
    for pair in conn_str.split(";"):
        key, separator, value = pair.strip().partition("=")
        if separator:
            params[key.strip().lower()] = value.strip()
    return params


def _is_production() -> bool:
    env = os.environ.get(
        "ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")
    ).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_store_allowed() -> bool:
    if os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes"):
        return True
    if _is_production():
        return False
    return not bool(SQL_CONNECTION_STRING)


def _sql_available() -> bool:
    """Check if pyodbc is available."""
    try:
        import pyodbc  # noqa: F401

        return True
    except ImportError:
        return False


# Per-module database names for new features
DB_MONITORING = os.environ.get("KORENET_SCHEMA_MONITORING", "monitoring")
DB_FX = os.environ.get("KORENET_SCHEMA_FX", "fx")
DB_AUTH = os.environ.get("KORENET_SCHEMA_AUTH", "auth")
DB_CRM = os.environ.get("KORENET_SCHEMA_CRM", "crm")
DB_ENTITIES = os.environ.get("KORENET_SCHEMA_ENTITIES", "entities")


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
        # Fleet LICK replay window: sig_hash -> first_seen epoch seconds.
        self.fleet_lick_replay: Dict[str, float] = {}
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
        # Published observability payloads consumed by the
        # omega*-intelligence metrics-API snapshot contract.
        self.domain_snapshots: Dict[str, Dict[str, Any]] = {}


_mem_stores: Dict[str, _InMemoryStore] = {}


def _get_mem_store(module: str) -> _InMemoryStore:
    if module not in _mem_stores:
        _mem_stores[module] = _InMemoryStore()
    return _mem_stores[module]


class KoreNetSqlDatabase:
    """
    Azure SQL persistence layer for KoreNet.

    Per-domain schemas inside KoreNetProd on Azure SQL.
    Requires pyodbc when a connection string is configured; raises RuntimeError
    (fail-closed) if the driver is missing in a configured environment.
    Falls back to a volatile no-SQL store only when NO connection string is
    provided (development without an Azure SQL instance). SQLite is NOT used.
    """

    SCHEMA_VERSION = 4

    def __init__(self, connection_string: str = "", database: str = "") -> None:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            normalize_sql_connection_string,
        )

        raw_cs = connection_string or SQL_CONNECTION_STRING or ""
        self._connection_string = (
            normalize_sql_connection_string(raw_cs) if raw_cs else ""
        )
        # ``database`` now selects the per-domain schema inside KoreNetProd.
        self._schema = database or DB_FABRIC
        if not _SCHEMA_IDENTIFIER.fullmatch(self._schema):
            raise ValueError("KoreNetSqlDatabase schema must be a valid SQL identifier")
        # Fail-closed: if a connection string is configured but pyodbc is
        # absent, refuse to fall back to volatile store in a configured environment.
        if self._connection_string and not _sql_available():
            raise RuntimeError(
                "KoreNetSqlDatabase: connection string is configured but pyodbc is not "
                "installed — refusing to fall back to volatile store in a configured "
                "environment (fail-closed). Install pyodbc to restore "
                "connectivity."
            )
        self._sql_available = _sql_available() and bool(self._connection_string)
        self._mem = _get_mem_store(database or "default")

        if self._sql_available:
            if not _sql_schema_boot_skipped():
                self._initialize_sql_schema()
            logger.info(
                "KoreNetSqlDatabase initialized (Azure SQL) -- schema=%s",
                self._schema,
            )
        else:
            if _is_production() and not _volatile_store_allowed():
                raise RuntimeError(
                    "KoreNetSqlDatabase: production requires KORENET_SQL_CONNECTION_STRING "
                    "(volatile in-memory store is dev-only). Set KORENET_DEV_VOLATILE=1 "
                    "only for explicit local development."
                )
            logger.info(
                "KoreNetSqlDatabase: no connection string configured -- using volatile dev store (no-SQL mode)",
            )

    @property
    def is_sql(self) -> bool:
        return self._sql_available

    @property
    def backend(self) -> str:
        return "sqlserver" if self._sql_available else "dev_volatile"

    @contextmanager
    def _connect(self) -> Generator[Any, None, None]:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            pyodbc_connect,
        )

        conn = None
        for attempt in range(1, _SQL_CONNECT_MAX_ATTEMPTS + 1):
            try:
                conn = pyodbc_connect(self._connection_string)
                break
            except Exception as exc:
                # Transient establishment failure (timeout / connection refused /
                # gateway throttling). Retry with exponential backoff; re-raise on
                # the final attempt to fail closed honestly.
                if attempt >= _SQL_CONNECT_MAX_ATTEMPTS:
                    logger.error(
                        "KoreNetSqlDatabase: SQL connect failed after %d attempts: %s",
                        _SQL_CONNECT_MAX_ATTEMPTS,
                        exc,
                    )
                    raise
                delay = min(
                    _SQL_CONNECT_BACKOFF_BASE * (2 ** (attempt - 1)),
                    _SQL_CONNECT_BACKOFF_MAX,
                )
                logger.warning(
                    "KoreNetSqlDatabase: SQL connect attempt %d/%d failed (%s); "
                    "retrying in %.1fs",
                    attempt,
                    _SQL_CONNECT_MAX_ATTEMPTS,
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

    _INDEX_TARGET_RE = re.compile(
        r"CREATE\s+(?:UNIQUE\s+)?(?:CLUSTERED\s+|NONCLUSTERED\s+)?INDEX\s+\S+\s+ON\s+"
        r"(?:\{s\}\.)?(?:\w+\.)?\[?(\w+)\]?\s*\(([^)]+)\)",
        re.IGNORECASE,
    )

    @classmethod
    def _index_target_columns(cls, schema_ddl: str) -> set:
        # (table, column) pairs the schema DDL creates indexes over. Only these
        # columns can trip error 1919, so drift-shrinking is scoped to them.
        targets = set()
        for match in cls._INDEX_TARGET_RE.finditer(schema_ddl):
            table = match.group(1).lower()
            for raw_col in match.group(2).split(","):
                col = raw_col.strip().strip("[]").split()[0] if raw_col.strip() else ""
                if col:
                    targets.add((table, col.lower()))
        return targets

    def _shrink_drifted_max_columns(self, schema_ddl: str) -> None:
        # Drift compat: pre-existing tables may carry NVARCHAR(MAX) where the
        # canonical DDL declares NVARCHAR(255) (PG-port artifact). MAX columns
        # cannot be index keys (error 1919). Scope the pass to the columns the
        # DDL actually indexes, and run it on its own autocommit connection so
        # progress survives a later deadlocked DDL retry. Never blocks init.
        targets = self._index_target_columns(schema_ddl)
        if not targets:
            return
        try:
            from korenet_infrastructure.persistence.sync_ledger_schema import (
                pyodbc_connect,
            )

            conn = pyodbc_connect(self._connection_string)
            conn.autocommit = True
            try:
                cur = conn.cursor()
                cur.execute("SET DEADLOCK_PRIORITY LOW")
                cur.execute(
                    """SELECT t.name, c.name, c.is_nullable
                       FROM sys.tables t
                       JOIN sys.columns c ON c.object_id = t.object_id
                       JOIN sys.types ty ON c.user_type_id = ty.user_type_id
                       WHERE SCHEMA_NAME(t.schema_id) = ? AND ty.name = 'nvarchar'
                         AND c.max_length = -1""",
                    (self._schema,),
                )
                for table_name, column_name, nullable in cur.fetchall():
                    if column_name.lower() in _MAX_COLUMN_ALLOWLIST:
                        continue
                    if (table_name.lower(), column_name.lower()) not in targets:
                        continue
                    null_clause = "NULL" if nullable else "NOT NULL"
                    try:
                        cur.execute(
                            f"ALTER TABLE {self._schema}.[{table_name}] "
                            f"ALTER COLUMN [{column_name}] NVARCHAR(255) {null_clause}"
                        )
                    except Exception as shrink_error:
                        logger.warning(
                            "sql_database: could not shrink %s.%s.%s to NVARCHAR(255): %s",
                            self._schema, table_name, column_name, shrink_error,
                        )
            finally:
                conn.close()
        except Exception as compat_error:
            logger.warning(
                "sql_database: MAX-column drift pass skipped for %s: %s",
                self._schema, compat_error,
            )

    def _initialize_sql_schema(self) -> None:
        schema = self._get_schema_for_database()
        if not schema:
            return
        self._shrink_drifted_max_columns(schema)
        with self._connect() as conn:
            cur = conn.cursor()
            # Single-flight across concurrent replicas / uvicorn workers: an
            # app lock serializes schema initialization so simultaneous boots
            # cannot deadlock on the schema locks CREATE TABLE briefly takes.
            # It is released automatically at transaction end; waiters then run
            # the idempotent guarded CREATE batch as a fast no-op.
            cur.execute("SET DEADLOCK_PRIORITY LOW")
            cur.execute(
                "EXEC sp_getapplock @Resource=N'korenet_schema_init', "
                "@LockMode=N'Exclusive', @LockOwner=N'Transaction', @LockTimeout=60000"
            )
            for stmt in schema.replace("{s}", self._schema).split(";"):
                stmt = stmt.strip()
                if stmt:
                    cur.execute(stmt)
            cur.execute(
                f"MERGE {self._schema}.metadata WITH (HOLDLOCK) AS t "
                "USING (SELECT ? AS [key], ? AS [value]) AS s ON t.[key] = s.[key] "
                "WHEN MATCHED THEN UPDATE SET [value] = s.[value] "
                "WHEN NOT MATCHED THEN INSERT ([key], [value]) VALUES (s.[key], s.[value]);",
                ("schema_version", str(self.SCHEMA_VERSION)),
            )

    def _get_schema_for_database(self) -> str:
        db = self._schema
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

    _TABLES = {
        "audit_trail",
        "ledger_records",
        "transactions",
        "transaction_settlement_parties",
        "transaction_payment_references",
        "state_history",
        "bank_slips",
        "dispatch_history",
        "bic_validations",
        "uetr_sync_ledger",
        "uv_sync_ledger",
        "rail_sync_ledger",
        "ledger_sync_status",
        "persistence_schema_migrations",
        "domain_snapshots",
        "bank_onboarding",
        "onboarding_checklists",
        "corridors",
        "swift_messages",
        "gpi_trackers",
        "monitoring_alerts",
        "monitoring_metrics",
        "fx_settlements",
        "fx_rate_cache",
        "auth_users",
        "auth_tokens",
        "auth_events",
        "fleet_lick_replay",
        "repair_scans",
        "repair_results",
        "crm_contacts",
        "crm_interactions",
        "crm_notes",
        "crm_relationships",
        "crm_beneficiary_links",
        "crm_audit_trail",
        "entity_profiles",
        "entity_accounts",
        "internet_banking_profiles",
        "internet_banking_account_bindings",
        "vault_pairings",
        "credit_lines",
        "metadata",
    }
    _TABLE_RE = re.compile(
        r"(?i)\b(FROM|INTO|UPDATE|JOIN|TABLE|REFERENCES|MERGE|EXISTS\s*\(SELECT\s+\d+\s+FROM)\s+("
        + "|".join(sorted(_TABLES, key=len, reverse=True))
        + r")\b"
    )
    _RESERVED_RE = re.compile(r"\b(timestamp|key|value)\b")

    def _tsql(self, sql: str, params: Any = ()):
        """Translate residual dialect and schema-qualify table names.

        The literals below are written in the historical dialect; this shim
        normalises them to T-SQL at the boundary (same role KoreDb.Sql plays
        in .NET): paramstyle, upserts, LIMIT->TOP, RETURNING->OUTPUT.
        """
        self._pending_select = None
        s = sql.replace("%s", "?")
        # Reserved-ish column names need brackets.
        s = self._RESERVED_RE.sub(lambda m: "[" + m.group(1) + "]", s)
        params = list(params) if params is not None else []

        # LIMIT n / LIMIT ?  ->  TOP (n) / TOP (?) ; param moves to the front.
        m = re.search(r"(?i)\bLIMIT\s+(\?|\d+)\s*;?\s*$", s)
        if m:
            s = s[: m.start()].rstrip()
            if m.group(1) == "?":
                s = re.sub(r"(?i)^\s*SELECT\b", "SELECT TOP (?) ", s, count=1)
                if params:
                    params = [params[-1]] + params[:-1]
            else:
                s = re.sub(
                    r"(?i)^\s*SELECT\b", "SELECT TOP (" + m.group(1) + ") ", s, count=1
                )

        # INSERT ... ON CONFLICT -> MERGE. RETURNING is hoisted off the tail
        # first so both DO NOTHING and DO UPDATE forms translate.
        returning = re.search(r"(?is)\bRETURNING\s+(\w+)\s*;?\s*$", s)
        s_stripped = s[: returning.start()].rstrip() if returning else s
        ins = re.search(
            r"(?is)INSERT\s+INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)"
            r"\s*ON\s+CONFLICT\s*\(([^)]+)\)\s*DO\s+(NOTHING|UPDATE\s+SET\s+(.*?))\s*$",
            s_stripped,
        )
        if ins:
            s = s_stripped
            table = ins.group(1)
            cols = [c.strip() for c in ins.group(2).split(",")]
            ncols = len(cols)
            keys = [k.strip() for k in ins.group(4).split(",")]
            action = ins.group(5)
            using = "SELECT " + ", ".join("? AS " + c for c in cols)
            on = " AND ".join("t." + k + " = s." + k for k in keys)
            parts = [
                "MERGE "
                + self._schema
                + "."
                + table
                + " WITH (HOLDLOCK) AS t USING ("
                + using
                + ") AS s",
                "ON " + on,
            ]
            upd = re.search(r"(?is)UPDATE\s+SET\s+(.*)$", action or "")
            if upd and not upd.group(1).strip().upper().startswith("NOTHING"):
                assigns = []
                for a in upd.group(1).split(","):
                    a = a.strip()
                    if not a:
                        continue
                    mm = re.match(r"(\w+)\s*=\s*EXCLUDED\.(\w+)", a)
                    if mm:
                        assigns.append(mm.group(1) + " = s." + mm.group(2))
                    else:
                        assigns.append(a)
                if assigns:
                    parts.append("WHEN MATCHED THEN UPDATE SET " + ", ".join(assigns))
            parts.append(
                "WHEN NOT MATCHED THEN INSERT ("
                + ", ".join(cols)
                + ") VALUES ("
                + ", ".join("s." + c for c in cols)
                + ")"
            )
            if returning and all(k in cols for k in keys):
                # Bare OUTPUT is rejected on tables with enabled triggers.
                # Post-MERGE SELECT by conflict keys is equivalent for
                # DO UPDATE; for DO NOTHING it must stay empty on conflict,
                # which _exec enforces via rowcount.
                key_params = tuple(params[cols.index(k)] for k in keys)
                self._pending_select = (
                    "SELECT "
                    + returning.group(1)
                    + " FROM "
                    + self._schema
                    + "."
                    + table
                    + " WHERE "
                    + " AND ".join(k + " = ?" for k in keys),
                    key_params,
                    (action or "").strip().upper().startswith("NOTHING"),
                )
            elif returning:
                parts.append("OUTPUT INSERTED." + returning.group(1))
            s = " ".join(parts) + ";"

        # Schema-qualify known table names.
        s = self._TABLE_RE.sub(
            lambda m: re.sub(
                r"(" + "|".join(sorted(self._TABLES, key=len, reverse=True)) + r")$",
                self._schema + r".\1",
                m.group(0),
                flags=re.I,
            ),
            s,
        )
        return s, tuple(params)

    def _exec(self, cur: Any, sql: str, params: Any = ()) -> Any:
        tsql, tparams = self._tsql(sql, params)
        cur.execute(tsql, tparams)
        post = self._pending_select
        if post:
            sel, sel_params, only_if_inserted = post
            if only_if_inserted and cur.rowcount == 0:
                cur.execute(sel + " AND 1 = 0", sel_params)
            else:
                cur.execute(sel, sel_params)
        return cur

    def save_audit(
        self, action: str, entity_id: str, details: str, module: str = ""
    ) -> str:
        audit_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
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
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
                        record.get("status", "NOT_POSTED"),
                    ),
                )
        else:
            if record_id not in self._mem.ledger_records:
                self._mem.ledger_records[record_id] = {"record_id": record_id, **record}
        return record_id

    def get_ledger_records(self, kore_id: str) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur, "SELECT * FROM transactions WHERE kore_id = %s", (kore_id,)
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.transactions.get(kore_id)

    def get_all_transactions(
        self, limit: int = 100, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if status:
                    self._exec(
                        cur,
                        "SELECT * FROM transactions WHERE status = %s ORDER BY updated_at DESC LIMIT %s",
                        (status, limit),
                    )
                else:
                    self._exec(
                        cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT * FROM state_history WHERE kore_id = %s ORDER BY timestamp",
                    (kore_id,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return self._mem.state_history.get(kore_id, [])

    def save_bank_slip(self, kore_id: str, slip_data: Dict[str, Any]) -> str:
        slip_id = slip_data.get("slip_id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT * FROM bank_slips WHERE kore_id = %s ORDER BY captured_at",
                    (kore_id,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return [s for s in self._mem.bank_slips.values() if s.get("kore_id") == kore_id]

    def save_dispatch(self, kore_id: str, dispatch_data: Dict[str, Any]) -> str:
        dispatch_id = dispatch_data.get("dispatch_id", str(uuid.uuid4()))
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(cur, "SELECT * FROM bank_onboarding WHERE bic = %s", (bic,))
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.onboarding.get(bic)

    def get_all_onboarding(self) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(cur, "SELECT * FROM bank_onboarding ORDER BY created_at")
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.onboarding.values())

    def save_corridor(self, corridor_id: str, corridor_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT * FROM corridors WHERE corridor_id = %s",
                    (corridor_id,),
                )
                row = cur.fetchone()
                if row:
                    columns = [desc[0] for desc in cur.description]
                    return dict(zip(columns, row))
                return None
        return self._mem.corridors.get(corridor_id)

    def get_all_corridors(self) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(cur, "SELECT * FROM corridors ORDER BY created_at")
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur, "SELECT * FROM entity_profiles WHERE kore_id = %s", (kore_id,)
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
                # Mirror the SQL upsert DO UPDATE clause: only the mutable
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
        if self._sql_available:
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
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
                # Mirror the SQL upsert DO UPDATE clause.  Immutable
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s", "bank_bic = %s"]
                params: List[Any] = [kore_id, bank_bic]
                if profile_type:
                    conditions.append("profile_type = %s")
                    params.append(profile_type)
                where = " AND ".join(conditions)
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
                # Mirror the SQL upsert DO UPDATE clause.  Immutable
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                conditions: List[str] = ["kore_id = %s"]
                params: List[Any] = [kore_id]
                if account_id:
                    conditions.append("account_id = %s")
                    params.append(account_id)
                where = " AND ".join(conditions)
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if kore_id:
                    self._exec(
                        cur,
                        "SELECT * FROM swift_messages WHERE kore_id = %s ORDER BY created_at",
                        (kore_id,),
                    )
                else:
                    self._exec(
                        cur,
                        "SELECT * FROM swift_messages ORDER BY created_at DESC LIMIT 100",
                    )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        msgs = list(self._mem.swift_messages.values())
        if kore_id:
            msgs = [m for m in msgs if m.get("kore_id") == kore_id]
        return msgs

    def save_gpi_tracker(self, tracker_id: str, tracker_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if uetr:
                    self._exec(
                        cur,
                        "SELECT * FROM gpi_trackers WHERE uetr = %s ORDER BY last_update",
                        (uetr,),
                    )
                else:
                    self._exec(
                        cur,
                        "SELECT * FROM gpi_trackers ORDER BY last_update DESC LIMIT 100",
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if status:
                    self._exec(
                        cur,
                        "SELECT * FROM monitoring_alerts WHERE status = %s ORDER BY triggered_at DESC LIMIT %s",
                        (status, limit),
                    )
                else:
                    self._exec(
                        cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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

    def get_monitoring_metrics(
        self, metric_type: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Read persisted monitoring rows, newest first, without inventing evidence."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        if not limit:
            return []
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                if metric_type is not None:
                    self._exec(
                        cur,
                        "SELECT * FROM monitoring_metrics WHERE metric_type = %s "
                        "ORDER BY recorded_at DESC, metric_id DESC LIMIT %s",
                        (metric_type, limit),
                    )
                else:
                    self._exec(
                        cur,
                        "SELECT * FROM monitoring_metrics "
                        "ORDER BY recorded_at DESC, metric_id DESC LIMIT %s",
                        (limit,),
                    )
                columns = [desc[0] for desc in cur.description]
                rows = [dict(zip(columns, row)) for row in cur.fetchall()]
            for row in rows:
                # Preserve the canonical raw data column for existing readers;
                # expose evidence directly only when the stored JSON has it.
                try:
                    data = json.loads(row.get("data") or "")
                except (TypeError, ValueError):
                    continue
                if isinstance(data, dict) and isinstance(data.get("evidence"), dict):
                    row["evidence"] = data["evidence"]
            return rows

        rows = [
            row
            for row in self._mem.monitoring_metrics
            if metric_type is None or row.get("metric_type") == metric_type
        ]
        rows.sort(
            key=lambda row: (row.get("recorded_at", ""), row.get("metric_id", "")),
            reverse=True,
        )
        return deepcopy(rows[:limit])

    # Feature 2: FX settlement persistence
    def save_fx_settlement(
        self, settlement_id: str, settlement_data: Dict[str, Any]
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(cur, "SELECT * FROM fx_rate_cache ORDER BY pair")
                columns = [desc[0] for desc in cur.description]
                return {row[0]: dict(zip(columns, row)) for row in cur.fetchall()}
        return dict(self._mem.fx_rate_cache)

    # Feature 2: Auth persistence
    def save_auth_user(self, user_id: str, user_data: Dict[str, Any]) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT * FROM auth_users ORDER BY created_at DESC LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.auth_users.values())[:limit]

    def consume_fleet_lick_sig(self, sig_hash: str, ttl_seconds: int = 600) -> bool:
        """Atomically record a fleet LICK signature hash as seen.

        Returns True when the signature is fresh (now consumed) and False
        when it was already recorded within the replay window — i.e. a
        replay of a previously accepted request. Rows older than
        ``ttl_seconds`` are pruned; the TTL must cover the full validity
        lifetime of a captured signature (the LICK timestamp skew window)
        so an expired entry can never validate again anyway.
        """
        cutoff = datetime.now(timezone.utc).timestamp() - ttl_seconds
        cutoff_iso = datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat()
        now_iso = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "DELETE FROM fleet_lick_replay WHERE first_seen < %s",
                    (cutoff_iso,),
                )
                try:
                    ins = self._exec(
                        cur,
                        "INSERT INTO fleet_lick_replay (sig_hash, first_seen) "
                        "SELECT %s, %s WHERE NOT EXISTS "
                        "(SELECT 1 FROM fleet_lick_replay WHERE sig_hash = %s)",
                        (sig_hash, now_iso, sig_hash),
                    )
                except Exception as exc:
                    # Concurrent first-use inserts can both pass the NOT EXISTS
                    # check before either transaction commits. The primary key
                    # then makes the loser raise SQLSTATE 23000 (SQL Server
                    # 2627/2601). That loser is a replay by definition: the
                    # signature hash is already present, so it must be consumed
                    # rather than surfaced as a store error (the auth layer
                    # intentionally fails open on store errors).
                    if exc.args and str(exc.args[0]) == "23000":
                        return False
                    raise
                return (ins.rowcount or 0) > 0
        mem = self._mem.fleet_lick_replay
        for key, seen in list(mem.items()):
            if seen < cutoff:
                del mem[key]
        if sig_hash in mem:
            return False
        mem[sig_hash] = datetime.now(timezone.utc).timestamp()
        return True

    def save_auth_token(self, token_id: str, token_data: Dict[str, Any]) -> str:
        """Persist a refresh-token record (auth_tokens table)."""
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "INSERT INTO auth_tokens (token_id, user_id, token_type, issued_at, expires_at, revoked) "
                    "VALUES (%s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (token_id) DO UPDATE SET revoked=EXCLUDED.revoked",
                    (
                        token_id,
                        token_data.get("user_id", ""),
                        token_data.get("token_type", "refresh"),
                        ts,
                        token_data.get("expires_at", ""),
                        bool(token_data.get("revoked", False)),
                    ),
                )
        else:
            self._mem.auth_tokens[token_id] = {
                "token_id": token_id,
                "issued_at": ts,
                **token_data,
            }
        return token_id

    def get_auth_tokens(self, limit: int = 10000) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT token_id, user_id, token_type, issued_at, expires_at, revoked "
                    "FROM auth_tokens LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        return list(self._mem.auth_tokens.values())[:limit]

    def revoke_auth_token(self, token_id: str) -> None:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "UPDATE auth_tokens SET revoked=1 WHERE token_id=%s",
                    (token_id,),
                )
        else:
            rec = self._mem.auth_tokens.get(token_id)
            if rec is not None:
                rec["revoked"] = True

    def save_auth_event(self, event_data: Dict[str, Any]) -> str:
        event_id = str(uuid.uuid4())
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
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
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT * FROM repair_results ORDER BY repaired_at DESC LIMIT %s",
                    (limit,),
                )
                columns = [desc[0] for desc in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
        results = list(self._mem.repair_results.values())
        results.sort(key=lambda x: x.get("repaired_at", ""), reverse=True)
        return results[:limit]

    # -----------------------------------------------------------------
    # Domain snapshots — published observability payloads consumed by the
    # omega*-intelligence metrics-API contract (GET /api/v1/<domain>/snapshot).
    # -----------------------------------------------------------------

    def save_domain_snapshot(
        self,
        domain: str,
        payload: Dict[str, Any],
        updated_by: str = "",
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "INSERT INTO domain_snapshots (domain, captured_at, updated_by, payload) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (domain) DO UPDATE SET "
                    "captured_at=EXCLUDED.captured_at, "
                    "updated_by=EXCLUDED.updated_by, "
                    "payload=EXCLUDED.payload",
                    (domain, ts, updated_by, json.dumps(payload, default=str)),
                )
        else:
            self._mem.domain_snapshots[domain] = {
                "domain": domain,
                "captured_at": ts,
                "updated_by": updated_by,
                "payload": payload,
            }
        return domain

    def get_domain_snapshot(self, domain: str) -> Optional[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT domain, captured_at, updated_by, payload "
                    "FROM domain_snapshots WHERE domain = %s",
                    (domain,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                payload = row[3]
                if isinstance(payload, str):
                    payload = json.loads(payload)
                return {
                    "domain": row[0],
                    "captured_at": row[1],
                    "updated_by": row[2],
                    "payload": payload,
                }
        return self._mem.domain_snapshots.get(domain)

    def list_domain_snapshots(self) -> List[Dict[str, Any]]:
        if self._sql_available:
            with self._connect() as conn:
                cur = conn.cursor()
                self._exec(
                    cur,
                    "SELECT domain, captured_at, updated_by "
                    "FROM domain_snapshots ORDER BY domain",
                )
                return [
                    {"domain": r[0], "captured_at": r[1], "updated_by": r[2]}
                    for r in cur.fetchall()
                ]
        return [
            {
                "domain": r["domain"],
                "captured_at": r["captured_at"],
                "updated_by": r["updated_by"],
            }
            for r in sorted(
                self._mem.domain_snapshots.values(), key=lambda r: r["domain"]
            )
        ]

    def get_statistics(self) -> Dict[str, Any]:
        if self._sql_available:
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
                        self._exec(cur, f"SELECT COUNT(*) FROM {table}")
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
IF OBJECT_ID(N'{s}.metadata', N'U') IS NULL CREATE TABLE {s}.metadata (
    [key] NVARCHAR(255) PRIMARY KEY,
    [value] NVARCHAR(MAX) NOT NULL
);
"""

_FABRIC_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.audit_trail', N'U') IS NULL CREATE TABLE {s}.audit_trail (
    id NVARCHAR(255) PRIMARY KEY,
    action NVARCHAR(255) NOT NULL,
    entity_id NVARCHAR(255) NOT NULL,
    details NVARCHAR(MAX),
    module NVARCHAR(255),
    [timestamp] NVARCHAR(255) NOT NULL
);
IF OBJECT_ID(N'{s}.ledger_records', N'U') IS NULL CREATE TABLE {s}.ledger_records (
    record_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    uetr NVARCHAR(255),
    entry_type NVARCHAR(255),
    amount FLOAT,
    currency NVARCHAR(255) DEFAULT 'ZAR',
    account NVARCHAR(255),
    posted_at NVARCHAR(255),
    ledger_name NVARCHAR(255),
    status NVARCHAR(255) DEFAULT 'NOT_POSTED'
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_kore_id' AND object_id = OBJECT_ID(N'{s}.ledger_records')) CREATE INDEX idx_ledger_kore_id ON {s}.ledger_records (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_audit_entity' AND object_id = OBJECT_ID(N'{s}.audit_trail')) CREATE INDEX idx_audit_entity ON {s}.audit_trail (entity_id);
"""
)

_PERSISTENCE_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.transactions', N'U') IS NULL CREATE TABLE {s}.transactions (
    kore_id NVARCHAR(255) PRIMARY KEY,
    uetr NVARCHAR(255),
    status NVARCHAR(255) NOT NULL DEFAULT 'CREATED',
    core_status NVARCHAR(255),
    kore_status NVARCHAR(255),
    sender_bic NVARCHAR(255),
    sender_bank NVARCHAR(255),
    sender_account NVARCHAR(255),
    receiver_bic NVARCHAR(255),
    receiver_bank NVARCHAR(255),
    beneficiary_name NVARCHAR(255),
    beneficiary_account NVARCHAR(255),
    beneficiary_bic NVARCHAR(255),
    beneficiary_bank NVARCHAR(255),
    amount FLOAT,
    currency NVARCHAR(255) DEFAULT 'ZAR',
    payment_type NVARCHAR(255) DEFAULT 'EFT',
    sync_status NVARCHAR(255) DEFAULT 'UNVERIFIED',
    transaction_reference NVARCHAR(255),
    end_to_end_id NVARCHAR(255),
    payment_reference NVARCHAR(255),
    reference_line NVARCHAR(255),
    remittance_info NVARCHAR(MAX),
    runbook_id NVARCHAR(255),
    purpose_code NVARCHAR(255),
    gfo_protocol NVARCHAR(255),
    settlement NVARCHAR(255),
    correlation_id NVARCHAR(255),
    payment_key NVARCHAR(255),
    rail NVARCHAR(255),
    label NVARCHAR(255),
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.transaction_settlement_parties', N'U') IS NULL CREATE TABLE {s}.transaction_settlement_parties (
    kore_id NVARCHAR(255) PRIMARY KEY REFERENCES {s}.transactions (kore_id) ON DELETE CASCADE,
    uetr NVARCHAR(255),
    sender_bic NVARCHAR(255),
    sender_bank NVARCHAR(255),
    sender_account NVARCHAR(255),
    receiver_bic NVARCHAR(255),
    receiver_bank NVARCHAR(255),
    beneficiary_name NVARCHAR(255),
    beneficiary_account NVARCHAR(255),
    beneficiary_bic NVARCHAR(255),
    beneficiary_bank NVARCHAR(255),
    rail NVARCHAR(255),
    amount DECIMAL(20, 2),
    currency NVARCHAR(255),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{s}.transaction_payment_references', N'U') IS NULL CREATE TABLE {s}.transaction_payment_references (
    kore_id NVARCHAR(255) PRIMARY KEY REFERENCES {s}.transactions (kore_id) ON DELETE CASCADE,
    transaction_reference NVARCHAR(255),
    end_to_end_id NVARCHAR(255),
    payment_reference NVARCHAR(255),
    reference_line NVARCHAR(255),
    remittance_info NVARCHAR(MAX),
    runbook_id NVARCHAR(255),
    purpose_code NVARCHAR(255),
    gfo_protocol NVARCHAR(255),
    settlement NVARCHAR(255),
    correlation_id NVARCHAR(255),
    payment_key NVARCHAR(255),
    label NVARCHAR(255),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{s}.state_history', N'U') IS NULL CREATE TABLE {s}.state_history (
    id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    [state] NVARCHAR(255) NOT NULL,
    [timestamp] NVARCHAR(255) NOT NULL,
    details NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.bank_slips', N'U') IS NULL CREATE TABLE {s}.bank_slips (
    slip_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    uetr NVARCHAR(255),
    slip_type NVARCHAR(255) DEFAULT 'EFT_CONFIRMATION',
    captured_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.dispatch_history', N'U') IS NULL CREATE TABLE {s}.dispatch_history (
    dispatch_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    rail_type NVARCHAR(255),
    bank_connector NVARCHAR(255),
    dispatched_at NVARCHAR(255) NOT NULL,
    status NVARCHAR(255) DEFAULT 'DISPATCHED',
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.bic_validations', N'U') IS NULL CREATE TABLE {s}.bic_validations (
    id NVARCHAR(255) PRIMARY KEY,
    bic NVARCHAR(255) NOT NULL,
    is_valid BIT,
    reason NVARCHAR(255),
    validated_at NVARCHAR(255) NOT NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_status' AND object_id = OBJECT_ID(N'{s}.transactions')) CREATE INDEX idx_txn_status ON {s}.transactions (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_uetr' AND object_id = OBJECT_ID(N'{s}.transactions')) CREATE INDEX idx_txn_uetr ON {s}.transactions (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_core_kore_status' AND object_id = OBJECT_ID(N'{s}.transactions')) CREATE INDEX idx_txn_core_kore_status ON {s}.transactions (core_status, kore_status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_state_kore_id' AND object_id = OBJECT_ID(N'{s}.state_history')) CREATE INDEX idx_state_kore_id ON {s}.state_history (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_slip_kore_id' AND object_id = OBJECT_ID(N'{s}.bank_slips')) CREATE INDEX idx_slip_kore_id ON {s}.bank_slips (kore_id);

IF OBJECT_ID(N'{s}.uetr_sync_ledger', N'U') IS NULL CREATE TABLE {s}.uetr_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(255) NOT NULL,
    uetr NVARCHAR(255),
    sync_status NVARCHAR(255) NOT NULL DEFAULT 'UNVERIFIED',
    correlation_id NVARCHAR(255),
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{s}.uv_sync_ledger', N'U') IS NULL CREATE TABLE {s}.uv_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(255) NOT NULL,
    uetr NVARCHAR(255),
    current_state NVARCHAR(255) NOT NULL DEFAULT 'PENDING',
    transition_count INT NOT NULL DEFAULT 0,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{s}.rail_sync_ledger', N'U') IS NULL CREATE TABLE {s}.rail_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(255) NOT NULL,
    rail_name NVARCHAR(255) NOT NULL,
    is_synced BIT NOT NULL DEFAULT 0,
    last_ack_at DATETIMEOFFSET,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    UNIQUE (service_name, rail_name)
);
IF OBJECT_ID(N'{s}.ledger_sync_status', N'U') IS NULL CREATE TABLE {s}.ledger_sync_status (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(255) NOT NULL,
    drift_score DECIMAL(10, 6),
    unreconciled_count INT,
    last_reconciled_at DATETIMEOFFSET,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF OBJECT_ID(N'{s}.persistence_schema_migrations', N'U') IS NULL CREATE TABLE {s}.persistence_schema_migrations (
    migration_id NVARCHAR(255) PRIMARY KEY,
    applied_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    description NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uetr_sync_service' AND object_id = OBJECT_ID(N'{s}.uetr_sync_ledger')) CREATE INDEX idx_uetr_sync_service ON {s}.uetr_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uetr_sync_service_status' AND object_id = OBJECT_ID(N'{s}.uetr_sync_ledger')) CREATE INDEX idx_uetr_sync_service_status ON {s}.uetr_sync_ledger (service_name, sync_status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uv_sync_service' AND object_id = OBJECT_ID(N'{s}.uv_sync_ledger')) CREATE INDEX idx_uv_sync_service ON {s}.uv_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_rail_sync_service' AND object_id = OBJECT_ID(N'{s}.rail_sync_ledger')) CREATE INDEX idx_rail_sync_service ON {s}.rail_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_sync_service_updated' AND object_id = OBJECT_ID(N'{s}.ledger_sync_status')) CREATE INDEX idx_ledger_sync_service_updated ON {s}.ledger_sync_status (service_name, updated_at DESC);
IF OBJECT_ID(N'{s}.domain_snapshots', N'U') IS NULL CREATE TABLE {s}.domain_snapshots (
    domain NVARCHAR(255) PRIMARY KEY,
    captured_at NVARCHAR(255) NOT NULL,
    updated_by NVARCHAR(255),
    payload NVARCHAR(MAX)
);
"""
)

_ONBOARDING_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.bank_onboarding', N'U') IS NULL CREATE TABLE {s}.bank_onboarding (
    bic NVARCHAR(255) PRIMARY KEY,
    bank_name NVARCHAR(255),
    country NVARCHAR(255) DEFAULT 'ZA',
    phase NVARCHAR(255) DEFAULT 'ASSESSMENT',
    status NVARCHAR(255) DEFAULT 'PENDING',
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.onboarding_checklists', N'U') IS NULL CREATE TABLE {s}.onboarding_checklists (
    id NVARCHAR(255) PRIMARY KEY,
    bic NVARCHAR(255) NOT NULL,
    item NVARCHAR(255) NOT NULL,
    completed BIT DEFAULT 0,
    completed_at NVARCHAR(255),
    FOREIGN KEY (bic) REFERENCES {s}.bank_onboarding(bic)
);
"""
)

_TOPOLOGY_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.corridors', N'U') IS NULL CREATE TABLE {s}.corridors (
    corridor_id NVARCHAR(255) PRIMARY KEY,
    source_country NVARCHAR(255) NOT NULL,
    destination_country NVARCHAR(255) NOT NULL,
    corridor_type NVARCHAR(255) DEFAULT 'bilateral',
    status NVARCHAR(255) DEFAULT 'ACTIVE',
    supported_rails NVARCHAR(MAX),
    created_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_corridor_countries' AND object_id = OBJECT_ID(N'{s}.corridors')) CREATE INDEX idx_corridor_countries ON {s}.corridors (source_country, destination_country);
"""
)

_SWIFT_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.swift_messages', N'U') IS NULL CREATE TABLE {s}.swift_messages (
    message_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255),
    uetr NVARCHAR(255),
    message_type NVARCHAR(255) DEFAULT 'MT103',
    sender_bic NVARCHAR(255),
    receiver_bic NVARCHAR(255),
    status NVARCHAR(255) DEFAULT 'CREATED',
    created_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.gpi_trackers', N'U') IS NULL CREATE TABLE {s}.gpi_trackers (
    tracker_id NVARCHAR(255) PRIMARY KEY,
    uetr NVARCHAR(255),
    kore_id NVARCHAR(255),
    status NVARCHAR(255) DEFAULT 'UNKNOWN',
    last_update NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_swift_kore_id' AND object_id = OBJECT_ID(N'{s}.swift_messages')) CREATE INDEX idx_swift_kore_id ON {s}.swift_messages (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_swift_uetr' AND object_id = OBJECT_ID(N'{s}.swift_messages')) CREATE INDEX idx_swift_uetr ON {s}.swift_messages (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_gpi_uetr' AND object_id = OBJECT_ID(N'{s}.gpi_trackers')) CREATE INDEX idx_gpi_uetr ON {s}.gpi_trackers (uetr);
"""
)

_MONITORING_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.monitoring_alerts', N'U') IS NULL CREATE TABLE {s}.monitoring_alerts (
    alert_id NVARCHAR(255) PRIMARY KEY,
    rule_name NVARCHAR(255),
    severity NVARCHAR(255) DEFAULT 'WARNING',
    status NVARCHAR(255) DEFAULT 'OPEN',
    metric_value FLOAT,
    threshold FLOAT,
    triggered_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.monitoring_metrics', N'U') IS NULL CREATE TABLE {s}.monitoring_metrics (
    metric_id NVARCHAR(255) PRIMARY KEY,
    metric_type NVARCHAR(255),
    [value] FLOAT,
    recorded_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_alert_status' AND object_id = OBJECT_ID(N'{s}.monitoring_alerts')) CREATE INDEX idx_alert_status ON {s}.monitoring_alerts (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_alert_severity' AND object_id = OBJECT_ID(N'{s}.monitoring_alerts')) CREATE INDEX idx_alert_severity ON {s}.monitoring_alerts (severity);
"""
)

_FX_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.fx_settlements', N'U') IS NULL CREATE TABLE {s}.fx_settlements (
    settlement_id NVARCHAR(255) PRIMARY KEY,
    source_currency NVARCHAR(255),
    target_currency NVARCHAR(255),
    source_amount FLOAT,
    target_amount FLOAT,
    fx_rate FLOAT,
    corridor_type NVARCHAR(255),
    fee_bps INT DEFAULT 0,
    settled_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.fx_rate_cache', N'U') IS NULL CREATE TABLE {s}.fx_rate_cache (
    pair NVARCHAR(255) PRIMARY KEY,
    rate FLOAT,
    source NVARCHAR(255) DEFAULT 'INTERNAL',
    cached_at NVARCHAR(255) NOT NULL,
    expires_at NVARCHAR(255)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_fx_corridor' AND object_id = OBJECT_ID(N'{s}.fx_settlements')) CREATE INDEX idx_fx_corridor ON {s}.fx_settlements (corridor_type);
"""
)

_AUTH_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.auth_users', N'U') IS NULL CREATE TABLE {s}.auth_users (
    user_id NVARCHAR(255) PRIMARY KEY,
    username NVARCHAR(255) UNIQUE,
    role NVARCHAR(255) DEFAULT 'VIEWER',
    is_active BIT DEFAULT 1,
    created_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.auth_tokens', N'U') IS NULL CREATE TABLE {s}.auth_tokens (
    token_id NVARCHAR(255) PRIMARY KEY,
    user_id NVARCHAR(255) NOT NULL,
    token_type NVARCHAR(255) DEFAULT 'access',
    issued_at NVARCHAR(255) NOT NULL,
    expires_at NVARCHAR(255),
    revoked BIT DEFAULT 0
);
IF OBJECT_ID(N'{s}.auth_events', N'U') IS NULL CREATE TABLE {s}.auth_events (
    event_id NVARCHAR(255) PRIMARY KEY,
    event_type NVARCHAR(255),
    user_id NVARCHAR(255),
    username NVARCHAR(255),
    [timestamp] NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.fleet_lick_replay', N'U') IS NULL CREATE TABLE {s}.fleet_lick_replay (
    sig_hash NVARCHAR(255) PRIMARY KEY,
    first_seen NVARCHAR(255) NOT NULL
);
IF OBJECT_ID(N'{s}.repair_scans', N'U') IS NULL CREATE TABLE {s}.repair_scans (
    scan_id NVARCHAR(255) PRIMARY KEY,
    total_scanned INT DEFAULT 0,
    needs_repair INT DEFAULT 0,
    clean INT DEFAULT 0,
    scanned_at NVARCHAR(255) NOT NULL
);
IF OBJECT_ID(N'{s}.repair_results', N'U') IS NULL CREATE TABLE {s}.repair_results (
    kore_id NVARCHAR(255) PRIMARY KEY,
    status NVARCHAR(255),
    repaired_issues NVARCHAR(MAX),
    remaining_issues NVARCHAR(MAX),
    repaired_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_auth_username' AND object_id = OBJECT_ID(N'{s}.auth_users')) CREATE INDEX idx_auth_username ON {s}.auth_users (username);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_auth_events_user' AND object_id = OBJECT_ID(N'{s}.auth_events')) CREATE INDEX idx_auth_events_user ON {s}.auth_events (user_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_repair_status' AND object_id = OBJECT_ID(N'{s}.repair_results')) CREATE INDEX idx_repair_status ON {s}.repair_results (status);
"""
)

_CRM_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.crm_contacts', N'U') IS NULL CREATE TABLE {s}.crm_contacts (
    contact_id NVARCHAR(255) PRIMARY KEY,
    contact_type NVARCHAR(255) NOT NULL DEFAULT 'INDIVIDUAL',
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    full_name NVARCHAR(255) NOT NULL,
    organization_name NVARCHAR(255) DEFAULT '',
    email NVARCHAR(255) DEFAULT '',
    phone NVARCHAR(255) DEFAULT '',
    mobile NVARCHAR(255) DEFAULT '',
    country NVARCHAR(255) DEFAULT 'ZA',
    primary_bic NVARCHAR(255) DEFAULT '',
    primary_account NVARCHAR(255) DEFAULT '',
    primary_bank_name NVARCHAR(255) DEFAULT '',
    primary_currency NVARCHAR(255) DEFAULT 'ZAR',
    kyc_status NVARCHAR(255) DEFAULT 'NOT_STARTED',
    risk_rating NVARCHAR(255) DEFAULT 'UNRATED',
    sanctions_status NVARCHAR(255) DEFAULT 'CLEAR',
    pep_status NVARCHAR(255) DEFAULT 'NOT_CHECKED',
    segment NVARCHAR(255) DEFAULT '',
    tier NVARCHAR(255) DEFAULT '',
    tenant_id NVARCHAR(255) DEFAULT '',
    assigned_to NVARCHAR(255) DEFAULT '',
    total_payments INT DEFAULT 0,
    total_payment_value_zar FLOAT DEFAULT 0.0,
    total_settlements INT DEFAULT 0,
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) DEFAULT '',
    created_by NVARCHAR(255) DEFAULT 'system',
    lick_signature NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.crm_interactions', N'U') IS NULL CREATE TABLE {s}.crm_interactions (
    interaction_id NVARCHAR(255) PRIMARY KEY,
    contact_id NVARCHAR(255) NOT NULL,
    interaction_type NVARCHAR(255) NOT NULL DEFAULT 'NOTE',
    subject NVARCHAR(255) DEFAULT '',
    description NVARCHAR(MAX) DEFAULT '',
    outcome NVARCHAR(255) DEFAULT '',
    reference_id NVARCHAR(255) DEFAULT '',
    reference_type NVARCHAR(255) DEFAULT '',
    performed_by NVARCHAR(255) DEFAULT 'system',
    tenant_id NVARCHAR(255) DEFAULT '',
    created_at NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.crm_notes', N'U') IS NULL CREATE TABLE {s}.crm_notes (
    note_id NVARCHAR(255) PRIMARY KEY,
    contact_id NVARCHAR(255) NOT NULL,
    title NVARCHAR(255) DEFAULT '',
    body NVARCHAR(MAX) DEFAULT '',
    author NVARCHAR(255) DEFAULT 'system',
    pinned BIT DEFAULT 0,
    tenant_id NVARCHAR(255) DEFAULT '',
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) DEFAULT ''
);
IF OBJECT_ID(N'{s}.crm_relationships', N'U') IS NULL CREATE TABLE {s}.crm_relationships (
    relationship_id NVARCHAR(255) PRIMARY KEY,
    source_contact_id NVARCHAR(255) NOT NULL,
    target_contact_id NVARCHAR(255) NOT NULL,
    relationship_type NVARCHAR(255) NOT NULL DEFAULT 'PARTNER',
    description NVARCHAR(MAX) DEFAULT '',
    effective_from NVARCHAR(255) DEFAULT '',
    effective_to NVARCHAR(255) DEFAULT '',
    tenant_id NVARCHAR(255) DEFAULT '',
    created_at NVARCHAR(255) NOT NULL
);
IF OBJECT_ID(N'{s}.crm_beneficiary_links', N'U') IS NULL CREATE TABLE {s}.crm_beneficiary_links (
    link_id NVARCHAR(255) PRIMARY KEY,
    contact_id NVARCHAR(255) NOT NULL,
    beneficiary_id NVARCHAR(255) NOT NULL,
    is_primary BIT DEFAULT 0,
    linked_at NVARCHAR(255) NOT NULL,
    linked_by NVARCHAR(255) DEFAULT 'system',
    tenant_id NVARCHAR(255) DEFAULT ''
);
IF OBJECT_ID(N'{s}.crm_audit_trail', N'U') IS NULL CREATE TABLE {s}.crm_audit_trail (
    audit_id NVARCHAR(255) PRIMARY KEY,
    entity_type NVARCHAR(255) NOT NULL,
    entity_id NVARCHAR(255) NOT NULL,
    action NVARCHAR(255) NOT NULL,
    actor NVARCHAR(255) DEFAULT 'system',
    tenant_id NVARCHAR(255) DEFAULT '',
    lick_signature NVARCHAR(255) DEFAULT '',
    [timestamp] NVARCHAR(255) NOT NULL,
    data NVARCHAR(MAX)
);
-- Self-heal: an existing crm_contacts may predate this schema (e.g. an early
-- M365-contacts shape with only id/name/company/email/phone/...), and
-- CREATE TABLE IF NOT EXISTS is a no-op on it. Without these idempotent ADD
-- COLUMNs the indexes below would raise 'column "<col>" does not exist' and
-- abort the entire CRM schema init (and every caller that constructs
-- KoreNetSqlDatabase(database=DB_CRM), including the scaffold store). Each ADD
-- COLUMN IF NOT EXISTS is additive, nullable/defaulted, and loss-free.
IF COL_LENGTH(N'{s}.crm_contacts', N'contact_type') IS NULL ALTER TABLE {s}.crm_contacts ADD contact_type NVARCHAR(255) NOT NULL DEFAULT 'INDIVIDUAL';
IF COL_LENGTH(N'{s}.crm_contacts', N'status') IS NULL ALTER TABLE {s}.crm_contacts ADD status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE';
IF COL_LENGTH(N'{s}.crm_contacts', N'full_name') IS NULL ALTER TABLE {s}.crm_contacts ADD full_name NVARCHAR(255) NOT NULL DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'organization_name') IS NULL ALTER TABLE {s}.crm_contacts ADD organization_name NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'email') IS NULL ALTER TABLE {s}.crm_contacts ADD email NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'phone') IS NULL ALTER TABLE {s}.crm_contacts ADD phone NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'mobile') IS NULL ALTER TABLE {s}.crm_contacts ADD mobile NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'country') IS NULL ALTER TABLE {s}.crm_contacts ADD country NVARCHAR(255) DEFAULT 'ZA';
IF COL_LENGTH(N'{s}.crm_contacts', N'primary_bic') IS NULL ALTER TABLE {s}.crm_contacts ADD primary_bic NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'primary_account') IS NULL ALTER TABLE {s}.crm_contacts ADD primary_account NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'primary_bank_name') IS NULL ALTER TABLE {s}.crm_contacts ADD primary_bank_name NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'primary_currency') IS NULL ALTER TABLE {s}.crm_contacts ADD primary_currency NVARCHAR(255) DEFAULT 'ZAR';
IF COL_LENGTH(N'{s}.crm_contacts', N'kyc_status') IS NULL ALTER TABLE {s}.crm_contacts ADD kyc_status NVARCHAR(255) DEFAULT 'NOT_STARTED';
IF COL_LENGTH(N'{s}.crm_contacts', N'risk_rating') IS NULL ALTER TABLE {s}.crm_contacts ADD risk_rating NVARCHAR(255) DEFAULT 'UNRATED';
IF COL_LENGTH(N'{s}.crm_contacts', N'sanctions_status') IS NULL ALTER TABLE {s}.crm_contacts ADD sanctions_status NVARCHAR(255) DEFAULT 'CLEAR';
IF COL_LENGTH(N'{s}.crm_contacts', N'pep_status') IS NULL ALTER TABLE {s}.crm_contacts ADD pep_status NVARCHAR(255) DEFAULT 'NOT_CHECKED';
IF COL_LENGTH(N'{s}.crm_contacts', N'segment') IS NULL ALTER TABLE {s}.crm_contacts ADD segment NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'tier') IS NULL ALTER TABLE {s}.crm_contacts ADD tier NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'tenant_id') IS NULL ALTER TABLE {s}.crm_contacts ADD tenant_id NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'assigned_to') IS NULL ALTER TABLE {s}.crm_contacts ADD assigned_to NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'total_payments') IS NULL ALTER TABLE {s}.crm_contacts ADD total_payments INT DEFAULT 0;
IF COL_LENGTH(N'{s}.crm_contacts', N'total_payment_value_zar') IS NULL ALTER TABLE {s}.crm_contacts ADD total_payment_value_zar FLOAT DEFAULT 0.0;
IF COL_LENGTH(N'{s}.crm_contacts', N'total_settlements') IS NULL ALTER TABLE {s}.crm_contacts ADD total_settlements INT DEFAULT 0;
IF COL_LENGTH(N'{s}.crm_contacts', N'created_by') IS NULL ALTER TABLE {s}.crm_contacts ADD created_by NVARCHAR(255) DEFAULT 'system';
IF COL_LENGTH(N'{s}.crm_contacts', N'lick_signature') IS NULL ALTER TABLE {s}.crm_contacts ADD lick_signature NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_contacts', N'data') IS NULL ALTER TABLE {s}.crm_contacts ADD data NVARCHAR(MAX);
IF COL_LENGTH(N'{s}.crm_interactions', N'tenant_id') IS NULL ALTER TABLE {s}.crm_interactions ADD tenant_id NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_notes', N'tenant_id') IS NULL ALTER TABLE {s}.crm_notes ADD tenant_id NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_relationships', N'tenant_id') IS NULL ALTER TABLE {s}.crm_relationships ADD tenant_id NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_beneficiary_links', N'tenant_id') IS NULL ALTER TABLE {s}.crm_beneficiary_links ADD tenant_id NVARCHAR(255) DEFAULT '';
IF COL_LENGTH(N'{s}.crm_audit_trail', N'tenant_id') IS NULL ALTER TABLE {s}.crm_audit_trail ADD tenant_id NVARCHAR(255) DEFAULT '';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_tenant' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_tenant ON {s}.crm_contacts (tenant_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_email' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_email ON {s}.crm_contacts (email);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_bic' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_bic ON {s}.crm_contacts (primary_bic);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_kyc' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_kyc ON {s}.crm_contacts (kyc_status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_risk' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_risk ON {s}.crm_contacts (risk_rating);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_contacts_status' AND object_id = OBJECT_ID(N'{s}.crm_contacts')) CREATE INDEX idx_crm_contacts_status ON {s}.crm_contacts (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_interactions_contact' AND object_id = OBJECT_ID(N'{s}.crm_interactions')) CREATE INDEX idx_crm_interactions_contact ON {s}.crm_interactions (contact_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_interactions_type' AND object_id = OBJECT_ID(N'{s}.crm_interactions')) CREATE INDEX idx_crm_interactions_type ON {s}.crm_interactions (interaction_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_notes_contact' AND object_id = OBJECT_ID(N'{s}.crm_notes')) CREATE INDEX idx_crm_notes_contact ON {s}.crm_notes (contact_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_relationships_source' AND object_id = OBJECT_ID(N'{s}.crm_relationships')) CREATE INDEX idx_crm_relationships_source ON {s}.crm_relationships (source_contact_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_relationships_target' AND object_id = OBJECT_ID(N'{s}.crm_relationships')) CREATE INDEX idx_crm_relationships_target ON {s}.crm_relationships (target_contact_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_benlinks_contact' AND object_id = OBJECT_ID(N'{s}.crm_beneficiary_links')) CREATE INDEX idx_crm_benlinks_contact ON {s}.crm_beneficiary_links (contact_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_benlinks_ben' AND object_id = OBJECT_ID(N'{s}.crm_beneficiary_links')) CREATE INDEX idx_crm_benlinks_ben ON {s}.crm_beneficiary_links (beneficiary_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_audit_entity' AND object_id = OBJECT_ID(N'{s}.crm_audit_trail')) CREATE INDEX idx_crm_audit_entity ON {s}.crm_audit_trail (entity_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_crm_audit_action' AND object_id = OBJECT_ID(N'{s}.crm_audit_trail')) CREATE INDEX idx_crm_audit_action ON {s}.crm_audit_trail (action);
"""
)

_ENTITIES_SCHEMA = (
    _METADATA_TABLE
    + """
IF OBJECT_ID(N'{s}.entity_profiles', N'U') IS NULL CREATE TABLE {s}.entity_profiles (
    kore_id NVARCHAR(255) PRIMARY KEY,
    entity_type NVARCHAR(255) NOT NULL DEFAULT 'INDIVIDUAL',
    full_name NVARCHAR(255) NOT NULL,
    organisation_name NVARCHAR(255) DEFAULT '',
    email NVARCHAR(255) DEFAULT '',
    country NVARCHAR(255) DEFAULT '',
    region NVARCHAR(255) DEFAULT '',
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    kyc_status NVARCHAR(255) NOT NULL DEFAULT 'VERIFIED',
    lick_signature NVARCHAR(255) DEFAULT '',
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX)
);
IF OBJECT_ID(N'{s}.entity_accounts', N'U') IS NULL CREATE TABLE {s}.entity_accounts (
    account_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    bank_bic NVARCHAR(255) NOT NULL,
    bank_name NVARCHAR(255) NOT NULL,
    account_number NVARCHAR(255) NOT NULL,
    account_holder NVARCHAR(255) NOT NULL,
    account_type NVARCHAR(255) NOT NULL DEFAULT 'CURRENT',
    currency NVARCHAR(255) NOT NULL DEFAULT 'USD',
    country NVARCHAR(255) NOT NULL DEFAULT '',
    branch_code NVARCHAR(255) DEFAULT '',
    iban NVARCHAR(255) DEFAULT '',
    routing_number NVARCHAR(255) DEFAULT '',
    swift_address NVARCHAR(255) DEFAULT '',
    capacity NVARCHAR(255) NOT NULL DEFAULT 'INDIVIDUAL',
    company_name NVARCHAR(255) DEFAULT '',
    rails NVARCHAR(MAX),
    regulators NVARCHAR(MAX),
    tier NVARCHAR(255) DEFAULT 'TIER_1',
    jurisdiction NVARCHAR(255) DEFAULT '',
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    opened_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) DEFAULT '',
    lick_signature NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX),
    UNIQUE (bank_bic, account_number)
);
IF OBJECT_ID(N'{s}.internet_banking_profiles', N'U') IS NULL CREATE TABLE {s}.internet_banking_profiles (
    profile_id NVARCHAR(255) PRIMARY KEY,
    kore_id NVARCHAR(255) NOT NULL,
    bank_bic NVARCHAR(255) NOT NULL,
    bank_name NVARCHAR(255) NOT NULL,
    profile_type NVARCHAR(255) NOT NULL DEFAULT 'PERSONAL',
    username NVARCHAR(255) NOT NULL,
    display_name NVARCHAR(255) NOT NULL,
    portal_url NVARCHAR(255) DEFAULT '',
    mfa_enrolled BIT DEFAULT 1,
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    created_at NVARCHAR(255) NOT NULL,
    updated_at NVARCHAR(255) DEFAULT '',
    lick_signature NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX),
    UNIQUE (bank_bic, username)
);
IF OBJECT_ID(N'{s}.internet_banking_account_bindings', N'U') IS NULL CREATE TABLE {s}.internet_banking_account_bindings (
    binding_id NVARCHAR(255) PRIMARY KEY,
    profile_id NVARCHAR(255) NOT NULL,
    account_id NVARCHAR(255) NOT NULL,
    kore_id NVARCHAR(255) NOT NULL,
    role NVARCHAR(255) NOT NULL DEFAULT 'OWNER',
    bound_at NVARCHAR(255) NOT NULL,
    lick_signature NVARCHAR(255) DEFAULT '',
    UNIQUE (profile_id, account_id)
);
IF OBJECT_ID(N'{s}.vault_pairings', N'U') IS NULL CREATE TABLE {s}.vault_pairings (
    pairing_id NVARCHAR(255) PRIMARY KEY,
    vault_id NVARCHAR(255) NOT NULL,
    account_id NVARCHAR(255) NOT NULL,
    kore_id NVARCHAR(255) NOT NULL,
    bank_bic NVARCHAR(255) NOT NULL,
    pairing_type NVARCHAR(255) NOT NULL DEFAULT 'NOSTRO',
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    multi_sig_threshold INT NOT NULL DEFAULT 1,
    authorised_signers NVARCHAR(MAX),
    paired_at NVARCHAR(255) NOT NULL,
    lick_signature NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX),
    UNIQUE (vault_id, account_id)
);
IF OBJECT_ID(N'{s}.credit_lines', N'U') IS NULL CREATE TABLE {s}.credit_lines (
    credit_line_id NVARCHAR(255) PRIMARY KEY,
    account_id NVARCHAR(255) NOT NULL,
    kore_id NVARCHAR(255) NOT NULL,
    bank_bic NVARCHAR(255) NOT NULL,
    counterparty_kore_id NVARCHAR(255) DEFAULT '',
    counterparty_account_id NVARCHAR(255) DEFAULT '',
    direction NVARCHAR(255) NOT NULL DEFAULT 'OUTBOUND',
    limit_amount FLOAT NOT NULL,
    currency NVARCHAR(255) NOT NULL DEFAULT 'USD',
    utilisation FLOAT NOT NULL DEFAULT 0.0,
    status NVARCHAR(255) NOT NULL DEFAULT 'ACTIVE',
    activated_at NVARCHAR(255) NOT NULL,
    expires_at NVARCHAR(255) DEFAULT '',
    lick_signature NVARCHAR(255) DEFAULT '',
    data NVARCHAR(MAX)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_entity_profiles_email' AND object_id = OBJECT_ID(N'{s}.entity_profiles')) CREATE INDEX idx_entity_profiles_email ON {s}.entity_profiles (email);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_entity_accounts_kore_id' AND object_id = OBJECT_ID(N'{s}.entity_accounts')) CREATE INDEX idx_entity_accounts_kore_id ON {s}.entity_accounts (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_entity_accounts_bank' AND object_id = OBJECT_ID(N'{s}.entity_accounts')) CREATE INDEX idx_entity_accounts_bank ON {s}.entity_accounts (bank_bic);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_entity_accounts_capacity' AND object_id = OBJECT_ID(N'{s}.entity_accounts')) CREATE INDEX idx_entity_accounts_capacity ON {s}.entity_accounts (capacity);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ib_profiles_kore_id' AND object_id = OBJECT_ID(N'{s}.internet_banking_profiles')) CREATE INDEX idx_ib_profiles_kore_id ON {s}.internet_banking_profiles (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ib_profiles_bank' AND object_id = OBJECT_ID(N'{s}.internet_banking_profiles')) CREATE INDEX idx_ib_profiles_bank ON {s}.internet_banking_profiles (bank_bic);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ib_bindings_profile' AND object_id = OBJECT_ID(N'{s}.internet_banking_account_bindings')) CREATE INDEX idx_ib_bindings_profile ON {s}.internet_banking_account_bindings (profile_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ib_bindings_account' AND object_id = OBJECT_ID(N'{s}.internet_banking_account_bindings')) CREATE INDEX idx_ib_bindings_account ON {s}.internet_banking_account_bindings (account_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_vault_pairings_kore_id' AND object_id = OBJECT_ID(N'{s}.vault_pairings')) CREATE INDEX idx_vault_pairings_kore_id ON {s}.vault_pairings (kore_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_vault_pairings_account' AND object_id = OBJECT_ID(N'{s}.vault_pairings')) CREATE INDEX idx_vault_pairings_account ON {s}.vault_pairings (account_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_credit_lines_account' AND object_id = OBJECT_ID(N'{s}.credit_lines')) CREATE INDEX idx_credit_lines_account ON {s}.credit_lines (account_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_credit_lines_status' AND object_id = OBJECT_ID(N'{s}.credit_lines')) CREATE INDEX idx_credit_lines_status ON {s}.credit_lines (status);
"""
)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

_db_instances: Dict[str, "KoreNetSqlDatabase"] = {}


def get_database(module: str = "") -> "KoreNetSqlDatabase":
    """
    Get or create a KoreNetSqlDatabase for the given module schema.

    Module names map to per-domain schemas inside KoreNetProd:
      - "fabric"      -> fabric
      - "persistence"  -> persistence
      - "onboarding"   -> onboarding
      - "topology"     -> topology
      - "swift"        -> swift
      - ""             -> fabric (default)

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
        _db_instances[db_name] = KoreNetSqlDatabase(database=db_name)
    return _db_instances[db_name]
