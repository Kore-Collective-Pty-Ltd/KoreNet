# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Governed additive PCF state schema preparation; no grants, import or rollout."""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct
from typing import Any
from uuid import UUID

RUNBOOK_ID = "RB-PCF-STATE-SCHEMA-PREPARE-001"
ACTION = "PREPARE_PCF_OPERATIONAL_STATE_SCHEMA"
SERVER = "korenet-sql-san-prod.database.windows.net"
DATABASE = "KoreNetProd"
MIGRATION = Path("services/payment-confirmation-fabric/pcf/migrations/20261012_operational_state_v1.sql")
TABLES = ("StateRecords", "StateHistory")


class ValidationError(ValueError):
    pass


def validate_context() -> tuple[str, str, bool]:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        parsed = UUID(correlation)
    except ValueError as error:
        raise ValidationError("UUID v4 correlation ID required") from error
    if parsed.version != 4:
        raise ValidationError("UUID v4 correlation ID required")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise ValidationError("Runbook ID mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}":
        raise ValidationError("Confirmation phrase mismatch")
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise ValidationError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict) or set(parameters) - {"schemaSha256", "executionIntentObject", "execute"}:
        raise ValidationError("Unexpected schema preparation parameters")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or set(intent) != {"runbookId", "requestedAction", "movesMoney", "setsCustomerVisible"}:
        raise ValidationError("Explicit schema-only execution intent required")
    if (intent["runbookId"] != RUNBOOK_ID or intent["requestedAction"] != ACTION
            or intent["movesMoney"] is not False or intent["setsCustomerVisible"] is not False):
        raise ValidationError("Schema-only execution intent mismatch")
    digest = parameters.get("schemaSha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValidationError("Approved schema SHA-256 required")
    execute = parameters.get("execute", False)
    if type(execute) is not bool:
        raise ValidationError("execute must be boolean")
    return correlation, digest, execute


def schema_body(root: Path, expected_hash: str) -> str:
    raw = (root / MIGRATION).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValidationError("Bundled PCF schema hash mismatch")
    text = raw.decode("utf-8").replace("\r\n", "\n").strip()
    prefix, suffix = "SET XACT_ABORT ON;\nBEGIN TRANSACTION;\n", "\nCOMMIT TRANSACTION;"
    if not text.startswith(prefix) or not text.endswith(suffix):
        raise ValidationError("Unexpected PCF migration transaction wrapper")
    return text[len(prefix):-len(suffix)]


def connect_sql():
    import pyodbc
    from azure.identity import DefaultAzureCredential

    credentials = DefaultAzureCredential(exclude_interactive_browser_credential=True,
        exclude_environment_credential=bool(os.environ.get("AZURE_FEDERATED_TOKEN_FILE")))
    try:
        raw = credentials.get_token("https://database.windows.net/.default").token.encode("utf-16-le")
        drivers = pyodbc.drivers()
        driver = next((name for name in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
                       if name in drivers), None)
        if driver is None:
            raise ValidationError("Microsoft SQL Server ODBC driver required")
        connection = pyodbc.connect(
            f"Driver={{{driver}}};Server=tcp:{SERVER},1433;Database={DATABASE};"
            "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;",
            attrs_before={1256: struct.pack("<I", len(raw)) + raw}, autocommit=False, timeout=30,
        )
        connection.timeout = 30
        return connection
    finally:
        credentials.close()


def verify_schema(connection: Any) -> None:
    expected = {
        (table, name): (kind, size, False)
        for table in TABLES
        for name, kind, size in (
            ("TenantId", "nvarchar", 256), ("Domain", "varchar", 32),
            ("RecordId", "nvarchar", 512), ("Version", "bigint", 8),
            ("Payload", "nvarchar", -1),
        )
    }
    expected.update({("StateHistory", name): (kind, size, False) for name, kind, size in (
        ("OperationId", "varchar", 128), ("CorrelationId", "nvarchar", 512),
        ("PayloadHash", "char", 64), ("RecordedAt", "datetimeoffset", 10),
    )})
    rows = connection.cursor().execute(
        "SELECT t.name,c.name,y.name,c.max_length,c.is_nullable,c.collation_name,c.scale "
        "FROM sys.tables t JOIN sys.columns c ON c.object_id=t.object_id "
        "JOIN sys.types y ON y.user_type_id=c.user_type_id "
        "WHERE t.schema_id=SCHEMA_ID(N'pcf') AND t.name IN ('StateRecords','StateHistory')"
    ).fetchall()
    observed = {(row[0], row[1]): (row[2], row[3], bool(row[4])) for row in rows}
    if observed != expected:
        raise ValidationError("PCF state schema columns are missing or incompatible")
    if any(row[5] != "Latin1_General_100_BIN2" for row in rows if row[1] in ("TenantId", "RecordId")):
        raise ValidationError("PCF state key collation mismatch")
    if any(row[6] != 7 for row in rows if row[1] == "RecordedAt"):
        raise ValidationError("PCF state history timestamp precision mismatch")
    keys = connection.cursor().execute(
        "SELECT t.name,i.is_primary_key,STRING_AGG(CONVERT(nvarchar(max),c.name),',') "
        "WITHIN GROUP (ORDER BY ic.key_ordinal) FROM sys.tables t "
        "JOIN sys.indexes i ON i.object_id=t.object_id "
        "JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id "
        "JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id "
        "WHERE t.schema_id=SCHEMA_ID(N'pcf') AND t.name IN ('StateRecords','StateHistory') "
        "AND i.is_unique=1 AND i.is_disabled=0 AND i.has_filter=0 AND ic.key_ordinal>0 "
        "GROUP BY t.name,i.index_id,i.is_primary_key"
    ).fetchall()
    required = {("StateRecords", True, "TenantId,Domain,RecordId"),
                ("StateHistory", True, "TenantId,Domain,RecordId,Version"),
                ("StateHistory", False, "TenantId,Domain,OperationId")}
    if not required.issubset({(row[0], bool(row[1]), row[2]) for row in keys}):
        raise ValidationError("PCF state tenant/version/operation uniqueness is missing")


def execute(root: Path, expected_hash: str, apply: bool, connect=connect_sql) -> dict[str, Any]:
    body = schema_body(root, expected_hash)
    with closing(connect()) as connection:
        try:
            row = connection.cursor().execute(
                "SELECT DB_NAME(),SCHEMA_ID(N'pcf'),"
                "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','VIEW DEFINITION'),"
                "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE TABLE'),"
                "HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE SCHEMA'),"
                "HAS_PERMS_BY_NAME(N'pcf','SCHEMA','ALTER')"
            ).fetchone()
            if not row or row[0] != DATABASE:
                raise ValidationError("PCF preparation database identity mismatch")
            if row[2] != 1 or row[3] != 1 or (row[4] != 1 if row[1] is None else row[5] != 1):
                raise ValidationError("PCF schema preparation permissions are missing")
            if not apply:
                connection.rollback()
                return {"mode": "DRY_RUN", "schemaSha256": expected_hash,
                        "database": DATABASE, "tables": list(TABLES), "schemaPrepared": False}
            connection.cursor().execute("SET XACT_ABORT ON; SET NOCOUNT ON;")
            connection.cursor().execute(body)
            verify_schema(connection)
            connection.commit()
            return {"mode": "EXECUTE", "database": DATABASE, "schemaSha256": expected_hash,
                    "schemaPrepared": True, "writerProvisioned": False, "dataImported": False,
                    "tenantSelected": False, "deployed": False}
        except Exception:
            connection.rollback()
            raise


def main() -> int:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        correlation, digest, apply = validate_context()
        result = execute(Path(__file__).resolve().parents[1], digest, apply)
        status, code, reason = "COMPLETED", 0, "PCF schema preparation finished"
    except Exception as error:
        result = {"errorType": type(error).__name__, "requiresStateReconciliation": True}
        if error.args and isinstance(error.args[0], str) and re.fullmatch(r"[A-Z0-9]{5}", error.args[0]):
            result["sqlState"] = error.args[0]
        status, code = "FAILED", 1
        reason = str(error) if isinstance(error, ValidationError) else "PCF schema preparation failed; inspect correlated diagnostics"
    print(json.dumps({"eventType": "pcf.state.schema.preparation", "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID, "source": RUNBOOK_ID, "correlationId": correlation,
        "causationId": correlation, "severity": "HIGH" if code else "LOW", "status": status,
        "reason": reason, "movesMoney": False, "setsCustomerVisible": False, **result}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())