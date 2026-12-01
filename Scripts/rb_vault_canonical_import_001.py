#!/usr/bin/env python3
"""Import referenced missing vaults as locked, zero-balance canonical records."""

from __future__ import annotations

import json
import os
import pathlib as _sqle_plib
import sys as _sqle_sys
from datetime import datetime, timezone
from typing import Any

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-VAULT-CANONICAL-IMPORT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "IMPORT_MISSING_CANONICAL_VAULTS_ZERO_BALANCE"

INVENTORY_SQL = r"""
WITH refs AS (
    SELECT l.vault_id, NULLIF(l.currency, '') currency,
           NULLIF(l.kore_id, '') owner_ref,
           COALESCE(NULLIF(l.account_name, ''), NULLIF(l.bank_name, '')) display_name,
           'UNIFIED_LINK' source_kind
      FROM dbo.linked_bank_accounts l WHERE l.vault_id IS NOT NULL
    UNION ALL
    SELECT p."VaultId", NULL, NULL, NULLIF(p."BankName", ''), 'BANK_PAIRING'
      FROM dbo."BankAccountPairings" p WHERE p."VaultId" IS NOT NULL
    UNION ALL
    SELECT n.vault_id, NULLIF(n.currency, ''), NULL,
           COALESCE(NULLIF(n.account_role, ''), NULLIF(n.bank_name, '')), 'NOSTRO'
      FROM dbo.nostro_accounts n WHERE n.vault_id IS NOT NULL
), missing AS (
    SELECT r.* FROM refs r
     WHERE NOT EXISTS (SELECT 1 FROM dbo."Vaults" v WHERE v."Id" = r.vault_id)
), grouped AS (
    SELECT vault_id,
           CASE WHEN count(DISTINCT currency) = 1 THEN min(currency) ELSE 'XXX' END currency,
           CASE WHEN count(DISTINCT owner_ref) = 1 THEN min(owner_ref) ELSE '' END owner_id,
           COALESCE(min(display_name), vault_id) vault_name,
           count(*) reference_count,
           count(DISTINCT currency) currency_count,
           count(DISTINCT owner_ref) owner_count
      FROM missing GROUP BY vault_id
), kinds AS (
    SELECT DISTINCT vault_id, source_kind FROM missing
)
SELECT g.vault_id, g.currency, g.owner_id, g.vault_name,
       (SELECT STRING_AGG(k2.source_kind, ',')
                  WITHIN GROUP (ORDER BY k2.source_kind)
          FROM kinds k2 WHERE k2.vault_id = g.vault_id) sources,
       g.reference_count, g.currency_count, g.owner_count
  FROM grouped g ORDER BY g.vault_id
"""

INSERT_VAULT_SQL = r"""
MERGE dbo."Vaults" WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS "Id") AS src ON tgt."Id" = src."Id"
WHEN NOT MATCHED THEN INSERT (
    "Id", "OwnerId", "Balance", "VaultType", "OrganizationType",
    "IsPayLockXVault", "MultiSigThreshold", "AuthorizedSigners",
    "WeeklyLimit", "DailyLimit", "PerTxLimit", "RegulatoryComplianceLevel",
    "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency",
    "VaultName", "PairedWallets", "IssuedCards", "IntegrationTags"
) VALUES (
    src."Id", ?, 0, ?, 0, 0, 1, '{}', 0, 0, 0, 'QUARANTINED',
    SYSUTCDATETIME(), SYSUTCDATETIME(), ?, 1, ?, ?, '{}', '{}', ?
);
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO dbo."VaultBalances"
    ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT v."Id", COALESCE(NULLIF(v."Currency", ''), 'XXX'), 0, 0, SYSUTCDATETIME()
  FROM dbo."Vaults" v
 WHERE NOT EXISTS (
       SELECT 1 FROM dbo."VaultBalances" b WITH (UPDLOCK, HOLDLOCK)
        WHERE b."VaultId" = v."Id")
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.canonical.import",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsNonZeroBalance": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(correlation_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        fail(correlation_id, "runbook parameters must be an object")
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    return parameters.get("execute") is True


def vault_type(vault_id: str) -> int:
    value = vault_id.upper()
    if "PERPETUAL" in value:
        return 5
    if "SOVEREIGN" in value:
        return 3
    if "TREASURY" in value or "INSTITUTIONAL" in value:
        return 2
    return 0


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    connection_string = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
    if not connection_string:
        fail(correlation_id, "KORENET_SQL_CONNECTION_STRING is required")
    try:
        import pyodbc  # noqa: F401
    except ImportError as exc:
        fail(correlation_id, "pyodbc is required", error=str(exc))

    with _sql_connect(connection_string) as connection:
        connection.set_session(
            isolation_level="SERIALIZABLE", readonly=not should_execute
        )
        with connection.cursor() as cursor:
            cursor.execute(INVENTORY_SQL)
            columns = [column[0] for column in cursor.description]
            inventory = [dict(zip(columns, row)) for row in cursor.fetchall()]
            cursor.execute(
                """SELECT count(*) FROM dbo."Vaults" v
                               WHERE NOT EXISTS (SELECT 1 FROM dbo."VaultBalances" b
                                                 WHERE b."VaultId" = v."Id")"""
            )
            missing_balances_before = cursor.fetchone()[0]
            if not should_execute:
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "import plan generated",
                    missingVaults=len(inventory),
                    quarantinedCurrency=sum(
                        row["currency"] == "XXX" for row in inventory
                    ),
                    missingBalanceRows=missing_balances_before,
                    inventory=inventory,
                )
                connection.rollback()
                return

            imported_ids = []
            for row in inventory:
                audit = json.dumps(
                    {
                        "event": "CANONICAL_VAULT_IMPORTED_ZERO_BALANCE",
                        "correlationId": correlation_id,
                        "sources": row["sources"],
                        "referenceCount": row["reference_count"],
                        "currencyEvidenceCount": row["currency_count"],
                        "ownerEvidenceCount": row["owner_count"],
                    },
                    separators=(",", ":"),
                )
                tags = ["canonical-import", "zero-balance", "locked"]
                tags.extend(row["sources"].lower().split(","))
                if row["currency"] == "XXX":
                    tags.append("quarantined-currency")
                cursor.execute(
                    INSERT_VAULT_SQL,
                    (
                        row["vault_id"],
                        row["owner_id"],
                        vault_type(row["vault_id"]),
                        audit,
                        row["currency"],
                        row["vault_name"],
                        json.dumps(tags),
                    ),
                )
                if cursor.rowcount == 1:
                    imported_ids.append(row["vault_id"])

            cursor.execute(INSERT_BALANCE_SQL)
            inserted_balances = cursor.rowcount
            cursor.execute(
                """SELECT count(*) FROM dbo."Vaults" v
                               WHERE NOT EXISTS (SELECT 1 FROM dbo."VaultBalances" b
                                                 WHERE b."VaultId" = v."Id")"""
            )
            missing_balances_after = cursor.fetchone()[0]
            cursor.execute(
                """SELECT count(*) FROM dbo."VaultBalances" b
                                JOIN dbo."Vaults" v ON v."Id" = b."VaultId"
                               WHERE (b."AvailableBalance" <> 0 OR b."ReservedBalance" <> 0)
                                 AND ISJSON(v."IntegrationTags") = 1
                                 AND EXISTS (SELECT 1 FROM OPENJSON(v."IntegrationTags") j
                                             WHERE j.value = 'canonical-import')"""
            )
            nonzero_imported = cursor.fetchone()[0]
            cursor.execute(INVENTORY_SQL)
            unresolved_references = len(cursor.fetchall())
            if missing_balances_after or nonzero_imported or unresolved_references:
                connection.rollback()
                fail(
                    correlation_id,
                    "post-import invariant failed",
                    missingBalanceRows=missing_balances_after,
                    nonZeroImportedBalances=nonzero_imported,
                    unresolvedReferences=unresolved_references,
                )
            connection.commit()
            emit(
                "COMPLETED",
                correlation_id,
                "canonical vault import committed",
                importedVaults=len(imported_ids),
                insertedBalanceRows=inserted_balances,
                quarantinedCurrency=sum(row["currency"] == "XXX" for row in inventory),
                missingBalanceRows=0,
                unresolvedReferences=0,
            )


if __name__ == "__main__":
    run()
