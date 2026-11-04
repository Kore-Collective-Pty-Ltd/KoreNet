#!/usr/bin/env python3
"""Backfill ledger journal entries matching prior vault seed credits.

RB-VAULT-SEED-JOURNAL-BACKFILL-001 — for every vault that carries a non-zero
declared balance with no coverage in ledger.ledger_entries, posts a balanced
double-entry pair:

    DR  SEED-SOURCE-<ccy>   (declared-seed provenance account)
    CR  VAULT-<vaultId>     (the vault's ledger account)

The entries record INTERNAL declared balances only. They are marked
UNVERIFIED_AT_BANK — they are bookkeeping of credits previously declared at
seed/hydration time, never a claim of bank-side settlement. No vault balance
is altered; the journal mirrors what already exists.

Post-cutover port (2026-10-06): writes go to the MSSQL authority via
Scripts/korenet_mssql.py (Azure AD token / workload identity). Accounts are
recorded in the canonical post-cutover model — ledger.accounts +
ledger.account_balances snapshot — since ledger.ledger_accounts was not
carried into the consolidated Azure SQL schema. Entries post to
ledger.ledger_entries exactly as before.

Fail-closed:
- runbook id + confirmation phrase + executionIntentObject are enforced
- execute=false reads and emits the plan only (no writes)
- rows are idempotent: account_code / entry_id dedupe via NOT EXISTS
- after execute, invariant checks (every non-zero balance has a CREDIT leg)
  roll the transaction back if unmet
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RUNBOOK_ID = "RB-VAULT-SEED-JOURNAL-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_VAULT_SEED_JOURNAL_ENTRIES"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

# vault_id column in ledger.ledger_entries is nvarchar(64) in the MSSQL
# schema — vaults with longer identifiers cannot be keyed and are reported as
# schema-excluded rather than silently truncated.
LEDGER_VAULT_ID_MAX = 64

GAP_SQL = r"""
SELECT b.[VaultId], b.[Currency], b.[AvailableBalance]
  FROM [fabric].[VaultBalances] b
 WHERE b.[AvailableBalance] <> 0
   AND LEN(b.[VaultId]) <= ?
   AND NOT EXISTS (SELECT 1 FROM [ledger].[ledger_entries] le
                    WHERE le.[vault_id] = b.[VaultId] AND le.[entry_type] = 'CREDIT')
 ORDER BY b.[VaultId]
"""

OVERRUN_SQL = r"""
SELECT b.[VaultId], b.[Currency], b.[AvailableBalance]
  FROM [fabric].[VaultBalances] b
 WHERE b.[AvailableBalance] <> 0
   AND LEN(b.[VaultId]) > ?
 ORDER BY b.[VaultId]
"""

# Canonical post-cutover account registry. purpose is nvarchar(16) so the
# account_type label is mapped through PURPOSE_MAP (fail-closed on overflow).
INSERT_ACCOUNT_SQL = r"""
INSERT INTO [ledger].[accounts] (
    [account_code], [account_name], [purpose], [currency],
    [kore_id], [beneficial_owner], [is_active], [opened_at]
) SELECT ?, ?, ?, ?, NULL, ?, 1, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[accounts] a
                    WHERE a.[account_code] = ?)
"""

# Declared-balance snapshot so the account's seeded balance is visible in the
# canonical balance model (one row per run per account; idempotent on
# (account_id, balance_date)).
INSERT_BALANCE_SQL = r"""
INSERT INTO [ledger].[account_balances] (
    [id], [account_id], [balance_date], [opening_balance_cents],
    [closing_balance_cents], [total_credits_cents], [total_debits_cents],
    [transaction_count], [created_at]
) SELECT NEWID(), ?, CAST(SYSUTCDATETIME() AS date), 0, ?, ?, 0, 1, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[account_balances] ab
                    WHERE ab.[account_id] = ?
                      AND ab.[balance_date] = CAST(SYSUTCDATETIME() AS date))
"""

INSERT_ENTRY_SQL = r"""
INSERT INTO [ledger].[ledger_entries] (
    [id], [entry_id], [account_id], [entry_type], [amount_cents], [currency],
    [balance_after_cents], [description], [reference_id], [transaction_id],
    [vault_id], [kore_id], [metadata], [created_at]
) SELECT NEWID(), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[ledger_entries] le
                    WHERE le.[entry_id] = ?)
"""

# purpose labels <= 16 chars (ledger.accounts.purpose is nvarchar(16)).
PURPOSE_MAP = {
    "VAULT": "VAULT",
    "SEED_SOURCE": "SEED_SOURCE",
    "SEED_PROVENANCE": "SEED_PROVENANCE",
    "MIGRATED_SOURCE": "MIGRATED_SRC",
    "MASTER_VAULT_REPAIR": "MASTER_REPAIR",
}


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.seed.journal.backfill",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "mutatesLedger": True,
                "dataAuthority": "mssql-azure-sql",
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


def cents(amount: Any) -> int:
    # Declared balances are whole-currency or 2dp; journal is integer cents.
    return int(round(float(amount) * 100))


def purpose(account_type: str) -> str:
    mapped = PURPOSE_MAP.get(account_type, account_type)
    if len(mapped) > 16:
        raise ValueError(f"purpose '{mapped}' exceeds ledger.accounts.purpose nvarchar(16)")
    return mapped


def insert_account(cursor, acct: str, account_type: str, name: str,
                   ccy: str, vault_id: Any, meta: str) -> int:
    cursor.execute(
        INSERT_ACCOUNT_SQL,
        (acct, name, purpose(account_type), ccy,
         f"vault:{vault_id}" if vault_id else None, acct),
    )
    return cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0


def insert_balance(cursor, acct: str, closing_cents: int, credits_cents: int) -> int:
    cursor.execute(INSERT_BALANCE_SQL, (acct, closing_cents, credits_cents, acct))
    return cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    try:
        import korenet_mssql
    except ImportError as exc:
        fail(correlation_id, "korenet_mssql is required", error=str(exc))

    connection = korenet_mssql.connect()
    connection.autocommit = False
    try:
        cursor = connection.cursor()
        cursor.execute(GAP_SQL, (LEDGER_VAULT_ID_MAX,))
        gap = [
            {"vaultId": v, "currency": c, "amount": str(a)}
            for v, c, a in cursor.fetchall()
        ]
        cursor.execute(OVERRUN_SQL, (LEDGER_VAULT_ID_MAX,))
        overrun = [
            {"vaultId": v, "currency": c, "amount": str(a)}
            for v, c, a in cursor.fetchall()
        ]
        currencies = sorted({row["currency"] or "XXX" for row in gap})

        if not should_execute:
            emit(
                "DRY_RUN",
                correlation_id,
                "journal backfill plan generated",
                vaultsNeedingEntries=len(gap),
                currencies=currencies,
                plannedEntries=len(gap) * 2,
                plannedAccounts=len(gap) + len(currencies),
                schemaExcluded=len(overrun),
                schemaExcludedVaults=overrun,
                gap=gap[:200],
            )
            connection.rollback()
            return

        meta = {
            "backfill": "SEED-JOURNAL-20260928",
            "evidence": "declared seed balance; UNVERIFIED_AT_BANK",
            "correlationId": correlation_id,
            "runbookId": RUNBOOK_ID,
        }

        accounts_created = 0
        for ccy in currencies:
            acct = f"SEED-SOURCE-{ccy}"
            accounts_created += insert_account(
                cursor, acct, "SEED_SOURCE",
                f"Declared seed funding provenance {ccy}",
                ccy, None, json.dumps(meta),
            )

        entries_posted = 0
        for row in gap:
            vault_id, ccy = row["vaultId"], row["currency"] or "XXX"
            amount_cents = cents(row["amount"])
            vault_acct = f"VAULT-{vault_id}"
            src_acct = f"SEED-SOURCE-{ccy}"
            if insert_account(
                cursor, vault_acct, "VAULT",
                f"Vault ledger account {vault_id}",
                ccy, vault_id, json.dumps(meta),
            ):
                accounts_created += 1
                insert_balance(cursor, vault_acct, amount_cents, amount_cents)

            tx_id = f"SEED-JE-{vault_id}"
            cursor.execute(
                INSERT_ENTRY_SQL,
                (
                    f"{tx_id}-D", src_acct, "DEBIT", amount_cents, ccy,
                    -amount_cents,
                    f"Declared seed funding leg for {vault_id} — UNVERIFIED_AT_BANK",
                    "SEED-JOURNAL-BACKFILL-20260928", tx_id, vault_id,
                    json.dumps(meta), f"{tx_id}-D",
                ),
            )
            entries_posted += max(cursor.rowcount, 0)
            cursor.execute(
                INSERT_ENTRY_SQL,
                (
                    f"{tx_id}-C", vault_acct, "CREDIT", amount_cents, ccy,
                    amount_cents,
                    f"Seed credit journal backfill for {vault_id} — UNVERIFIED_AT_BANK",
                    "SEED-JOURNAL-BACKFILL-20260928", tx_id, vault_id,
                    json.dumps(meta), f"{tx_id}-C",
                ),
            )
            entries_posted += max(cursor.rowcount, 0)

        # Coverage check against the planned gap set only — a concurrent
        # writer's new non-zero balance must not trip the invariant (it lands
        # in the next run's gap instead).
        if gap:
            placeholders = ", ".join("?" for _ in gap)
            cursor.execute(
                f"SELECT count(*) FROM [fabric].[VaultBalances] b "
                f"WHERE b.[VaultId] IN ({placeholders}) "
                f"AND NOT EXISTS (SELECT 1 FROM [ledger].[ledger_entries] le "
                f"WHERE le.[vault_id] = b.[VaultId] AND le.[entry_type] = 'CREDIT')",
                tuple(r["vaultId"] for r in gap),
            )
            uncovered = cursor.fetchone()[0]
            if uncovered:
                connection.rollback()
                fail(
                    correlation_id,
                    "post-backfill invariant failed",
                    vaultsStillUncovered=uncovered,
                )
        connection.commit()

        out = {
            "runbook": RUNBOOK_ID,
            "correlationId": correlation_id,
            "mode": "EXECUTE",
            "dataAuthority": "mssql-azure-sql",
            "vaultsBackfilled": len(gap),
            "journalEntriesPosted": entries_posted,
            "accountsCreated": accounts_created,
            "schemaExcluded": len(overrun),
            "schemaExcludedVaults": [r["vaultId"] for r in overrun],
            "currencies": currencies,
            "emittedAt": datetime.now(timezone.utc).isoformat(),
        }
        blob = json.dumps(out, indent=2)
        print(blob)
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(blob.encode()).hexdigest()
        (EVIDENCE_DIR / f"{digest}.json").write_text(blob)
        print(f"[evidence] {digest}", file=sys.stderr)
    except SystemExit:
        raise
    except Exception as exc:
        connection.rollback()
        fail(correlation_id, "backfill failed, rolled back", error=str(exc))
    finally:
        connection.close()


if __name__ == "__main__":
    run()
