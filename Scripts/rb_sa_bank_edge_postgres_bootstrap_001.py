#!/usr/bin/env python3
"""Governed Entra-principal bootstrap for seven SA observer PostgreSQL databases."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TOKEN_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"
HOST_RE = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+" r"postgres\.database\.azure\.com$"
)
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
SAFE_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{2,62}$")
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
                "eventType": "bank.edge.postgres.bootstrap",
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


def validate_parameters(
    params: object,
) -> tuple[str, str, dict[str, dict[str, str]], bool]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")

    host = params.get("postgresHost")
    admin_username = params.get("postgresAdminUsername")
    identities = params.get("identities")
    if not isinstance(host, str) or not HOST_RE.fullmatch(host):
        raise ValidationError("postgresHost must be an Azure PostgreSQL FQDN")
    if (
        not isinstance(admin_username, str)
        or not admin_username.strip()
        or PLACEHOLDER_RE.search(admin_username)
    ):
        raise ValidationError("postgresAdminUsername must be verified input")
    if not isinstance(identities, dict) or set(identities) != set(BANKS):
        raise ValidationError(
            "identities must contain exactly the seven approved bank slugs"
        )

    required = {"database", "roleName", "objectId"}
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
        if not GUID_RE.fullmatch(values["objectId"]):
            raise ValidationError(f"{bank} objectId is not a GUID")
        validated[bank] = values

    return host, admin_username.strip(), validated, params.get("execute") is True


def _connect(host: str, database: str, username: str, token: str):
    import psycopg2

    return psycopg2.connect(
        host=host,
        port=5432,
        dbname=database,
        user=username,
        password=token,
        sslmode="verify-full",
        # "system" tells libpq to use the operating system CA bundle so
        # hostname verification works against Azure Database for PostgreSQL
        # without pinning a local CA file.
        sslrootcert="system",
        connect_timeout=10,
        application_name="korenet-sa-bank-edge-postgres-bootstrap",
    )


def _ensure_principal(
    connection: Any,
    role_name: str,
    object_id: str,
) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT rolname, objectid
            FROM pg_catalog.pgaadauth_list_principals(false)
            WHERE rolname = %s
            """,
            (role_name,),
        )
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                """
                SELECT pg_catalog.pgaadauth_create_principal_with_oid(
                    %s, %s, 'service', false, false
                )
                """,
                (role_name, object_id),
            )
            return "CREATED"
        if str(row[1]).lower() != object_id.lower():
            raise RuntimeError(
                f"PostgreSQL role {role_name} is mapped to a different Entra object"
            )
        return "EXISTING"


def _ensure_database_schema(
    connection: Any,
    database: str,
    role_name: str,
) -> str:
    from psycopg2 import sql

    with connection.cursor() as cursor:
        cursor.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(role_name)
            )
        )
        cursor.execute("CREATE SCHEMA IF NOT EXISTS observer")
        cursor.execute("ALTER SCHEMA observer OWNER TO CURRENT_USER")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS observer.observation_events (
                event_id character(64) PRIMARY KEY,
                correlation_id text NOT NULL,
                causation_id text NOT NULL,
                event_type text NOT NULL,
                bank_code text NOT NULL,
                observed_at timestamp with time zone NOT NULL,
                payload jsonb NOT NULL,
                payload_sha256 character(64) NOT NULL,
                created_at timestamp with time zone NOT NULL DEFAULT now(),
                CONSTRAINT observation_events_event_id_sha256
                    CHECK (event_id ~ '^[0-9a-f]{64}$'),
                CONSTRAINT observation_events_payload_sha256
                    CHECK (payload_sha256 ~ '^[0-9a-f]{64}$')
            )
            """
        )
        cursor.execute("ALTER TABLE observer.observation_events OWNER TO CURRENT_USER")
        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION observer.reject_observation_mutation()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $function$
            BEGIN
                RAISE EXCEPTION 'observation_events is append-only';
            END;
            $function$
            """
        )
        cursor.execute(
            """
            DO $block$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_catalog.pg_trigger
                    WHERE tgname = 'observation_events_reject_mutation'
                      AND tgrelid = 'observer.observation_events'::regclass
                ) THEN
                    CREATE TRIGGER observation_events_reject_mutation
                    BEFORE UPDATE OR DELETE ON observer.observation_events
                    FOR EACH ROW
                    EXECUTE FUNCTION observer.reject_observation_mutation();
                END IF;
            END;
            $block$
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_observation_events_observed_at
            ON observer.observation_events (observed_at DESC)
            """
        )
        cursor.execute(
            """
            SELECT schema_owner.rolname, table_owner.rolname
            FROM pg_catalog.pg_namespace AS namespace
            JOIN pg_catalog.pg_roles AS schema_owner
              ON schema_owner.oid = namespace.nspowner
            JOIN pg_catalog.pg_class AS relation
              ON relation.relnamespace = namespace.oid
             AND relation.relname = 'observation_events'
            JOIN pg_catalog.pg_roles AS table_owner
              ON table_owner.oid = relation.relowner
            WHERE namespace.nspname = 'observer'
            """
        )
        row = cursor.fetchone()
        if row is None or role_name in row:
            raise RuntimeError(
                f"append-only observer objects in {database} have an unsafe owner"
            )
        cursor.execute(
            sql.SQL("REVOKE ALL ON SCHEMA observer FROM PUBLIC, {}").format(
                sql.Identifier(role_name)
            )
        )
        cursor.execute(
            sql.SQL(
                "REVOKE ALL ON TABLE observer.observation_events FROM PUBLIC, {}"
            ).format(sql.Identifier(role_name))
        )
        cursor.execute(
            sql.SQL("GRANT USAGE ON SCHEMA observer TO {}").format(
                sql.Identifier(role_name)
            )
        )
        cursor.execute(
            sql.SQL(
                "GRANT SELECT, INSERT ON TABLE observer.observation_events TO {}"
            ).format(sql.Identifier(role_name))
        )
        return "VERIFIED"


def bootstrap(
    host: str,
    admin_username: str,
    identities: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    from azure.identity import DefaultAzureCredential

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(TOKEN_SCOPE).token
        evidence: list[dict[str, str]] = []

        with _connect(host, "postgres", admin_username, token) as admin_connection:
            for bank, identity in identities.items():
                principal_status = _ensure_principal(
                    admin_connection,
                    identity["roleName"],
                    identity["objectId"],
                )
                admin_connection.commit()

                with _connect(
                    host,
                    identity["database"],
                    admin_username,
                    token,
                ) as database_connection:
                    schema_status = _ensure_database_schema(
                        database_connection,
                        identity["database"],
                        identity["roleName"],
                    )
                    database_connection.commit()

                evidence.append(
                    {
                        "bank": bank,
                        "database": identity["database"],
                        "roleName": identity["roleName"],
                        "objectId": identity["objectId"],
                        "principalStatus": principal_status,
                        "schemaStatus": schema_status,
                    }
                )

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
        host, admin_username, identities, execute = validate_parameters(params)
    except (json.JSONDecodeError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4

    plan = [
        {
            "bank": bank,
            "database": identity["database"],
            "roleName": identity["roleName"],
            "objectId": identity["objectId"],
            "schema": "observer",
        }
        for bank, identity in identities.items()
    ]
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Seven-bank PostgreSQL principal bootstrap dry-run completed",
            mode="DRY_RUN",
            postgresHost=host,
            plan=plan,
        )
        return 0

    try:
        evidence = bootstrap(host, admin_username, identities)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "PostgreSQL principal bootstrap failed; rerun idempotently after remediation",
            error=str(exc)[:2000],
        )
        return 5

    emit(
        "COMPLETED",
        correlation_id,
        "Seven-bank PostgreSQL principals and schemas verified",
        mode="EXECUTE",
        evidence=evidence,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
