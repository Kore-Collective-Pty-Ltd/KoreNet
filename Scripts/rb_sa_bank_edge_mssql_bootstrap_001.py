#!/usr/bin/env python3
"""Governed Entra-principal bootstrap for seven SA observer Azure SQL databases.

MSSQL conversion of the retired PostgreSQL bootstrap. Per bank it creates the
approved logical database (if absent), an Entra database user pinned to the
managed-identity client ID (``CREATE USER ... WITH SID, TYPE = E``), an
append-only ``observer.observation_events`` ledger, and SELECT/INSERT grants
with DENY UPDATE/DELETE (append-only enforced by permission, no trigger).
"""

from __future__ import annotations

import json
import os
import re
import struct
import uuid
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-SA-BANK-EDGE-MSSQL-BOOTSTRAP-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
HOST_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.database\.windows\.net$"
)
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
SAFE_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{2,62}$")
SQL_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_@#-]{0,127}$")
PLACEHOLDER_RE = re.compile(
    r"placeholder|replace|changeme|example|pending|thisisatestvalue",
    re.I,
)
BANKS = {
    "absa": ("edge_ledger_absa", "edge-absa-observer"),
    "standard_bank": ("edge_ledger_standard_bank", "edge-standard-bank-observer"),
    "fnb": ("edge_ledger_fnb", "edge-fnb-observer"),
    "capitec": ("edge_ledger_capitec", "edge-capitec-observer"),
    "investec": ("edge_ledger_investec", "edge-investec-observer"),
    "nedbank": ("edge_ledger_nedbank", "edge-nedbank-observer"),
    "bidvest": ("edge_ledger_bidvest", "edge-bidvest-observer"),
}


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.mssql.bootstrap",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "bankInstructionSent": False,
                "passwordAuthenticationUsed": False,
                **extra,
            },
            indent=2,
        )
    )


def _quote_ident(name: str) -> str:
    if not SQL_IDENTIFIER_RE.fullmatch(name):
        raise ValidationError(f"unsafe SQL identifier: {name!r}")
    return f"[{name}]"


def _guid_to_sid_literal(client_id: str) -> str:
    """Managed-identity client ID -> SQL Server binary SID literal
    (little-endian). Azure SQL matches ``idtyp=app`` access tokens to
    ``WITH SID`` users via the token's ``appid`` claim, which carries the
    managed identity's client ID — not its principal/object ID."""
    return "0x" + uuid.UUID(client_id).bytes_le.hex()


def validate_parameters(
    params: object,
) -> tuple[str, dict[str, dict[str, str]], bool]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")

    host = params.get("sqlServer")
    if not isinstance(host, str) or not HOST_RE.fullmatch(host.strip()):
        raise ValidationError("sqlServer must be an Azure SQL FQDN")
    identities = params.get("identities")
    if not isinstance(identities, dict) or set(identities) != set(BANKS):
        raise ValidationError(
            "identities must contain exactly the seven approved bank slugs"
        )

    required = {"database", "roleName", "clientId"}
    validated: dict[str, dict[str, str]] = {}
    for bank, identity in identities.items():
        if not isinstance(identity, dict) or set(identity) != required:
            raise ValidationError(
                f"{bank} identity must contain exactly {sorted(required)}"
            )
        values = {
            key: value.strip()
            for key, value in identity.items()
            if isinstance(value, str)
        }
        if set(values) != required or any(not value for value in values.values()):
            raise ValidationError(f"{bank} identity values must be non-empty strings")

        expected_database, expected_role = BANKS[bank]
        if values["database"] != expected_database:
            raise ValidationError(
                f"{bank} database does not match the approved mapping"
            )
        if values["roleName"] != expected_role or not SAFE_NAME_RE.fullmatch(
            values["roleName"]
        ):
            raise ValidationError(
                f"{bank} roleName does not match the approved mapping"
            )
        if not GUID_RE.fullmatch(values["clientId"]):
            raise ValidationError(f"{bank} clientId is not a GUID")
        validated[bank] = values

    return host.strip(), validated, params.get("execute") is True


def _token_struct(credential: Any) -> bytes:
    token = credential.get_token(TOKEN_SCOPE).token
    raw = token.encode("utf-16-le")
    return struct.pack(f"<I{len(raw)}s", len(raw), raw)


def _connect(
    server: str, database: str, credential: Any, autocommit: bool = False
):
    import pyodbc

    attrs = {_SQL_COPT_SS_ACCESS_TOKEN: _token_struct(credential)}
    conn_str = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=15;"
    )
    return pyodbc.connect(conn_str, attrs_before=attrs, autocommit=autocommit)


def _ensure_database(admin_connection: Any, database: str) -> str:
    ident = _quote_ident(database)
    cur = admin_connection.cursor()
    cur.execute("SELECT name FROM sys.databases WHERE name = ?", (database,))
    if cur.fetchone() is not None:
        return "EXISTING"
    cur.execute(f"CREATE DATABASE {ident}")
    return "CREATED"


def _ensure_principal(connection: Any, role_name: str, client_id: str) -> str:
    ident = _quote_ident(role_name)
    expected_sid = _guid_to_sid_literal(client_id)
    cur = connection.cursor()
    cur.execute(
        "SELECT CONVERT(varchar(258), sid, 1) FROM sys.database_principals "
        "WHERE name = ?",
        (role_name,),
    )
    row = cur.fetchone()
    if row is None:
        cur.execute(f"CREATE USER {ident} WITH SID = {expected_sid}, TYPE = E")
        return "CREATED"
    if row[0].lower() != expected_sid.lower():
        cur.execute(f"DROP USER {ident}")
        cur.execute(f"CREATE USER {ident} WITH SID = {expected_sid}, TYPE = E")
        return "REMEDIATED"
    return "EXISTING"


def _ensure_observer_schema(connection: Any, role_name: str) -> str:
    ident = _quote_ident(role_name)
    cur = connection.cursor()
    cur.execute(
        "IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'observer') "
        "EXEC(N'CREATE SCHEMA [observer] AUTHORIZATION [dbo]')"
    )
    cur.execute(
        """
        IF OBJECT_ID(N'observer.observation_events', N'U') IS NULL
        CREATE TABLE observer.observation_events (
            event_id char(64) NOT NULL,
            correlation_id nvarchar(128) NOT NULL,
            causation_id nvarchar(128) NOT NULL,
            event_type nvarchar(128) NOT NULL,
            bank_code nvarchar(32) NOT NULL,
            observed_at datetimeoffset NOT NULL,
            payload nvarchar(max) NOT NULL,
            payload_sha256 char(64) NOT NULL,
            created_at datetimeoffset NOT NULL
                CONSTRAINT df_observation_events_created_at
                DEFAULT SYSDATETIMEOFFSET(),
            CONSTRAINT pk_observation_events PRIMARY KEY (event_id),
            CONSTRAINT chk_observation_events_event_id_sha256
                CHECK (LEN(event_id) = 64 AND event_id NOT LIKE '%[^0-9a-f]%'),
            CONSTRAINT chk_observation_events_payload_sha256
                CHECK (LEN(payload_sha256) = 64
                       AND payload_sha256 NOT LIKE '%[^0-9a-f]%'),
            CONSTRAINT chk_observation_events_payload_json
                CHECK (ISJSON(payload) = 1)
        )
        """
    )
    cur.execute(
        """
        IF NOT EXISTS (
            SELECT 1 FROM sys.indexes
            WHERE name = N'ix_observation_events_observed_at'
              AND object_id = OBJECT_ID(N'observer.observation_events')
        )
        CREATE INDEX ix_observation_events_observed_at
        ON observer.observation_events (observed_at DESC)
        """
    )
    # Append-only: object-level grants plus explicit DENY on mutation.
    # DENY overrides GRANT, so the role can append/read but never mutate.
    cur.execute(f"DENY UPDATE, DELETE ON OBJECT::observer.observation_events TO {ident}")
    cur.execute(f"GRANT SELECT, INSERT ON OBJECT::observer.observation_events TO {ident}")

    cur.execute(
        """
        SELECT dp.class_desc, dp.permission_name, dp.state_desc
        FROM sys.database_permissions dp
        JOIN sys.database_principals pr ON pr.principal_id = dp.grantee_principal_id
        WHERE pr.name = ?
          AND dp.major_id = OBJECT_ID(N'observer.observation_events')
        """,
        (role_name,),
    )
    permissions = {(row[1], row[2]) for row in cur.fetchall()}
    for needed in (("SELECT", "GRANT"), ("INSERT", "GRANT"), ("UPDATE", "DENY"), ("DELETE", "DENY")):
        if needed not in permissions:
            raise RuntimeError(
                f"observer grants incomplete for {role_name}: missing {needed}"
            )
    return "VERIFIED"


def bootstrap(
    host: str,
    identities: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    from azure.identity import DefaultAzureCredential

    kwargs = (
        {"exclude_environment_credential": True}
        if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
        else {}
    )
    credential = DefaultAzureCredential(
        exclude_interactive_browser_credential=True, **kwargs
    )
    try:
        evidence: list[dict[str, str]] = []
        admin_connection = _connect(
            host, "master", credential, autocommit=True
        )
        try:
            for bank, identity in identities.items():
                database_status = _ensure_database(
                    admin_connection, identity["database"]
                )

                database_connection = _connect(
                    host, identity["database"], credential
                )
                try:
                    principal_status = _ensure_principal(
                        database_connection,
                        identity["roleName"],
                        identity["clientId"],
                    )
                    schema_status = _ensure_observer_schema(
                        database_connection,
                        identity["roleName"],
                    )
                    database_connection.commit()
                finally:
                    database_connection.close()

                evidence.append(
                    {
                        "bank": bank,
                        "database": identity["database"],
                        "roleName": identity["roleName"],
                        "clientId": identity["clientId"],
                        "databaseStatus": database_status,
                        "principalStatus": principal_status,
                        "schemaStatus": schema_status,
                    }
                )
        finally:
            admin_connection.close()

        return evidence
    finally:
        credential.close()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3

    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        host, identities, execute = validate_parameters(params)
    except (json.JSONDecodeError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4

    plan = [
        {
            "bank": bank,
            "database": identity["database"],
            "roleName": identity["roleName"],
            "clientId": identity["clientId"],
            "schema": "observer",
        }
        for bank, identity in identities.items()
    ]
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Seven-bank Azure SQL principal bootstrap dry-run completed",
            mode="DRY_RUN",
            sqlServer=host,
            plan=plan,
        )
        return 0

    try:
        evidence = bootstrap(host, identities)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Azure SQL principal bootstrap failed; rerun idempotently after remediation",
            error=str(exc)[:2000],
        )
        return 5

    emit(
        "COMPLETED",
        correlation_id,
        "Seven-bank Azure SQL principals and schemas verified",
        mode="EXECUTE",
        evidence=evidence,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
