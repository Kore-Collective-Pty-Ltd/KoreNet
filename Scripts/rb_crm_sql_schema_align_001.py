#!/usr/bin/env python3
"""Governed additive CRM schema alignment for production Azure SQL (KoreNetProd).

Applies the two prepared, reviewed and idempotent CRM migrations, in order:

1. ``services/crm-portal/migrations/002_crm_prod_alignment.sql`` (D3) - adds the
   67 NULLable contract columns and creates ``crm.crm_sql_schema_versions``.
2. ``services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql`` (D4) -
   creates the CRM-owned ``crm.crm_pnr_go_live_anchor`` mirror table and stamps
   ``crm-main-sqlserver-v1``.
3. ``services/crm-portal/migrations/008_crm_payroll_employees_id_default.sql`` -
   restores the reviewed ``DEFAULT NEWID()`` contract on
   ``crm.crm_payroll_employees.id`` without touching existing employee rows.
4. ``services/crm-portal/migrations/009_crm_id_newid_defaults.sql`` - restores
   the same ``DEFAULT NEWID()`` contract on every other reviewed ``crm.*``
   table whose ``id`` is a plain uniqueidentifier non-identity column, fixing
   the production drift that made CRM create/edit fail with SQL Server error
   515 surfaced as an ODBC driver error.

Optional, each behind an explicit intent flag and exact file hash:
005 (OAuth ephemera table) and 007 (CHECK constraints rejecting CVV and full PAN
in crm.crm_cards / crm.crm_card_loads). 007 is executed only when preflight
finds no residual CVV or full-PAN rows, so this runbook never rewrites card data.

Connects with an Entra access token (no password; DefaultAzureCredential, i.e.
the executor's Workload Identity in-cluster). The target comes from the
``sqlServer``/``database`` parameters (defaults: korenet-sql-san-prod /
KoreNetProd); KORENET_CRM_SQL_CONNECTION_STRING is optional and, when set, must
name exactly that target. Dry-run by default: the read-only preflight (target,
principal permissions, schema evidence) always runs; DDL runs only when
``execute`` is true. The legacy
``crm.crm_pnr_go_live_state`` table is never referenced, altered or dropped.
Rollback removes only objects this execution created.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

RUNBOOK_ID = "RB-CRM-SQL-SCHEMA-ALIGN-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CONNECTION_BINDING = "KORENET_CRM_SQL_CONNECTION_STRING"
MIGRATION_002_PATH = Path("services/crm-portal/migrations/002_crm_prod_alignment.sql")
MIGRATION_004_PATH = Path(
    "services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql"
)
MIGRATION_005_PATH = Path("services/crm-portal/migrations/005_crm_oauth_ephemera.sql")
MIGRATION_007_PATH = Path(
    "services/crm-portal/migrations/007_crm_card_no_cvv_full_pan.sql"
)
MIGRATION_008_PATH = Path(
    "services/crm-portal/migrations/008_crm_payroll_employees_id_default.sql"
)
MIGRATION_009_PATH = Path(
    "services/crm-portal/migrations/009_crm_id_newid_defaults.sql"
)
PAYROLL_TABLE = "crm_payroll_employees"
PAYROLL_ID_DEFAULT_CONSTRAINT = "DF_crm_payroll_employees_id"
CARD_PCI_CONSTRAINTS = {
    "crm_cards": "CK_crm_cards_no_cvv_full_pan",
    "crm_card_loads": "CK_crm_card_loads_no_cvv_full_pan",
}
CARD_PCI_ASSIGNABLE_COLUMNS = {"card_cvv", "card_number"}
# Reviewed crm.* tables whose plain uniqueidentifier non-identity id column
# must carry DEFAULT (NEWID()) per the 001_main_sqlserver.sql contract.
# crm.crm_pnr_go_live_state (legacy) and the non-uniqueidentifier id columns
# (crm_pnr_go_live_anchor smallint, crm_schema_migrations / ncd_audit_log
# bigint) are deliberately excluded; crm_beneficiaries, crm_m365_users and
# crm_payroll_employees already carry the default (008 covers payroll).
ID_DEFAULT_TABLES = (
    "crm_accounts",
    "crm_bank_entities",
    "crm_banking_accounts",
    "crm_benefit_schemes",
    "crm_card_fund_settlements",
    "crm_card_loads",
    "crm_card_loads_archive_20260919",
    "crm_cards",
    "crm_case_events",
    "crm_cases",
    "crm_contacts",
    "crm_corridor_links",
    "crm_crypto_transactions",
    "crm_employee_benefits",
    "crm_enterprise_sovereign_ncd",
    "crm_essl_records",
    "crm_institution_branches",
    "crm_institutions",
    "crm_instruments",
    "crm_liquidity_positions",
    "crm_m365_sync_log",
    "crm_nostro_accounts",
    "crm_notes",
    "crm_overdrafts",
    "crm_payments",
    "crm_payroll_mt199_log",
    "crm_payroll_runs",
    "crm_payroll_settings",
    "crm_pipeline_deals",
    "crm_pipeline_stages",
    "crm_rails",
    "crm_revenue_records",
    "crm_tags",
    "crm_toggles",
    "crm_topology_edges",
    "crm_topology_nodes",
    "crm_treasuries",
    "crm_vaults",
    "crm_vostro_accounts",
    "crm_wallets",
    "overdraft_audit_log",
    "overdraft_courtesy_deposits",
    "overdraft_drawdowns",
    "overdraft_extensions",
    "overdraft_facilities",
    "overdraft_releases",
)


def id_default_constraint_name(table: str) -> str:
    return f"DF_crm_{table.removeprefix('crm_')}_id"
DEFAULT_EXPECTED_DATABASE = "KoreNetProd"
DEFAULT_EXPECTED_SERVER = "korenet-sql-san-prod.database.windows.net"
ODBC_DRIVER_PREFERENCE = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
)
TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
ERROR_TOPIC = "korenet-infrastructure-errors"

SCHEMA = "crm"
TARGET_TABLES = ("crm_card_fund_settlements", "crm_enterprise_sovereign_ncd")
ANCHOR_TABLE = "crm_pnr_go_live_anchor"
VERSIONS_TABLE = "crm_sql_schema_versions"
LEGACY_TABLE = "crm_pnr_go_live_state"
SCHEMA_VERSION = "crm-main-sqlserver-v1"
EXPECTED_COLUMN_COUNT = 67
# (type signature, nullable) per crm.crm_pnr_go_live_anchor column (004 DDL).
EXPECTED_ANCHOR_COLUMNS = {
    "id": ("smallint", False),
    "go_live_status": ("nvarchar(max)", False),
    "correlation_id": ("nvarchar(max)", True),
    "source": ("nvarchar(max)", True),
    "metadata": ("nvarchar(max)", True),
    "updated_at": ("datetimeoffset(6)", True),
}
ALLOWED_PARAMETERS = {
    "migration002Sha256",
    "migration004Sha256",
    "migration005Sha256",
    "migration007Sha256",
    "migration008Sha256",
    "migration009Sha256",
    "executionIntentObject",
    "execute",
    "sqlServer",
    "database",
}
_SQL_SERVER_RE = re.compile(r"^[a-z0-9-]+\.database\.windows\.net$")
_DATABASE_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
# (label, HAS_PERMS_BY_NAME securable, class, permission) required before any DDL.
REQUIRED_PERMISSIONS = (
    ("crmSchemaAlter", "crm", "SCHEMA", "ALTER"),
    ("databaseCreateTable", None, "DATABASE", "CREATE TABLE"),
    ("crmSchemaSelect", "crm", "SCHEMA", "SELECT"),
)
FORBIDDEN_DSN_KEYS = {"pwd", "password", "authentication", "uid", "user id", "user"}
FORBIDDEN_MIGRATION_TOKENS = ("DROP ", "DELETE ", "UPDATE ", "TRUNCATE ", "MERGE ")
_ALTER_RE = re.compile(
    r"^IF COL_LENGTH\(N'crm\.(?P<t1>\w+)', N'(?P<c1>\w+)'\) IS NULL "
    r"ALTER TABLE crm\.\[(?P<t2>\w+)\] ADD \[(?P<c2>\w+)\] "
    r"(?P<type>[A-Za-z0-9]+(?:\([A-Za-z0-9, ]+\))?) NULL;$"
)
_GO_RE = re.compile(r"^\s*GO\s*$", re.IGNORECASE | re.MULTILINE)
_IDENTIFIER_RE = re.compile(r"^\w+$")


class ValidationError(ValueError):
    error_code = "VALIDATION_FAILED"


class MissingPermissionError(ValidationError):
    error_code = "MISSING_PERMISSION"

    def __init__(self, message: str, evidence: dict[str, object]):
        super().__init__(message)
        self.evidence = evidence


class ResidualCardDataError(ValidationError):
    error_code = "PCI_RESIDUAL_DATA_PRESENT"


class ExecutionFailed(RuntimeError):
    def __init__(self, message: str, rollback: dict[str, object]):
        super().__init__(message)
        self.rollback = rollback


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> dict:
    event = {
        "eventType": "crm.sql.schema.alignment",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def migration_hashes(root: Path) -> dict[str, str]:
    return {
        "migration002Sha256": _sha256(root / MIGRATION_002_PATH),
        "migration004Sha256": _sha256(root / MIGRATION_004_PATH),
        "migration008Sha256": _sha256(root / MIGRATION_008_PATH),
        "migration009Sha256": _sha256(root / MIGRATION_009_PATH),
    }


def _strip_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def _read_sql(path: Path) -> str:
    return path.read_bytes().decode("utf-8").removeprefix("\ufeff")


def parse_alignment_columns(sql_002: str) -> list[dict[str, str]]:
    """Return the 67 (table, column, declared type) entries of migration 002."""
    code = _strip_comments(sql_002)
    columns: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for line in code.splitlines():
        stripped = line.strip()
        if not stripped.upper().startswith("IF COL_LENGTH"):
            continue
        match = _ALTER_RE.match(stripped)
        if not match:
            raise ValidationError(
                f"unrecognised 002 alignment statement: {stripped[:120]}"
            )
        table, column = match.group("t1"), match.group("c1")
        if table != match.group("t2") or column != match.group("c2"):
            raise ValidationError(
                f"inconsistent 002 alignment statement for {table}.{column}"
            )
        if table not in TARGET_TABLES:
            raise ValidationError(f"002 alters an unreviewed table: crm.{table}")
        if (table, column) in seen:
            raise ValidationError(f"002 adds crm.{table}.{column} twice")
        seen.add((table, column))
        columns.append(
            {
                "table": table,
                "column": column,
                "type": _declared_signature(match.group("type")),
            }
        )
    if len(columns) != EXPECTED_COLUMN_COUNT:
        raise ValidationError(
            f"002 must add exactly {EXPECTED_COLUMN_COUNT} columns; found {len(columns)}"
        )
    if code.upper().count("ALTER TABLE") != EXPECTED_COLUMN_COUNT:
        raise ValidationError(
            "002 contains ALTER TABLE statements outside the reviewed set"
        )
    return columns


def inspect_migrations(root: Path) -> dict[str, object]:
    """Static, offline checks of the packaged migrations (no database access)."""
    sql_002 = _read_sql(root / MIGRATION_002_PATH)
    sql_004 = _read_sql(root / MIGRATION_004_PATH)
    for name, sql in (("002", sql_002), ("004", sql_004)):
        code = _strip_comments(sql)
        upper = code.upper()
        if _GO_RE.search(code):
            raise ValidationError(f"migration {name} contains a GO batch separator")
        if LEGACY_TABLE in code.lower():
            raise ValidationError(
                f"migration {name} references the legacy {LEGACY_TABLE}"
            )
        for token in FORBIDDEN_MIGRATION_TOKENS:
            if token in upper:
                raise ValidationError(
                    f"migration {name} contains forbidden {token.strip()}"
                )
        if "SET XACT_ABORT ON" not in upper or "COMMIT TRANSACTION" not in upper:
            raise ValidationError(f"migration {name} must be XACT_ABORT transactional")
    if "INSERT" in _strip_comments(sql_002).upper():
        raise ValidationError("migration 002 must not write data")
    code_004 = _strip_comments(sql_004)
    if SCHEMA_VERSION not in code_004 or ANCHOR_TABLE not in code_004:
        raise ValidationError(
            "migration 004 does not create the reviewed anchor and version stamp"
        )
    if "THROW 50001" not in code_004.upper():
        raise ValidationError("migration 004 must refuse to run before 002")
    columns = parse_alignment_columns(sql_002)
    return {
        "sql002": sql_002,
        "sql004": sql_004,
        "sql008": inspect_payroll_default_migration(root),
        "sql009": inspect_id_defaults_migration(root),
        "columns": columns,
    }


def inspect_payroll_default_migration(root: Path) -> str:
    """Static checks: 008 may only add the reviewed payroll id NEWID default."""
    sql = _read_sql(root / MIGRATION_008_PATH)
    code = _strip_comments(sql)
    upper = code.upper()
    if _GO_RE.search(code):
        raise ValidationError("migration 008 contains a GO batch separator")
    for token in ("DROP ", "DELETE ", "UPDATE ", "TRUNCATE ", "MERGE ", "INSERT "):
        if token in upper:
            raise ValidationError(f"migration 008 contains forbidden {token.strip()}")
    if "SET XACT_ABORT ON" not in upper or "COMMIT TRANSACTION" not in upper:
        raise ValidationError("migration 008 must be XACT_ABORT transactional")
    if upper.count("ALTER TABLE") != 1 or "ADD CONSTRAINT" not in upper:
        raise ValidationError(
            "migration 008 must contain exactly one additive ALTER TABLE"
        )
    for required in (
        "CRM.CRM_PAYROLL_EMPLOYEES",
        "DF_CRM_PAYROLL_EMPLOYEES_ID",
        "DEFAULT (NEWID()) FOR [ID]",
    ):
        if required not in upper:
            raise ValidationError(
                f"migration 008 is missing reviewed fragment {required}"
            )
    return sql


def inspect_id_defaults_migration(root: Path) -> str:
    """Static checks: 009 may only add NEWID defaults on the reviewed id columns."""
    sql = _read_sql(root / MIGRATION_009_PATH)
    code = _strip_comments(sql)
    upper = code.upper()
    if _GO_RE.search(code):
        raise ValidationError("migration 009 contains a GO batch separator")
    for token in ("DROP ", "DELETE ", "UPDATE ", "TRUNCATE ", "MERGE ", "INSERT "):
        if token in upper:
            raise ValidationError(f"migration 009 contains forbidden {token.strip()}")
    if "SET XACT_ABORT ON" not in upper or "COMMIT TRANSACTION" not in upper:
        raise ValidationError("migration 009 must be XACT_ABORT transactional")
    if "DEFAULT (NEWID()) FOR [ID]" not in upper:
        raise ValidationError("migration 009 does not add NEWID id defaults")
    if "CRM_PNR_GO_LIVE_STATE" not in upper:
        raise ValidationError(
            "migration 009 must exclude the legacy crm_pnr_go_live_state table"
        )
    if (
        f"ALTER TABLE {SCHEMA}.[{LEGACY_TABLE}]" in upper
        or f"OBJECT_ID(N'{SCHEMA}.{LEGACY_TABLE}'" in upper
    ):
        raise ValidationError("migration 009 references the legacy table")
    expected = {table.upper() for table in ID_DEFAULT_TABLES}
    altered = set(
        re.findall(r"ALTER\s+TABLE\s+CRM\s*\.\s*\[?(\w+)\]?", upper)
    )
    if altered != expected:
        raise ValidationError(
            "migration 009 ALTER TABLE targets differ from the reviewed id-default set"
        )
    referenced = set(re.findall(r"OBJECT_ID\(N'CRM\.(\w+)'", upper))
    if referenced != expected:
        raise ValidationError(
            "migration 009 OBJECT_ID references differ from the reviewed id-default set"
        )
    for table in ID_DEFAULT_TABLES:
        if id_default_constraint_name(table).upper() not in upper:
            raise ValidationError(
                f"migration 009 does not name reviewed constraint "
                f"{id_default_constraint_name(table)}"
            )
    if upper.count("ALTER TABLE") != len(ID_DEFAULT_TABLES):
        raise ValidationError(
            "migration 009 contains ALTER TABLE statements outside the reviewed set"
        )
    return sql


def validate_parameters(params: object, root: Path) -> dict[str, Any]:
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
    expected = migration_hashes(root)
    include_oauth = intent.get("includeOauthEphemera", False)
    if type(include_oauth) is not bool:
        raise ValidationError("includeOauthEphemera must be a boolean")
    if include_oauth:
        expected["migration005Sha256"] = _sha256(root / MIGRATION_005_PATH)
    elif "migration005Sha256" in params:
        raise ValidationError(
            "migration005Sha256 requires includeOauthEphemera=true intent"
        )
    include_card_pci = intent.get("includeCardPciConstraints", False)
    if type(include_card_pci) is not bool:
        raise ValidationError("includeCardPciConstraints must be a boolean")
    if include_card_pci:
        expected["migration007Sha256"] = _sha256(root / MIGRATION_007_PATH)
    elif "migration007Sha256" in params:
        raise ValidationError(
            "migration007Sha256 requires includeCardPciConstraints=true intent"
        )
    for key, digest in expected.items():
        if params.get(key) != digest:
            raise ValidationError(f"{key} does not match the packaged migration")
    execute = params.get("execute", False)
    if not isinstance(execute, bool):
        raise ValidationError("execute must be a boolean")
    sql_server = params.get("sqlServer", DEFAULT_EXPECTED_SERVER)
    database = params.get("database", DEFAULT_EXPECTED_DATABASE)
    if not isinstance(sql_server, str) or not _SQL_SERVER_RE.match(sql_server):
        raise ValidationError(
            r"sqlServer must match ^[a-z0-9-]+\.database\.windows\.net$"
        )
    if not isinstance(database, str) or not _DATABASE_RE.match(database):
        raise ValidationError("database must match ^[A-Za-z0-9_-]{1,128}$")
    return {
        "execute": execute,
        "sqlServer": sql_server,
        "database": database,
        "hashes": expected,
        "includeOauthEphemera": include_oauth,
        "includeCardPciConstraints": include_card_pci,
    }


def _parse_ado_connection_string(raw: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for segment in raw.split(";"):
        segment = segment.strip()
        if not segment or "=" not in segment:
            continue
        key, _, value = segment.partition("=")
        parts[key.strip().lower()] = value.strip()
    return parts


def validate_connection_string(
    raw: str, expected_server: str, expected_database: str
) -> tuple[str, str]:
    """Validate the optional binding; it must name exactly the parameter target."""
    if not raw.strip():
        raise ValidationError(f"{CONNECTION_BINDING} is empty")
    parts = _parse_ado_connection_string(raw)
    forbidden = sorted(FORBIDDEN_DSN_KEYS & set(parts))
    if forbidden:
        raise ValidationError(
            f"{CONNECTION_BINDING} must not carry credentials or an auth mode "
            f"({', '.join(forbidden)}); Entra token authentication is mandatory"
        )
    server = parts.get("server") or parts.get("data source") or parts.get("address")
    database = parts.get("database") or parts.get("initial catalog")
    if not server or not database:
        raise ValidationError(f"{CONNECTION_BINDING} must contain Server and Database")
    server = server.removeprefix("tcp:").split(",")[0].strip().lower()
    if "database.windows.net" not in server:
        raise ValidationError("Azure SQL server FQDN is required")
    if server != expected_server.lower():
        raise ValidationError(
            f"{CONNECTION_BINDING} server {server} differs from sqlServer {expected_server}"
        )
    if database != expected_database:
        raise ValidationError(
            f"{CONNECTION_BINDING} database {database} differs from database {expected_database}"
        )
    return server, database


def resolve_target(sql_server: str, database: str) -> dict[str, str]:
    """Target from parameters; an optional binding may only confirm it, never redirect it."""
    raw = os.environ.get(CONNECTION_BINDING)
    if raw is None or not raw.strip():
        return {"server": sql_server, "database": database, "source": "parameters"}
    server, db = validate_connection_string(raw, sql_server, database)
    return {"server": server, "database": db, "source": CONNECTION_BINDING}


def select_odbc_driver(installed: list[str]) -> str:
    for driver in ODBC_DRIVER_PREFERENCE:
        if driver in installed:
            return driver
    raise ValidationError(
        f"no supported ODBC driver installed (need one of {list(ODBC_DRIVER_PREFERENCE)})"
    )


def build_connection_string(driver: str, server: str, database: str) -> str:
    return (
        f"Driver={{{driver}}};"
        f"Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )


def _connect(sql_server: str, database: str):
    target = resolve_target(sql_server, database)

    import pyodbc
    from azure.identity import DefaultAzureCredential

    conn_str = build_connection_string(
        select_odbc_driver(list(pyodbc.drivers())), target["server"], target["database"]
    )
    kwargs = (
        {"exclude_environment_credential": True}
        if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        else {}
    )
    credential = DefaultAzureCredential(
        exclude_interactive_browser_credential=True, **kwargs
    )
    try:
        token = credential.get_token(TOKEN_SCOPE).token
        token_raw = token.encode("utf-16-le")
        attrs = {
            _SQL_COPT_SS_ACCESS_TOKEN: struct.pack(
                f"<I{len(token_raw)}s", len(token_raw), token_raw
            )
        }
        # Autocommit so each migration's own BEGIN/COMMIT TRANSACTION governs it.
        connection = pyodbc.connect(conn_str, attrs_before=attrs, autocommit=True)
    except Exception:
        credential.close()
        raise
    return connection, credential


def _declared_signature(declared: str) -> str:
    return re.sub(r"\s+", "", declared).lower()


def _actual_signature(
    type_name: str, max_length: int, precision: int, scale: int
) -> str:
    name = str(type_name).lower()
    if name in {"nvarchar", "nchar"}:
        return f"{name}(max)" if max_length == -1 else f"{name}({max_length // 2})"
    if name in {"varchar", "char", "varbinary", "binary"}:
        return f"{name}(max)" if max_length == -1 else f"{name}({max_length})"
    if name in {"datetimeoffset", "datetime2", "time"}:
        return f"{name}({scale})"
    if name in {"decimal", "numeric"}:
        return f"{name}({precision},{scale})"
    return name


def _type_compatible(expected: str, actual: str, preexisting: bool) -> bool:
    if expected == actual:
        return True
    # D2: pre-existing production timestamps are datetime2(>=6) holding UTC.
    expected_dto = re.fullmatch(r"datetimeoffset\((\d+)\)", expected)
    actual_dt2 = re.fullmatch(r"datetime2\((\d+)\)", actual)
    return bool(
        preexisting
        and expected_dto
        and actual_dt2
        and int(actual_dt2.group(1)) >= int(expected_dto.group(1))
    )


def _scalar(connection: Any, sql: str, params: tuple = ()) -> Any:
    cursor = connection.cursor()
    cursor.execute(sql, params)
    row = cursor.fetchone()
    return None if row is None else row[0]


def _table_exists(connection: Any, table: str) -> bool:
    return bool(
        _scalar(
            connection,
            "SELECT CASE WHEN OBJECT_ID(?, N'U') IS NULL THEN 0 ELSE 1 END",
            (f"{SCHEMA}.{table}",),
        )
    )


def _columns(connection: Any, table: str) -> dict[str, dict[str, object]]:
    cursor = connection.cursor()
    cursor.execute(
        """SELECT c.name, t.name, c.max_length, c.precision, c.scale, c.is_nullable
           FROM sys.columns AS c
           JOIN sys.types AS t ON t.user_type_id = c.user_type_id
           WHERE c.object_id = OBJECT_ID(?, N'U')""",
        (f"{SCHEMA}.{table}",),
    )
    return {
        str(row[0]): {
            "type": _actual_signature(row[1], int(row[2]), int(row[3]), int(row[4])),
            "nullable": bool(row[5]),
        }
        for row in cursor.fetchall()
    }


def _row_count(connection: Any, table: str) -> int:
    _require_identifier(table)
    return int(_scalar(connection, f"SELECT COUNT_BIG(*) FROM {SCHEMA}.[{table}]"))


def _require_identifier(name: str) -> None:
    if not _IDENTIFIER_RE.match(name):
        raise ValidationError(f"unsafe SQL identifier: {name!r}")


def _legacy_evidence(connection: Any) -> dict[str, object]:
    if not _table_exists(connection, LEGACY_TABLE):
        return {"exists": False}
    cursor = connection.cursor()
    cursor.execute(
        f"SELECT COUNT_BIG(*), CHECKSUM_AGG(BINARY_CHECKSUM(*)) FROM {SCHEMA}.[{LEGACY_TABLE}]"
    )
    row = cursor.fetchone()
    return {
        "exists": True,
        "rowCount": int(row[0]),
        "checksum": None if row[1] is None else int(row[1]),
    }


def _version_present(connection: Any) -> bool:
    if not _table_exists(connection, VERSIONS_TABLE):
        return False
    return bool(
        _scalar(
            connection,
            f"SELECT COUNT_BIG(*) FROM {SCHEMA}.[{VERSIONS_TABLE}] WHERE version = ?",
            (SCHEMA_VERSION,),
        )
    )


def _server_identity(connection: Any) -> tuple[str, str]:
    cursor = connection.cursor()
    cursor.execute("SELECT @@SERVERNAME, DB_NAME()")
    server_name, database = cursor.fetchone()
    return str(server_name or ""), str(database or "")


def verify_target(
    connection: Any, sql_server: str, expected_database: str
) -> dict[str, object]:
    server_name, database = _server_identity(connection)
    if database != expected_database:
        raise ValidationError(
            f"connected database {database} is not the expected {expected_database}"
        )
    # Azure SQL reports @@SERVERNAME as the short server name (first DNS label).
    expected_label = sql_server.split(".", 1)[0].lower()
    if server_name.lower() != expected_label:
        raise ValidationError(
            f"connected server {server_name} is not the expected {sql_server}"
        )
    return {"server": server_name, "database": database}


def check_permissions(connection: Any) -> dict[str, object]:
    """Report the executing principal and fail closed before DDL if any grant is missing."""
    cursor = connection.cursor()
    cursor.execute(
        "SELECT SUSER_SNAME(), "
        "CASE WHEN SCHEMA_ID(N'crm') IS NULL THEN 0 ELSE 1 END, "
        "HAS_PERMS_BY_NAME(N'crm', N'SCHEMA', N'ALTER'), "
        "HAS_PERMS_BY_NAME(NULL, N'DATABASE', N'CREATE TABLE'), "
        "HAS_PERMS_BY_NAME(N'crm', N'SCHEMA', N'SELECT')"
    )
    row = cursor.fetchone()
    permissions = {
        label: (None if value is None else int(value))
        for (label, *_), value in zip(REQUIRED_PERMISSIONS, row[2:5])
    }
    evidence: dict[str, object] = {
        "principal": None if row[0] is None else str(row[0]),
        "crmSchemaVisible": bool(row[1]),
        "permissions": permissions,
        "required": [
            f"{permission} ON {cls}{'' if securable is None else '::' + securable}"
            for _, securable, cls, permission in REQUIRED_PERMISSIONS
        ],
    }
    missing = sorted(label for label, value in permissions.items() if value != 1)
    if missing:
        raise MissingPermissionError(
            f"MISSING_PERMISSION: principal {evidence['principal']} lacks {missing}"
            + (
                ""
                if evidence["crmSchemaVisible"]
                else " (schema crm absent or not visible)"
            ),
            evidence,
        )
    return evidence


def snapshot(connection: Any, columns: list[dict[str, str]]) -> dict[str, Any]:
    """Read-only evidence of the CRM schema state."""
    schema_exists = bool(
        _scalar(
            connection,
            "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.schemas WHERE name = ?) "
            "THEN 1 ELSE 0 END",
            (SCHEMA,),
        )
    )
    tables: dict[str, Any] = {}
    for table in TARGET_TABLES:
        exists = schema_exists and _table_exists(connection, table)
        tables[table] = {
            "exists": exists,
            "rowCount": _row_count(connection, table) if exists else None,
            "columns": _columns(connection, table) if exists else {},
        }
    present: list[str] = []
    missing: list[str] = []
    for spec in columns:
        name = f"{spec['table']}.{spec['column']}"
        (
            present if spec["column"] in tables[spec["table"]]["columns"] else missing
        ).append(name)
    anchor_exists = schema_exists and _table_exists(connection, ANCHOR_TABLE)
    versions_exists = schema_exists and _table_exists(connection, VERSIONS_TABLE)
    return {
        "schemaExists": schema_exists,
        "tables": tables,
        "alignmentColumnsPresent": present,
        "alignmentColumnsMissing": missing,
        "anchorTableExists": anchor_exists,
        "anchorColumns": _columns(connection, ANCHOR_TABLE) if anchor_exists else {},
        "anchorRowCount": (
            _row_count(connection, ANCHOR_TABLE) if anchor_exists else None
        ),
        "versionsTableExists": versions_exists,
        "versionStamped": schema_exists and _version_present(connection),
        "legacy": _legacy_evidence(connection) if schema_exists else {"exists": False},
    }


def preflight(connection: Any, columns: list[dict[str, str]]) -> dict[str, Any]:
    state = snapshot(connection, columns)
    if not state["schemaExists"]:
        raise ValidationError("schema crm does not exist")
    for table in TARGET_TABLES:
        if not state["tables"][table]["exists"]:
            raise ValidationError(f"crm.{table} does not exist")
    mismatches = []
    for spec in columns:
        actual = state["tables"][spec["table"]]["columns"].get(spec["column"])
        if actual and not _type_compatible(spec["type"], str(actual["type"]), True):
            mismatches.append(
                f"crm.{spec['table']}.{spec['column']}: {actual['type']} != {spec['type']}"
            )
    if mismatches:
        raise ValidationError(
            f"pre-existing columns have unreviewed types: {mismatches}"
        )
    return state


def _summary(state: dict[str, Any]) -> dict[str, object]:
    return {
        "schemaExists": state["schemaExists"],
        "tableRowCounts": {t: v["rowCount"] for t, v in state["tables"].items()},
        "alignmentColumnsPresentCount": len(state["alignmentColumnsPresent"]),
        "alignmentColumnsMissing": state["alignmentColumnsMissing"],
        "anchorTableExists": state["anchorTableExists"],
        "versionsTableExists": state["versionsTableExists"],
        "versionStamped": state["versionStamped"],
        "legacy": state["legacy"],
    }


def verify(
    connection: Any, before: dict[str, Any], columns: list[dict[str, str]]
) -> dict[str, Any]:
    after = snapshot(connection, columns)
    problems: list[str] = []
    before_missing = set(before["alignmentColumnsMissing"])
    for spec in columns:
        name = f"{spec['table']}.{spec['column']}"
        actual = after["tables"][spec["table"]]["columns"].get(spec["column"])
        if actual is None:
            problems.append(f"column missing: crm.{name}")
            continue
        added = name in before_missing
        if not _type_compatible(spec["type"], str(actual["type"]), not added):
            problems.append(
                f"column type crm.{name}: {actual['type']} != {spec['type']}"
            )
        if added and not actual["nullable"]:
            problems.append(f"column crm.{name} is not NULLable")
    if not after["anchorTableExists"]:
        problems.append("crm.crm_pnr_go_live_anchor is missing")
    else:
        for column, (signature, nullable) in EXPECTED_ANCHOR_COLUMNS.items():
            actual = after["anchorColumns"].get(column)
            if actual is None:
                problems.append(f"anchor column missing: {column}")
            elif actual["type"] != signature or actual["nullable"] != nullable:
                problems.append(
                    f"anchor column {column}: {actual['type']} nullable={actual['nullable']}"
                )
        primary_key = [
            str(row[0])
            for row in connection.cursor()
            .execute(
                """SELECT c.name FROM sys.indexes AS i
                   JOIN sys.index_columns AS ic
                     ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                   JOIN sys.columns AS c
                     ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                   WHERE i.object_id = OBJECT_ID(?, N'U') AND i.is_primary_key = 1""",
                (f"{SCHEMA}.{ANCHOR_TABLE}",),
            )
            .fetchall()
        ]
        if primary_key != ["id"]:
            problems.append(f"anchor primary key is {primary_key}, expected ['id']")
    if not after["versionsTableExists"] or not after["versionStamped"]:
        problems.append(f"schema version {SCHEMA_VERSION} is not stamped")
    if after["legacy"] != before["legacy"]:
        problems.append("legacy crm.crm_pnr_go_live_state changed")
    for table in TARGET_TABLES:
        if after["tables"][table]["rowCount"] != before["tables"][table]["rowCount"]:
            problems.append(f"row count changed for crm.{table}")
    if problems:
        raise RuntimeError(f"post-migration verification failed: {problems}")
    return {
        "after": _summary(after),
        "changes": {
            "addedColumns": sorted(
                before_missing - set(after["alignmentColumnsMissing"])
            ),
            "anchorTableCreated": not before["anchorTableExists"],
            "versionsTableCreated": not before["versionsTableExists"],
            "versionStamped": not before["versionStamped"],
        },
        "legacyUnchanged": True,
        "rowCountsUnchanged": True,
    }


def _run_batch(connection: Any, sql: str) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        # Errors in later statements of a multi-statement batch surface here.
        while cursor.nextset():
            pass
    finally:
        try:
            if _scalar(connection, "SELECT @@TRANCOUNT"):
                connection.cursor().execute("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION")
        except Exception:
            pass


def rollback(
    connection: Any, before: dict[str, Any], columns: list[dict[str, str]]
) -> dict[str, object]:
    """Remove only objects this execution created; never touch pre-existing ones."""
    actions: list[str] = []
    retained: list[str] = []
    try:
        current = snapshot(connection, columns)
    except Exception as exc:
        return {"attempted": False, "error": str(exc)[:500]}
    connection.autocommit = False
    try:
        cursor = connection.cursor()
        if not before["anchorTableExists"] and current["anchorTableExists"]:
            if current["anchorRowCount"] == 0:
                cursor.execute(f"DROP TABLE {SCHEMA}.[{ANCHOR_TABLE}]")
                actions.append(f"dropped crm.{ANCHOR_TABLE}")
            else:
                retained.append(f"crm.{ANCHOR_TABLE} (not empty)")
        if not before["versionStamped"] and current["versionStamped"]:
            cursor.execute(
                f"DELETE FROM {SCHEMA}.[{VERSIONS_TABLE}] WHERE version = ?",
                (SCHEMA_VERSION,),
            )
            actions.append(f"removed version stamp {SCHEMA_VERSION}")
        if not before["versionsTableExists"] and current["versionsTableExists"]:
            if _row_count(connection, VERSIONS_TABLE) == 0:
                cursor.execute(f"DROP TABLE {SCHEMA}.[{VERSIONS_TABLE}]")
                actions.append(f"dropped crm.{VERSIONS_TABLE}")
            else:
                retained.append(f"crm.{VERSIONS_TABLE} (not empty)")
        payroll_before = before.get("payrollEmployeeIdDefault")
        if payroll_before and not payroll_before["default"]["present"]:
            current_default = payroll_employee_evidence(connection)["default"]
            if (
                current_default["present"]
                and current_default["name"] == PAYROLL_ID_DEFAULT_CONSTRAINT
            ):
                cursor.execute(
                    f"ALTER TABLE {SCHEMA}.[{PAYROLL_TABLE}] "
                    f"DROP CONSTRAINT [{PAYROLL_ID_DEFAULT_CONSTRAINT}]"
                )
                actions.append(
                    f"dropped default constraint crm.{PAYROLL_TABLE}.{PAYROLL_ID_DEFAULT_CONSTRAINT}"
                )
        id_defaults_before = before.get("idDefaults")
        if id_defaults_before:
            current_defaults = id_defaults_evidence(connection)
            for table in ID_DEFAULT_TABLES:
                if id_defaults_before["tables"][table]["default"]["present"]:
                    continue
                state = current_defaults["tables"][table]["default"]
                expected = id_default_constraint_name(table)
                if state["present"] and state["name"] == expected:
                    cursor.execute(
                        f"ALTER TABLE {SCHEMA}.[{table}] "
                        f"DROP CONSTRAINT [{expected}]"
                    )
                    actions.append(
                        f"dropped default constraint crm.{table}.{expected}"
                    )
        card_before = before.get("cardPci")
        if card_before:
            for table, name in CARD_PCI_CONSTRAINTS.items():
                if card_before["tables"][table]["constraint"]["present"]:
                    continue
                if _constraint_state(connection, table, name)["present"]:
                    cursor.execute(
                        f"ALTER TABLE {SCHEMA}.[{table}] DROP CONSTRAINT [{name}]"
                    )
                    actions.append(f"dropped constraint crm.{table}.{name}")
        created = set(before["alignmentColumnsMissing"]) - set(
            current["alignmentColumnsMissing"]
        )
        for spec in columns:
            name = f"{spec['table']}.{spec['column']}"
            if name not in created:
                continue
            _require_identifier(spec["table"])
            _require_identifier(spec["column"])
            non_null = _scalar(
                connection,
                f"SELECT COUNT_BIG(*) FROM {SCHEMA}.[{spec['table']}] "
                f"WHERE [{spec['column']}] IS NOT NULL",
            )
            if int(non_null) == 0:
                cursor.execute(
                    f"ALTER TABLE {SCHEMA}.[{spec['table']}] DROP COLUMN [{spec['column']}]"
                )
                actions.append(f"dropped column crm.{name}")
            else:
                retained.append(f"crm.{name} (holds data)")
        connection.commit()
    except Exception as exc:
        connection.rollback()
        return {
            "attempted": True,
            "committed": False,
            "error": str(exc)[:500],
            "plannedActions": actions,
        }
    finally:
        connection.autocommit = True
    return {
        "attempted": True,
        "committed": True,
        "actions": actions,
        "retained": retained,
        "legacyTouched": False,
    }


def oauth_table_evidence(connection: Any, required: bool = False) -> dict[str, object]:
    if not _table_exists(connection, "auth_ephemera"):
        if required:
            raise ValidationError("CRM SQL OAuth table is missing after migration")
        return {"exists": False}
    expected = {
        "scope_sha256": {"type": "char(64)", "nullable": False},
        "kind": {"type": "varchar(16)", "nullable": False},
        "key_sha256": {"type": "char(64)", "nullable": False},
        "payload_json": {"type": "nvarchar(max)", "nullable": False},
        "expires_at": {"type": "datetime2(7)", "nullable": False},
        "created_at": {"type": "datetime2(7)", "nullable": False},
    }
    if _columns(connection, "auth_ephemera") != expected:
        raise ValidationError(
            "Existing CRM SQL OAuth table shape differs from migration 005"
        )
    key = _scalar(
        connection,
        """SELECT STRING_AGG(CONVERT(nvarchar(max), c.name), ',')
        WITHIN GROUP (ORDER BY ic.key_ordinal)
        FROM sys.indexes i JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
        JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
        WHERE i.object_id=OBJECT_ID(N'crm.auth_ephemera') AND i.is_primary_key=1 AND ic.key_ordinal>0""",
    )
    if key != "scope_sha256,kind,key_sha256":
        raise ValidationError("Existing CRM SQL OAuth primary key is not scope-bound")
    checks = _scalar(
        connection,
        """SELECT COUNT_BIG(*) FROM sys.check_constraints
        WHERE parent_object_id=OBJECT_ID(N'crm.auth_ephemera') AND is_disabled=0 AND is_not_trusted=0
        AND name IN (N'CK_crm_auth_ephemera_kind', N'CK_crm_auth_ephemera_payload')""",
    )
    if checks != 2:
        raise ValidationError(
            "Existing CRM SQL OAuth constraints are missing or untrusted"
        )
    return {
        "exists": True,
        "shapeVerified": True,
        "scopeBoundPrimaryKey": True,
        "trustedChecks": True,
    }


def _is_newid_definition(definition: object) -> bool:
    if definition is None:
        return False
    normalized = re.sub(r"[\s()]", "", str(definition)).upper()
    return normalized == "NEWID"


def payroll_employee_evidence(connection: Any) -> dict[str, Any]:
    """Read-only proof of the payroll id generation contract and row stability."""
    if not _table_exists(connection, PAYROLL_TABLE):
        raise ValidationError(f"crm.{PAYROLL_TABLE} does not exist")
    columns = _columns(connection, PAYROLL_TABLE)
    id_column = columns.get("id")
    if id_column is None:
        raise ValidationError(f"crm.{PAYROLL_TABLE}.id does not exist")
    cursor = connection.cursor()
    cursor.execute(
        """SELECT dc.name, dc.definition
           FROM sys.default_constraints AS dc
           JOIN sys.columns AS c
             ON c.object_id = dc.parent_object_id
            AND c.column_id = dc.parent_column_id
           WHERE dc.parent_object_id = OBJECT_ID(?, N'U') AND c.name = N'id'""",
        (f"{SCHEMA}.{PAYROLL_TABLE}",),
    )
    default_row = cursor.fetchone()
    cursor.execute(
        """SELECT c.name FROM sys.indexes AS i
           JOIN sys.index_columns AS ic
             ON ic.object_id = i.object_id AND ic.index_id = i.index_id
           JOIN sys.columns AS c
             ON c.object_id = ic.object_id AND c.column_id = ic.column_id
           WHERE i.object_id = OBJECT_ID(?, N'U') AND i.is_primary_key = 1
           ORDER BY ic.key_ordinal""",
        (f"{SCHEMA}.{PAYROLL_TABLE}",),
    )
    primary_key = [str(row[0]) for row in cursor.fetchall()]
    cursor.execute(
        f"SELECT COUNT_BIG(*), CHECKSUM_AGG(BINARY_CHECKSUM(CONVERT(nvarchar(36), id))) "
        f"FROM {SCHEMA}.[{PAYROLL_TABLE}]"
    )
    row_count, id_checksum = cursor.fetchone()
    definition = None if default_row is None else str(default_row[1])
    return {
        "exists": True,
        "rowCount": int(row_count),
        "idChecksum": None if id_checksum is None else int(id_checksum),
        "idColumn": {
            "type": id_column["type"],
            "nullable": id_column["nullable"],
        },
        "primaryKeyColumns": primary_key,
        "default": {
            "present": default_row is not None,
            "name": None if default_row is None else str(default_row[0]),
            "definition": definition,
            "isNewId": _is_newid_definition(definition),
        },
    }


def verify_payroll_employee_id_default(
    connection: Any, before: dict[str, Any]
) -> dict[str, Any]:
    after = payroll_employee_evidence(connection)
    problems: list[str] = []
    if after["idColumn"] != {"type": "uniqueidentifier", "nullable": False}:
        problems.append(f"payroll id column shape is {after['idColumn']}")
    if after["primaryKeyColumns"] != ["id"]:
        problems.append(
            f"payroll primary key is {after['primaryKeyColumns']}, expected ['id']"
        )
    default = after["default"]
    if not (default["present"] and default["isNewId"]):
        problems.append("payroll id NEWID default is absent or unreviewed")
    for key in ("rowCount", "idChecksum"):
        if after[key] != before[key]:
            problems.append(f"payroll employee {key} changed")
    if problems:
        raise RuntimeError(f"payroll id default verification failed: {problems}")
    return {
        "after": after,
        "constraintCreated": bool(
            not before["default"]["present"] and default["present"]
        ),
        "constraintName": default["name"],
        "rowsUnchanged": True,
        "idsUnchanged": True,
    }


def id_defaults_evidence(connection: Any) -> dict[str, Any]:
    """Read-only proof of the crm id NEWID default contract and row stability."""
    tables: dict[str, Any] = {}
    for table in ID_DEFAULT_TABLES:
        _require_identifier(table)
        if not _table_exists(connection, table):
            raise ValidationError(f"crm.{table} does not exist")
        columns = _columns(connection, table)
        id_column = columns.get("id")
        if id_column is None:
            raise ValidationError(f"crm.{table}.id does not exist")
        cursor = connection.cursor()
        cursor.execute(
            """SELECT dc.name, dc.definition
               FROM sys.default_constraints AS dc
               JOIN sys.columns AS c
                 ON c.object_id = dc.parent_object_id
                AND c.column_id = dc.parent_column_id
               WHERE dc.parent_object_id = OBJECT_ID(?, N'U') AND c.name = N'id'""",
            (f"{SCHEMA}.{table}",),
        )
        default_row = cursor.fetchone()
        cursor.execute(
            f"SELECT COUNT_BIG(*), "
            f"CHECKSUM_AGG(BINARY_CHECKSUM(CONVERT(nvarchar(36), id))) "
            f"FROM {SCHEMA}.[{table}]"
        )
        row_count, id_checksum = cursor.fetchone()
        definition = None if default_row is None else str(default_row[1])
        tables[table] = {
            "rowCount": int(row_count),
            "idChecksum": None if id_checksum is None else int(id_checksum),
            "idColumn": {
                "type": id_column["type"],
                "nullable": id_column["nullable"],
            },
            "default": {
                "present": default_row is not None,
                "name": None if default_row is None else str(default_row[0]),
                "definition": definition,
                "isNewId": _is_newid_definition(definition),
            },
        }
    return {"tables": tables}


def verify_id_defaults(
    connection: Any, before: dict[str, Any]
) -> dict[str, Any]:
    after = id_defaults_evidence(connection)
    problems: list[str] = []
    created: list[str] = []
    for table in ID_DEFAULT_TABLES:
        state = after["tables"][table]
        prior = before["tables"][table]
        if state["idColumn"].get("type") != "uniqueidentifier":
            problems.append(f"crm.{table}.id type is {state['idColumn']}")
        default = state["default"]
        if not (default["present"] and default["isNewId"]):
            problems.append(f"crm.{table}.id NEWID default is absent or unreviewed")
        elif not prior["default"]["present"]:
            created.append(table)
        for key in ("rowCount", "idChecksum"):
            if state[key] != prior[key]:
                problems.append(f"crm.{table} {key} changed")
    if problems:
        raise RuntimeError(f"crm id default verification failed: {problems}")
    return {
        "after": after,
        "constraintsCreated": sorted(created),
        "rowsUnchanged": True,
        "idsUnchanged": True,
    }


def execute_migrations(
    connection: Any, migrations: dict[str, object], before: dict[str, Any]
) -> dict[str, Any]:
    columns = migrations["columns"]  # type: ignore[assignment]
    if _scalar(connection, "SELECT @@TRANCOUNT"):
        raise RuntimeError("connection has an open transaction; refusing to migrate")
    try:
        _run_batch(connection, str(migrations["sql002"]))
        _run_batch(connection, str(migrations["sql004"]))
        _run_batch(connection, str(migrations["sql008"]))
        _run_batch(connection, str(migrations["sql009"]))
        verification = verify(connection, before, columns)  # type: ignore[arg-type]
        verification["payrollEmployeeIdDefault"] = verify_payroll_employee_id_default(
            connection, before["payrollEmployeeIdDefault"]
        )
        verification["idDefaults"] = verify_id_defaults(
            connection, before["idDefaults"]
        )
        if "sql005" in migrations:
            _run_batch(connection, str(migrations["sql005"]))
            verification["oauthEphemera"] = oauth_table_evidence(
                connection, required=True
            )
        if "sql007" in migrations:
            _run_batch(connection, str(migrations["sql007"]))
            verification["cardPci"] = verify_card_pci(connection, before["cardPci"])
        return verification
    except Exception as exc:
        raise ExecutionFailed(str(exc), rollback(connection, before, columns)) from exc  # type: ignore[arg-type]


ConnectFactory = Callable[[str, str], tuple[Any, Any]]


_UPDATE_STATEMENT_RE = re.compile(
    r"^UPDATE\s+crm\.(?P<table>\w+)\s+SET\s+(?P<assignments>.*?)"
    r"(?:\s+FROM\s|\s+WHERE\s|$)",
    re.IGNORECASE | re.DOTALL,
)
_ASSIGNED_COLUMN_RE = re.compile(r"(?:^|,)\s*(\w+)\s*=(?!=)")


def inspect_card_pci_migration(root: Path) -> str:
    """Static checks: 007 may only null card_cvv / truncate card_number and add the two CHECKs."""
    sql = _read_sql(root / MIGRATION_007_PATH)
    code = _strip_comments(sql)
    upper = code.upper()
    if _GO_RE.search(code):
        raise ValidationError("migration 007 contains a GO batch separator")
    for token in ("DROP ", "DELETE ", "TRUNCATE ", "MERGE ", "INSERT "):
        if token in upper:
            raise ValidationError(f"migration 007 contains forbidden {token.strip()}")
    if "SET XACT_ABORT ON" not in upper or "COMMIT TRANSACTION" not in upper:
        raise ValidationError("migration 007 must be XACT_ABORT transactional")
    for table, name in CARD_PCI_CONSTRAINTS.items():
        if name not in code or f"crm.{table}" not in code:
            raise ValidationError(
                f"migration 007 does not add reviewed constraint {name}"
            )
    updates = 0
    for statement in code.split(";"):
        stripped = statement.strip()
        if not re.match(r"UPDATE\b", stripped, re.IGNORECASE):
            continue
        match = _UPDATE_STATEMENT_RE.match(stripped)
        if not match or match.group("table") not in CARD_PCI_CONSTRAINTS:
            raise ValidationError(
                "migration 007 updates a table outside the CRM card scope"
            )
        assigned = set(_ASSIGNED_COLUMN_RE.findall(match.group("assignments")))
        if not assigned or assigned - CARD_PCI_ASSIGNABLE_COLUMNS:
            raise ValidationError(
                f"migration 007 assigns columns outside {sorted(CARD_PCI_ASSIGNABLE_COLUMNS)}"
            )
        updates += 1
    if updates != len(re.findall(r"\bUPDATE\s", upper)):
        raise ValidationError(
            "migration 007 contains an UPDATE that is not a standalone statement"
        )
    return sql


def _constraint_state(connection: Any, table: str, name: str) -> dict[str, bool]:
    cursor = connection.cursor()
    cursor.execute(
        "SELECT is_disabled, is_not_trusted FROM sys.check_constraints "
        "WHERE name = ? AND parent_object_id = OBJECT_ID(?, N'U')",
        (name, f"{SCHEMA}.{table}"),
    )
    row = cursor.fetchone()
    if row is None:
        return {"present": False, "enabled": False, "trusted": False}
    return {"present": True, "enabled": not bool(row[0]), "trusted": not bool(row[1])}


def card_pci_evidence(connection: Any) -> dict[str, Any]:
    """Read-only: residual CVV / full-PAN counts, row counts and constraint state."""
    tables: dict[str, Any] = {}
    missing_permissions: list[str] = []
    for table, name in CARD_PCI_CONSTRAINTS.items():
        _require_identifier(table)
        if not _table_exists(connection, table):
            raise ValidationError(f"crm.{table} does not exist")
        if (
            _scalar(
                connection,
                "SELECT HAS_PERMS_BY_NAME(?, N'OBJECT', N'UPDATE')",
                (f"{SCHEMA}.{table}",),
            )
            != 1
        ):
            missing_permissions.append(f"UPDATE ON OBJECT::crm.{table}")
        cursor = connection.cursor()
        cursor.execute(
            f"SELECT COUNT_BIG(*), "
            f"COALESCE(SUM(CASE WHEN t.card_cvv IS NOT NULL THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN n.pan NOT LIKE '%[^0-9]%' "
            f"AND LEN(n.pan) BETWEEN 13 AND 19 THEN 1 ELSE 0 END), 0) "
            f"FROM {SCHEMA}.[{table}] AS t "
            f"CROSS APPLY (SELECT REPLACE(REPLACE(t.card_number, ' ', ''), '-', '') AS pan) AS n"
        )
        row_count, cvv_rows, full_pan_rows = cursor.fetchone()
        tables[table] = {
            "rowCount": int(row_count),
            "cvvRows": int(cvv_rows),
            "fullPanRows": int(full_pan_rows),
            "constraint": _constraint_state(connection, table, name),
        }
    if missing_permissions:
        raise MissingPermissionError(
            f"MISSING_PERMISSION: principal lacks {missing_permissions}",
            {"required": missing_permissions},
        )
    residual = sum(t["cvvRows"] + t["fullPanRows"] for t in tables.values())
    return {"tables": tables, "residualSensitiveRows": residual}


def verify_card_pci(connection: Any, before: dict[str, Any]) -> dict[str, Any]:
    after = card_pci_evidence(connection)
    problems: list[str] = []
    for table, state in after["tables"].items():
        constraint = state["constraint"]
        if not (
            constraint["present"] and constraint["enabled"] and constraint["trusted"]
        ):
            problems.append(f"constraint on crm.{table} missing, disabled or untrusted")
        if state["rowCount"] != before["tables"][table]["rowCount"]:
            problems.append(f"row count changed for crm.{table}")
    if after["residualSensitiveRows"]:
        problems.append("CVV or full PAN rows remain")
    if problems:
        raise RuntimeError(f"card PCI constraint verification failed: {problems}")
    return {
        "after": after,
        "constraintsCreated": sorted(
            CARD_PCI_CONSTRAINTS[t]
            for t, state in before["tables"].items()
            if not state["constraint"]["present"]
        ),
        "rowCountsUnchanged": True,
    }


def run(
    params: object,
    root: Path,
    correlation_id: str,
    connect: ConnectFactory | None = None,
) -> tuple[int, dict]:
    try:
        config = validate_parameters(params, root)
        migrations = inspect_migrations(root)
        if config["includeOauthEphemera"]:
            sql005 = _read_sql(root / MIGRATION_005_PATH)
            upper = _strip_comments(sql005).upper()
            if _GO_RE.search(sql005) or any(
                token in upper for token in FORBIDDEN_MIGRATION_TOKENS
            ):
                raise ValidationError(
                    "OAuth migration must be additive and contain no GO separators"
                )
            if (
                "CREATE TABLE CRM.AUTH_EPHEMERA" not in upper
                or "SET XACT_ABORT ON" not in upper
            ):
                raise ValidationError(
                    "OAuth migration does not create the reviewed table transactionally"
                )
            migrations["sql005"] = sql005
        if config["includeCardPciConstraints"]:
            migrations["sql007"] = inspect_card_pci_migration(root)
    except (OSError, UnicodeDecodeError, ValidationError) as exc:
        return 4, emit(
            "FAIL",
            correlation_id,
            str(exc),
            result="REJECTED",
            errorCode=getattr(exc, "error_code", "VALIDATION_FAILED"),
        )
    mode = "EXECUTE" if config["execute"] else "DRY_RUN"
    columns = migrations["columns"]
    factory = connect or _connect
    try:
        connection, credential = factory(config["sqlServer"], config["database"])
    except ValidationError as exc:
        return 4, emit(
            "FAIL",
            correlation_id,
            str(exc),
            result="REJECTED",
            mode=mode,
            errorCode=exc.error_code,
        )
    except Exception as exc:
        return 5, emit(
            "FAIL",
            correlation_id,
            "CRM Azure SQL connection failed",
            result="FAILED",
            mode=mode,
            errorCode="CONNECTION_FAILED",
            error=str(exc)[:2000],
        )
    try:
        try:
            target = verify_target(connection, config["sqlServer"], config["database"])
            access = check_permissions(connection)
            before = preflight(connection, columns)  # type: ignore[arg-type]
            before["payrollEmployeeIdDefault"] = payroll_employee_evidence(connection)
            before["idDefaults"] = id_defaults_evidence(connection)
            if config["includeOauthEphemera"]:
                before["oauthEphemera"] = oauth_table_evidence(connection)
            if config["includeCardPciConstraints"]:
                before["cardPci"] = card_pci_evidence(connection)
        except MissingPermissionError as exc:
            return 4, emit(
                "FAIL",
                correlation_id,
                str(exc),
                result="REJECTED",
                mode=mode,
                errorCode=exc.error_code,
                access=exc.evidence,
            )
        except ValidationError as exc:
            return 4, emit(
                "FAIL",
                correlation_id,
                str(exc),
                result="REJECTED",
                mode=mode,
                errorCode=exc.error_code,
            )
        common = {
            "mode": mode,
            "target": target,
            "access": access,
            "migrationHashes": config["hashes"],
            "before": _summary(before),
        }
        common["payrollEmployeeIdDefaultBefore"] = before["payrollEmployeeIdDefault"]
        common["idDefaultsBefore"] = before["idDefaults"]
        if config["includeOauthEphemera"]:
            common["oauthEphemeraBefore"] = before["oauthEphemera"]
        if config["includeCardPciConstraints"]:
            common["cardPciBefore"] = before["cardPci"]
            # This runbook adds constraints only; it never rewrites card data.
            if before["cardPci"]["residualSensitiveRows"] and config["execute"]:
                return 4, emit(
                    "FAIL",
                    correlation_id,
                    "CVV or full PAN rows present; remediate card data before adding constraints",
                    result="REJECTED",
                    errorCode=ResidualCardDataError.error_code,
                    **common,
                )
        if not config["execute"]:
            return 0, emit(
                "PASS",
                correlation_id,
                "CRM schema alignment dry-run preflight completed; no changes made",
                result="COMPLETED",
                **common,
            )
        try:
            verification = execute_migrations(connection, migrations, before)
        except ExecutionFailed as exc:
            return 5, emit(
                "FAIL",
                correlation_id,
                "CRM schema alignment failed; rollback of created objects attempted",
                result="FAILED",
                error=str(exc)[:2000],
                rollback=exc.rollback,
                **common,
            )
        applied = ["002", "004", "008", "009"]
        if config["includeOauthEphemera"]:
            applied.append("005")
        if config["includeCardPciConstraints"]:
            applied.append("007")
        return 0, emit(
            "PASS",
            correlation_id,
            f"CRM migrations {', '.join(applied)} applied and verified",
            result="COMPLETED",
            verification=verification,
            **common,
        )
    except Exception as exc:
        return 5, emit(
            "FAIL",
            correlation_id,
            "CRM schema alignment preflight failed",
            result="FAILED",
            mode=mode,
            error=str(exc)[:2000],
        )
    finally:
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
    raise SystemExit(main())
