#!/usr/bin/env python3
"""Governed one-way CRM PostgreSQL -> Azure SQL delta re-sync for the cutover (D8).

Reads the live CRM PostgreSQL database (``korenet_crm``, schema ``public``) in a
read-only session and the production Azure SQL database (``KoreNetProd``,
schema ``crm``), plans the delta with the reviewed parity tool
(``services/crm-portal/tools/crm_parity.py``: contract, key columns, normalized
per-row SHA-256) and, only when ``execute`` is true, INSERTs rows missing from
SQL and UPDATEs rows that differ. It never deletes SQL rows: any row present
only in SQL, any duplicate key and any populated PostgreSQL column without a SQL
counterpart refuses the run.

Run once at cutover while CRM writes are frozen (operator attestation in
``writeFreezeEvidence``). The dry run prints the plan SHA-256; execution
recomputes the plan and refuses unless it equals ``expectedDeltaSha256`` (the
reviewed dry-run plan), so nothing can have moved in between.

All tables are written in ONE serializable SQL transaction. Post-verification
re-runs parity for every synced table inside that transaction; any residual
delta rolls the whole re-sync back, so a partial cutover can never be committed.

The SQL side uses an Entra access token only (no secret is required:
``sqlServer``/``database`` parameters build the DSN; an optional
KORENET_CRM_SQL_CONNECTION_STRING is cross-checked against them and refused if
it carries credentials). The PostgreSQL side uses the existing managed binding
KORENET_CRM_PG_CONNECTION_STRING. The legacy-shaped ``crm_pnr_go_live_state``
logical table is excluded (D4). Evidence carries counts and hashes only - never
row values, keys or secrets.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import struct
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

RUNBOOK_ID = "RB-CRM-SQL-CUTOVER-RESYNC-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SQL_BINDING = "KORENET_CRM_SQL_CONNECTION_STRING"
PG_BINDING = "KORENET_CRM_PG_CONNECTION_STRING"
PARITY_PATH = Path("services/crm-portal/tools/crm_parity.py")
DEFAULT_SQL_SERVER = "korenet-sql-san-prod.database.windows.net"
DEFAULT_SQL_DATABASE = "KoreNetProd"
DEFAULT_PG_DATABASE = "korenet_crm"
DEFAULT_MAX_ROWS = 10000
TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
ERROR_TOPIC = "korenet-infrastructure-errors"
SQL_SCHEMA = "crm"
EXCLUDED_TABLES = {
    "crm_pnr_go_live_state": (
        "D4: PostgreSQL holds a legacy shape; the CRM-owned crm.crm_pnr_go_live_anchor "
        "starts empty and legacy tables are never touched"
    )
}
REQUIRED_PERMISSIONS = ("SELECT", "INSERT", "UPDATE")
ALLOWED_PARAMETERS = {
    "executionIntentObject",
    "writeFreezeEvidence",
    "expectedDeltaSha256",
    "execute",
    "tables",
    "maxRows",
    "sqlServer",
    "database",
    "expectedPgDatabase",
}
FORBIDDEN_DSN_KEYS = {"pwd", "password", "authentication", "uid", "user id", "user"}
_SERVER_RE = re.compile(r"^[a-z0-9-]+\.database\.windows\.net$")
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_IDENTIFIER_RE = re.compile(r"^\w+$")
_DTO_TYPE = -155
TARGET_SQL = "SELECT @@SERVERNAME, DB_NAME(), SUSER_SNAME()"


class ValidationError(ValueError):
    def __init__(self, message: str, code: str = "VALIDATION_FAILED", **detail: object):
        super().__init__(message)
        self.code = code
        self.detail = detail


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> dict:
    event = {
        "eventType": "crm.sql.cutover.resync",
        "timestampUtc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "status": status,
        "reason": reason,
        "movesMoney": False,
        "submitsBankInstructions": False,
        "passwordAuthenticationUsed": False,
        **extra,
    }
    if status != "PASS":
        event.setdefault("severity", "HIGH")
        event.setdefault("errorTopic", ERROR_TOPIC)
    print(json.dumps(event, indent=2, default=str))
    return event


def load_parity(root: Path):
    """Load the reviewed parity tool (single source of comparison logic)."""
    path = root / PARITY_PATH
    spec = importlib.util.spec_from_file_location("korenet_crm_parity_resync", path)
    if spec is None or spec.loader is None:
        raise ValidationError(f"parity tool not found at {PARITY_PATH}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except OSError:
        raise
    except Exception as exc:
        # A retired or broken parity tool must refuse with a structured event, not crash.
        if "RETIRED" in str(exc):
            raise ValidationError(
                f"parity tool {PARITY_PATH} is retired: {str(exc)[:300]}",
                code="PARITY_TOOL_RETIRED",
            ) from exc
        raise ValidationError(
            f"parity tool {PARITY_PATH} failed to load ({type(exc).__name__})",
            code="PARITY_TOOL_UNAVAILABLE",
        ) from exc
    return module


def default_tables(parity) -> list[str]:
    return sorted(t for t in parity.CONTRACT if t not in EXCLUDED_TABLES)


def validate_parameters(params: object, parity) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")
    unknown = sorted(set(params) - ALLOWED_PARAMETERS)
    if unknown:
        raise ValidationError(f"unsupported parameters: {unknown}")
    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise ValidationError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID or intent.get("movesMoney") is not False:
        raise ValidationError(
            "executionIntentObject does not match the non-financial runbook"
        )
    freeze = params.get("writeFreezeEvidence")
    if not isinstance(freeze, str) or not freeze.strip():
        raise ValidationError(
            "writeFreezeEvidence (CRM write-freeze attestation) is required"
        )
    expected_sha = params.get("expectedDeltaSha256")
    if not isinstance(expected_sha, str) or not _SHA_RE.match(
        expected_sha.strip().lower()
    ):
        raise ValidationError("expectedDeltaSha256 must be a 64-character hex SHA-256")
    execute = params.get("execute", False)
    if not isinstance(execute, bool):
        raise ValidationError("execute must be a boolean")
    max_rows = params.get("maxRows", DEFAULT_MAX_ROWS)
    if type(max_rows) is not int or max_rows < 1:
        raise ValidationError("maxRows must be a positive integer")
    tables = params.get("tables")
    if tables is None:
        scope = default_tables(parity)
    else:
        if (
            not isinstance(tables, list)
            or not tables
            or not all(isinstance(t, str) for t in tables)
        ):
            raise ValidationError(
                "tables must be a non-empty list of contract table names"
            )
        if len(set(tables)) != len(tables):
            raise ValidationError("tables must not repeat")
        excluded = sorted(t for t in tables if t in EXCLUDED_TABLES)
        if excluded:
            raise ValidationError(f"tables excluded from re-sync: {excluded}")
        unknown_tables = sorted(t for t in tables if t not in parity.CONTRACT)
        if unknown_tables:
            raise ValidationError(f"not contract tables: {unknown_tables}")
        scope = sorted(tables)
    server = params.get("sqlServer", DEFAULT_SQL_SERVER)
    if not isinstance(server, str) or not _SERVER_RE.match(server):
        raise ValidationError(
            "sqlServer must match ^[a-z0-9-]+\\.database\\.windows\\.net$"
        )
    for key, default in (
        ("database", DEFAULT_SQL_DATABASE),
        ("expectedPgDatabase", DEFAULT_PG_DATABASE),
    ):
        value = params.get(key, default)
        if not isinstance(value, str) or not _IDENTIFIER_RE.match(value):
            raise ValidationError(f"{key} must be a plain database name")
    return {
        "execute": execute,
        "maxRows": max_rows,
        "tables": scope,
        "writeFreezeEvidence": freeze.strip(),
        "expectedDeltaSha256": expected_sha.strip().lower(),
        "sqlServer": server,
        "database": params.get("database", DEFAULT_SQL_DATABASE),
        "expectedPgDatabase": params.get("expectedPgDatabase", DEFAULT_PG_DATABASE),
    }


# --------------------------------------------------------------------------
# Connections
# --------------------------------------------------------------------------


def _parse_ado_connection_string(raw: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for segment in raw.split(";"):
        segment = segment.strip()
        if not segment or "=" not in segment:
            continue
        key, _, value = segment.partition("=")
        parts[key.strip().lower()] = value.strip()
    return parts


def check_sql_binding(raw: str, server: str, database: str) -> None:
    """Optional DSN binding: credential-free and identical target to the parameters."""
    if not raw.strip():
        return
    parts = _parse_ado_connection_string(raw)
    forbidden = sorted(FORBIDDEN_DSN_KEYS & set(parts))
    if forbidden:
        raise ValidationError(
            f"{SQL_BINDING} must not carry credentials or an auth mode "
            f"({', '.join(forbidden)}); Entra token authentication is mandatory"
        )
    bound_server = (
        parts.get("server") or parts.get("data source") or parts.get("address") or ""
    )
    bound_server = bound_server.removeprefix("tcp:").split(",")[0].strip().lower()
    bound_database = parts.get("database") or parts.get("initial catalog") or ""
    if bound_server != server or bound_database != database:
        raise ValidationError(
            f"{SQL_BINDING} targets {bound_server or '?'}/{bound_database or '?'}, "
            f"not the requested {server}/{database}"
        )


def build_sql_dsn(server: str, database: str, drivers: list[str]) -> str:
    driver = next(
        (
            d
            for d in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
            if d in drivers
        ),
        None,
    )
    if driver is None:
        raise ValidationError(
            "no Microsoft ODBC Driver 18/17 for SQL Server is installed"
        )
    return (
        f"Driver={{{driver}}};Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )


def _connect_sql(server: str, database: str):
    check_sql_binding(os.environ.get(SQL_BINDING, ""), server, database)

    import pyodbc
    from azure.identity import DefaultAzureCredential

    dsn = build_sql_dsn(server, database, pyodbc.drivers())
    kwargs = (
        {"exclude_environment_credential": True}
        if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        else {}
    )
    credential = DefaultAzureCredential(
        exclude_interactive_browser_credential=True, **kwargs
    )
    try:
        token = credential.get_token(TOKEN_SCOPE).token.encode("utf-16-le")
        attrs = {
            _SQL_COPT_SS_ACCESS_TOKEN: struct.pack(
                f"<I{len(token)}s", len(token), token
            )
        }
        connection = pyodbc.connect(dsn, attrs_before=attrs, autocommit=False)
    except Exception:
        credential.close()
        raise
    return connection, credential


class PgSource:
    """Read-only PostgreSQL row source backed by the parity tool's reader."""

    def __init__(self, connection, parity):
        self.connection = connection
        self.parity = parity

    def _scalar(self, sql: str):
        with self.connection.cursor() as cursor:
            cursor.execute(sql)
            value = cursor.fetchone()[0]
        self.connection.rollback()
        return value

    def database(self) -> str:
        return str(self._scalar("SELECT current_database()"))

    def read_only(self) -> bool:
        return str(self._scalar("SHOW transaction_read_only")).lower() == "on"

    def rows(self, table: str) -> tuple[list[dict], set]:
        return self.parity.pg_rows(self.connection, table)

    def close(self) -> None:
        self.connection.close()


def _connect_pg(parity) -> PgSource:
    if not os.environ.get(PG_BINDING, "").strip():
        raise ValidationError(f"{PG_BINDING} is not configured")
    try:
        connection = parity.pg_connection()
    except SystemExit as exc:
        raise ValidationError(str(exc)) from exc
    try:
        connection.read_only = True
        with connection.cursor() as cursor:
            cursor.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        connection.commit()
    except Exception:
        connection.close()
        raise
    return PgSource(connection, parity)


# --------------------------------------------------------------------------
# SQL reads (inside the caller's transaction; never rolled back here)
# --------------------------------------------------------------------------


def _require_identifier(name: str) -> str:
    if not _IDENTIFIER_RE.match(name):
        raise ValidationError(f"unsafe SQL identifier: {name!r}")
    return name


def sql_columns(connection, physical: str) -> dict[str, dict[str, object]]:
    rows = (
        connection.cursor()
        .execute(
            """SELECT c.name, t.name, c.is_identity, c.is_computed
           FROM sys.columns AS c JOIN sys.types AS t ON t.user_type_id = c.user_type_id
           WHERE c.object_id = OBJECT_ID(?, N'U')""",
            (f"{SQL_SCHEMA}.{physical}",),
        )
        .fetchall()
    )
    return {
        str(r[0]): {
            "type": str(r[1]).lower(),
            "identity": bool(r[2]),
            "computed": bool(r[3]),
        }
        for r in rows
    }


def sql_rows(connection, parity, table: str) -> tuple[list[dict], dict]:
    physical = _require_identifier(parity.physical_table(table))
    columns = sql_columns(connection, physical)
    wanted = [_require_identifier(c) for c in parity.CONTRACT[table] if c in columns]
    if not wanted:
        return [], columns
    projection = ", ".join(f"[{c}]" for c in wanted)
    cursor = connection.cursor().execute(
        f"SELECT {projection} FROM [{SQL_SCHEMA}].[{physical}]"
    )
    return [dict(zip(wanted, values)) for values in cursor.fetchall()], columns


# --------------------------------------------------------------------------
# Planning (comparison logic is crm_parity's)
# --------------------------------------------------------------------------


def _digest(items: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(items)).encode("utf-8")).hexdigest()


def plan_table(parity, table: str, pg_data, pg_cols, sql_data, sql_cols) -> dict:
    contract = parity.CONTRACT[table]
    key = parity.key_column(table)
    problems: list[str] = []
    if not sql_cols:
        problems.append("SQL table absent")
    if not pg_cols:
        problems.append("PostgreSQL table absent")
    columns = [c for c in contract if c in sql_cols and c in pg_cols]
    if (sql_cols and pg_cols) and key not in columns:
        problems.append(f"key column {key} not present on both sides")
    unmapped = {}
    for column in (c for c in contract if c in pg_cols and c not in sql_cols):
        populated = sum(1 for row in pg_data if row.get(column) is not None)
        if populated:
            unmapped[column] = populated
    if unmapped:
        problems.append("PostgreSQL columns without a SQL counterpart carry data")
    for column in columns:
        meta = sql_cols[column]
        if meta["computed"] or (meta["identity"] and column != key):
            problems.append(f"SQL column {column} is computed or a non-key identity")
    result: dict[str, Any] = {
        "table": table,
        "sqlTable": f"{SQL_SCHEMA}.{parity.physical_table(table)}",
        "key": key,
        "columns": columns,
        "pgCount": len(pg_data),
        "sqlCount": len(sql_data),
        "pgColumnsWithoutSqlCounterpart": unmapped,
        "contractColumnsAbsentSkipped": sorted(
            c for c in contract if c not in sql_cols or c not in pg_cols
        ),
    }
    if problems:
        result.update(problems=problems, inserts=[], updates=[], onlyInSql=0)
        return result
    pg_snap = parity.snapshot(pg_data, table, columns)
    sql_snap = parity.snapshot(sql_data, table, columns)
    report = parity.compare(table, pg_snap, sql_snap, set(pg_cols), set(sql_cols))
    a, b = pg_snap["digests"], sql_snap["digests"]
    inserts = sorted(k for k in a if k not in b)
    updates = sorted(k for k in a if k in b and a[k] != b[k])
    only_sql = [k for k in b if k not in a]
    if pg_snap["duplicateKeys"] or sql_snap["duplicateKeys"]:
        problems.append("duplicate keys")
    if None in a or None in b:
        problems.append("NULL key values")
    if only_sql:
        problems.append("rows present only in SQL (re-sync never deletes)")
    result.update(
        inserts=inserts,
        updates=updates,
        onlyInSql=len(only_sql),
        pgDuplicateKeys=pg_snap["duplicateKeys"],
        sqlDuplicateKeys=sql_snap["duplicateKeys"],
        changedColumns={
            c: v["rows"] for c, v in report.get("changedColumns", {}).items()
        },
        sourceRowsSha256=_digest([f"{k}:{a[k]}" for k in inserts + updates]),
        targetRowsSha256=_digest([f"{k}:{b[k]}" for k in updates]),
    )
    if problems:
        result["problems"] = problems
    return result


def plan_document(plans: list[dict]) -> dict:
    return {
        p["table"]: {
            "columns": p["columns"],
            "inserts": p["inserts"],
            "updates": p["updates"],
            "sourceRowsSha256": p.get("sourceRowsSha256"),
            "targetRowsSha256": p.get("targetRowsSha256"),
        }
        for p in plans
    }


def plan_sha256(plans: list[dict]) -> str:
    canonical = json.dumps(
        plan_document(plans), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_plan(
    parity, tables: list[str], pg_source, connection
) -> tuple[list[dict], dict]:
    plans, pg_by_table = [], {}
    for table in tables:
        pg_data, pg_cols = pg_source.rows(table)
        sql_data, sql_cols = sql_rows(connection, parity, table)
        plan = plan_table(parity, table, pg_data, set(pg_cols), sql_data, sql_cols)
        plan["sqlColumnMeta"] = sql_cols
        plans.append(plan)
        pg_by_table[table] = pg_data
    return plans, pg_by_table


def plan_summary(plans: list[dict]) -> list[dict]:
    keys = (
        "table",
        "sqlTable",
        "pgCount",
        "sqlCount",
        "onlyInSql",
        "pgDuplicateKeys",
        "sqlDuplicateKeys",
        "changedColumns",
        "pgColumnsWithoutSqlCounterpart",
        "contractColumnsAbsentSkipped",
        "problems",
    )
    summary = []
    for plan in plans:
        entry = {k: plan[k] for k in keys if k in plan}
        entry["comparedColumns"] = len(plan["columns"])
        entry["insertIntoSql"] = len(plan["inserts"])
        entry["updateInSql"] = len(plan["updates"])
        summary.append(entry)
    return summary


# --------------------------------------------------------------------------
# Writes
# --------------------------------------------------------------------------


def bind_value(value, spec: dict, sql_type: str):
    if value is None:
        return None
    if spec["json"] or spec["sourceType"] == "TEXT[]":
        return (
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, default=str)
        )
    if isinstance(value, bool):
        return value
    if isinstance(value, dt.datetime):
        if sql_type == "datetimeoffset":
            aware = value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)
            return aware.isoformat(sep=" ")
        # D2: datetime2 holds UTC; bind the same instant as a naive UTC value.
        if value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (Decimal, dt.date, int, float, str, bytes)):
        return value
    raise ValidationError(f"unsupported PostgreSQL value type {type(value).__name__}")


def apply_table(connection, parity, plan: dict, pg_data: list[dict]) -> dict[str, int]:
    table = plan["table"]
    contract = parity.CONTRACT[table]
    key = plan["key"]
    meta = plan["sqlColumnMeta"]
    physical = _require_identifier(parity.physical_table(table))
    columns = [_require_identifier(c) for c in plan["columns"]]
    target = f"[{SQL_SCHEMA}].[{physical}]"
    by_key = {parity.normalize(row.get(key), contract.get(key)): row for row in pg_data}

    def values(row, cols):
        return [bind_value(row.get(c), contract[c], str(meta[c]["type"])) for c in cols]

    cursor = connection.cursor()
    inserted = updated = 0
    if plan["inserts"]:
        identity = bool(meta[key]["identity"])
        insert_sql = (
            f"INSERT INTO {target} ({', '.join(f'[{c}]' for c in columns)}) "
            f"VALUES ({', '.join('?' for _ in columns)})"
        )
        if identity:
            cursor.execute(f"SET IDENTITY_INSERT {target} ON")
        try:
            for k in plan["inserts"]:
                cursor.execute(insert_sql, values(by_key[k], columns))
                if cursor.rowcount != 1:
                    raise RuntimeError(
                        f"insert into {table} affected {cursor.rowcount} rows"
                    )
                inserted += 1
        finally:
            if identity:
                cursor.execute(f"SET IDENTITY_INSERT {target} OFF")
    if plan["updates"]:
        settable = [c for c in columns if c != key]
        update_sql = (
            f"UPDATE {target} SET {', '.join(f'[{c}] = ?' for c in settable)} "
            f"WHERE [{_require_identifier(key)}] = ?"
        )
        for k in plan["updates"]:
            row = by_key[k]
            cursor.execute(update_sql, values(row, settable) + values(row, [key]))
            if cursor.rowcount != 1:
                raise RuntimeError(f"update of {table} affected {cursor.rowcount} rows")
            updated += 1
    return {"inserted": inserted, "updated": updated}


# --------------------------------------------------------------------------
# Preflight
# --------------------------------------------------------------------------


def verify_sql_target(connection, server: str, database: str) -> dict[str, object]:
    server_name, db_name, login = connection.cursor().execute(TARGET_SQL).fetchone()
    if db_name != database:
        raise ValidationError(
            f"connected SQL database {db_name} is not the expected {database}"
        )
    expected_label = server.split(".", 1)[0].lower()
    if str(server_name or "").lower() != expected_label:
        raise ValidationError(
            f"connected SQL server {server_name} is not the expected {server}"
        )
    permissions = {
        perm: int(
            connection.cursor()
            .execute("SELECT HAS_PERMS_BY_NAME(?, N'SCHEMA', ?)", (SQL_SCHEMA, perm))
            .fetchone()[0]
            or 0
        )
        for perm in REQUIRED_PERMISSIONS
    }
    evidence = {
        "server": server_name,
        "database": db_name,
        "principal": login,
        "schemaPermissions": permissions,
    }
    missing = [perm for perm, granted in permissions.items() if not granted]
    if missing:
        raise ValidationError(
            f"principal lacks {missing} on SCHEMA::{SQL_SCHEMA}",
            code="MISSING_PERMISSION",
            target=evidence,
        )
    return evidence


def verify_pg_source(pg_source, expected: str) -> dict[str, object]:
    database = pg_source.database()
    if database != expected:
        raise ValidationError(
            f"connected PostgreSQL database {database} is not the expected {expected}"
        )
    if not pg_source.read_only():
        raise ValidationError("PostgreSQL session is not read-only")
    return {"database": database, "schema": "public", "readOnly": True}


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------

SqlFactory = Callable[[str, str], tuple[Any, Any]]
PgFactory = Callable[[Any], Any]


def _rollback(connection) -> None:
    try:
        connection.rollback()
    except Exception:
        pass


def run(
    params: object,
    root: Path,
    correlation_id: str,
    connect_sql: SqlFactory | None = None,
    connect_pg: PgFactory | None = None,
) -> tuple[int, dict]:
    try:
        parity = load_parity(root)
        config = validate_parameters(params, parity)
    except (OSError, ValidationError) as exc:
        return 4, emit(
            "FAIL",
            correlation_id,
            str(exc),
            result="REJECTED",
            errorCode=getattr(exc, "code", "VALIDATION_FAILED"),
        )
    mode = "EXECUTE" if config["execute"] else "DRY_RUN"
    common: dict[str, Any] = {
        "mode": mode,
        "writeFreezeEvidence": config["writeFreezeEvidence"],
        "excludedTables": EXCLUDED_TABLES,
        "tablesInScope": len(config["tables"]),
        "maxRows": config["maxRows"],
    }
    connection = credential = pg_source = None
    try:
        try:
            connection, credential = (connect_sql or _connect_sql)(
                config["sqlServer"], config["database"]
            )
            pg_source = (connect_pg or _connect_pg)(parity)
        except ValidationError as exc:
            return 4, emit(
                "FAIL", correlation_id, str(exc), result="REJECTED", **common
            )
        except Exception as exc:
            return 5, emit(
                "FAIL",
                correlation_id,
                "CRM database connection failed",
                result="FAILED",
                error=str(exc)[:2000],
                **common,
            )
        connection.autocommit = False
        try:
            connection.add_output_converter(_DTO_TYPE, parity._dto)
        except AttributeError:
            pass
        try:
            common["sqlTarget"] = verify_sql_target(
                connection, config["sqlServer"], config["database"]
            )
            common["pgSource"] = verify_pg_source(
                pg_source, config["expectedPgDatabase"]
            )
        except ValidationError as exc:
            _rollback(connection)
            if "target" in exc.detail:
                common["sqlTarget"] = exc.detail["target"]
            return 4, emit(
                "FAIL",
                correlation_id,
                str(exc),
                result="REJECTED",
                errorCode=exc.code,
                **common,
            )
        _rollback(connection)
        cursor = connection.cursor()
        cursor.execute("SET XACT_ABORT ON")
        # One serializable transaction: plan, writes and post-verification commit together.
        cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        plans, pg_by_table = build_plan(parity, config["tables"], pg_source, connection)
        digest = plan_sha256(plans)
        planned = sum(len(p["inserts"]) + len(p["updates"]) for p in plans)
        common.update(
            planSha256=digest,
            expectedDeltaSha256Matches=digest == config["expectedDeltaSha256"],
            plannedRows={
                "insertIntoSql": sum(len(p["inserts"]) for p in plans),
                "updateInSql": sum(len(p["updates"]) for p in plans),
                "total": planned,
            },
            tables=plan_summary(plans),
        )
        refused = [p["table"] for p in plans if p.get("problems")]
        if refused:
            _rollback(connection)
            return 4, emit(
                "FAIL",
                correlation_id,
                f"re-sync refused for tables: {refused}",
                result="REJECTED",
                errorCode="UNSAFE_DELTA",
                **common,
            )
        if planned > config["maxRows"]:
            _rollback(connection)
            return 4, emit(
                "FAIL",
                correlation_id,
                f"planned rows {planned} exceed maxRows {config['maxRows']}",
                result="REJECTED",
                errorCode="MAX_ROWS_EXCEEDED",
                **common,
            )
        if not config["execute"]:
            _rollback(connection)
            return 0, emit(
                "PASS",
                correlation_id,
                "CRM cutover re-sync dry run planned; no changes made",
                result="COMPLETED",
                **common,
            )
        if digest != config["expectedDeltaSha256"]:
            _rollback(connection)
            return 4, emit(
                "FAIL",
                correlation_id,
                "plan SHA-256 differs from expectedDeltaSha256; data moved since the reviewed dry run",
                result="REJECTED",
                errorCode="PLAN_SHA_MISMATCH",
                **common,
            )
        try:
            applied = {
                p["table"]: apply_table(connection, parity, p, pg_by_table[p["table"]])
                for p in plans
                if p["inserts"] or p["updates"]
            }
            verify_plans, _ = build_plan(
                parity, config["tables"], pg_source, connection
            )
            residual = [
                p["table"]
                for p in verify_plans
                if p.get("problems") or p["inserts"] or p["updates"] or p["onlyInSql"]
            ]
            if residual:
                raise RuntimeError(
                    f"post-verification found residual deltas in {residual}"
                )
            after = {
                p["table"]: {"sqlCount": p["sqlCount"], "pgCount": p["pgCount"]}
                for p in verify_plans
            }
            connection.commit()
        except Exception as exc:
            _rollback(connection)
            return 5, emit(
                "FAIL",
                correlation_id,
                "CRM cutover re-sync failed; the single transaction was rolled back",
                result="FAILED",
                error=str(exc)[:2000],
                rolledBack=True,
                **common,
            )
        return 0, emit(
            "PASS",
            correlation_id,
            "CRM cutover re-sync applied and post-verified with zero residual delta",
            result="COMPLETED",
            applied=applied,
            after=after,
            verification={
                "residualDelta": 0,
                "planSha256AfterSync": plan_sha256(verify_plans),
            },
            **common,
        )
    except Exception as exc:
        if connection is not None:
            _rollback(connection)
        return 5, emit(
            "FAIL",
            correlation_id,
            "CRM cutover re-sync preflight failed",
            result="FAILED",
            error=str(exc)[:2000],
            **common,
        )
    finally:
        if pg_source is not None:
            try:
                pg_source.close()
            except Exception:
                pass
        if connection is not None:
            connection.close()
        if credential is not None:
            credential.close()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("FAIL", correlation_id, "Runbook ID mismatch", result="REJECTED")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        emit("FAIL", correlation_id, "Confirmation phrase mismatch", result="REJECTED")
        return 3
    root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAIL", correlation_id, str(exc), result="REJECTED")
        return 4
    exit_code, _ = run(params, root, correlation_id)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
