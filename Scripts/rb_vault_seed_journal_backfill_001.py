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

Fail-closed:
- runbook id + confirmation phrase + executionIntentObject are enforced
- execute=false runs SERIALIZABLE-readonly and emits the plan only
- rows are idempotent: account_id / entry_id dedupe via NOT EXISTS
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

RUNBOOK_ID = "RB-VAULT-SEED-JOURNAL-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_VAULT_SEED_JOURNAL_ENTRIES"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

# vault_id columns in the ledger schema are varchar(34) — vaults with longer
# identifiers cannot be keyed and are reported as schema-excluded rather than
# silently truncated (widening is a separate governed migration).
LEDGER_VAULT_ID_MAX = 34

GAP_SQL = rf"""
SELECT b."VaultId", b."Currency", b."AvailableBalance"
  FROM public."VaultBalances" b
 WHERE b."AvailableBalance" <> 0
   AND length(b."VaultId") <= {LEDGER_VAULT_ID_MAX}
   AND NOT EXISTS (SELECT 1 FROM ledger.ledger_entries le
                    WHERE le.vault_id = b."VaultId" AND le.entry_type = 'CREDIT')
 ORDER BY b."VaultId"
"""

OVERRUN_SQL = rf"""
SELECT b."VaultId", b."Currency", b."AvailableBalance"
  FROM public."VaultBalances" b
 WHERE b."AvailableBalance" <> 0
   AND length(b."VaultId") > {LEDGER_VAULT_ID_MAX}
 ORDER BY b."VaultId"
"""

INSERT_ACCOUNT_SQL = r"""
INSERT INTO ledger.ledger_accounts (
    id, account_id, account_type, account_name, currency,
    balance_cents, available_balance_cents, pending_balance_cents,
    status, owner_id, vault_id, kore_id, metadata, created_at, updated_at
) SELECT gen_random_uuid(), %s, %s, %s, %s, %s, %s, 0,
         'ACTIVE', NULL, %s, NULL, %s::jsonb, NOW(), NOW()
 WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts a
                    WHERE a.account_id = %s)
"""

INSERT_ENTRY_SQL = r"""
INSERT INTO ledger.ledger_entries (
    id, entry_id, account_id, entry_type, amount_cents, currency,
    balance_after_cents, description, reference_id, transaction_id,
    vault_id, kore_id, metadata, created_at
) SELECT gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s::jsonb, NOW()
 WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries le
                    WHERE le.entry_id = %s)
"""

# Coverage is checked against the planned gap set only — a concurrent writer
# adding a new non-zero balance mid-transaction must not trip the invariant
# (it lands in the next run's gap instead).
COVERAGE_SQL = rf"""
SELECT count(*) FROM public."VaultBalances" b
 WHERE b."VaultId" = ANY(%s)
   AND NOT EXISTS (SELECT 1 FROM ledger.ledger_entries le
                    WHERE le.vault_id = b."VaultId" AND le.entry_type = 'CREDIT')
"""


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


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    connection_string = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
    if not connection_string:
        fail(correlation_id, "KORENET_PG_CONNECTION_STRING is required")
    try:
        import psycopg2
    except ImportError as exc:
        fail(correlation_id, "psycopg2 is required", error=str(exc))

    with psycopg2.connect(connection_string) as connection:
        connection.set_session(
            isolation_level="SERIALIZABLE", readonly=not should_execute
        )
        with connection.cursor() as cursor:
            cursor.execute(GAP_SQL)
            gap = [
                {"vaultId": v, "currency": c, "amount": str(a)}
                for v, c, a in cursor.fetchall()
            ]
            cursor.execute(OVERRUN_SQL)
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
                cursor.execute(
                    INSERT_ACCOUNT_SQL,
                    (
                        acct, "SEED_SOURCE",
                        f"Declared seed funding provenance {ccy}",
                        ccy, 0, 0, None, json.dumps(meta), acct,
                    ),
                )
                accounts_created += cursor.rowcount

            entries_posted = 0
            for row in gap:
                vault_id, ccy = row["vaultId"], row["currency"] or "XXX"
                amount_cents = cents(row["amount"])
                vault_acct = f"VAULT-{vault_id}"
                src_acct = f"SEED-SOURCE-{ccy}"
                cursor.execute(
                    INSERT_ACCOUNT_SQL,
                    (
                        vault_acct, "VAULT",
                        f"Vault ledger account {vault_id}",
                        ccy, amount_cents, amount_cents, vault_id,
                        json.dumps(meta), vault_acct,
                    ),
                )
                accounts_created += cursor.rowcount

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
                entries_posted += cursor.rowcount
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
                entries_posted += cursor.rowcount

            cursor.execute(COVERAGE_SQL, ([r["vaultId"] for r in gap],))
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


if __name__ == "__main__":
    run()
