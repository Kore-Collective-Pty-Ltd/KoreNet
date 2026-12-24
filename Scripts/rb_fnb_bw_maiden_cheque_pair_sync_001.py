#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Repair and complete the FNB BW Maiden cheque account onboarding.

The account is paired to a locked XXX-currency placeholder vault and has no
linked_bank_accounts row. This repoints the pairing at the real ZAR vault and
creates the missing link, atomically. No balance is written or moved.
"""
import json
import os
import sys
from datetime import datetime, timezone

import psycopg2

RUNBOOK_ID = "RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001"
VAULT_ID = "FNB-ZAR-VAULT-BW-MAIDEN-631431"
ACCOUNT_NUMBER = "63143136273"
PAIRING_ID = "PAIR-FNB-BWM-63143136273"
LINK_ID = "LINK-FNB-BW-MAIDEN-63143136273"
KORE_ID = "KORE-COLLECTIVE-PTY-LTD"
BANK_NAME = "First National Bank"
SWIFT_CODE = "FIRNZAJJ"
CURRENCY = "ZAR"
JURISDICTION = "SARB"
ACCOUNT_HOLDER = "BW Maiden"
ROLE = "CHEQUE"

# The only pairing this runbook is permitted to retire. Anything else means a
# real pairing exists and the operation must abort rather than clobber it.
PLACEHOLDER_VAULT_ID = "VAULT-FNB-KORE-ENT-F4562EB3-98FD"
PLACEHOLDER_CURRENCY = "XXX"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def resolve_connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    raw = _sql_connstr_opt(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail("connection string is not an Azure SQL connection string; PostgreSQL is retired")
    return raw


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


def main() -> None:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT",
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected.items()):
        fail("executionIntentObject mismatch")
    if parameters.get("execute") is not True:
        print(json.dumps({"status": "DRY_RUN", "runbookId": RUNBOOK_ID}))
        return

    supplied = {
        "vaultId": VAULT_ID,
        "accountNumber": ACCOUNT_NUMBER,
        "accountHolder": ACCOUNT_HOLDER,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "currency": CURRENCY,
    }
    for key, expected_value in supplied.items():
        if parameters.get(key) != expected_value:
            fail(f"{key} must equal the fixed approved value")
    if parameters.get("routingNumber", "") != "" or parameters.get("iban", "") != "":
        fail("routingNumber and iban must remain empty until bank-issued values are supplied")

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                'LOCK TABLE public."BankAccountPairings", public.linked_bank_accounts '
                'IN SHARE ROW EXCLUSIVE MODE'
            )

            cursor.execute(
                'SELECT "Currency", "IsLocked", "Balance" FROM public."Vaults" WHERE "Id" = %s FOR SHARE',
                (VAULT_ID,),
            )
            vault = cursor.fetchone()
            if not vault or (vault[0], vault[1]) != (CURRENCY, False):
                fail("target vault is absent, locked, or not ZAR")
            balance_before = vault[2]

            cursor.execute(
                'SELECT [Id], [VaultId], [AccountNumber] FROM fabric.[BankAccountPairings] '
                'WHERE [AccountNumber] LIKE ?',
                (_digits_like(ACCOUNT_NUMBER),),
            )
            existing = [
                (row[0], row[1]) for row in cursor.fetchall() if _digits(row[2]) == ACCOUNT_NUMBER
            ]
            stale = [row for row in existing if row[1] not in (VAULT_ID, PLACEHOLDER_VAULT_ID)]
            if stale:
                fail("account is paired to an unexpected vault; refusing to clobber")

            placeholder_ids = [row[0] for row in existing if row[1] == PLACEHOLDER_VAULT_ID]
            if placeholder_ids:
                cursor.execute(VAULT_SHARE_SQL, (PLACEHOLDER_VAULT_ID,))
                placeholder = _row(cursor.fetchone())
                if not placeholder or placeholder[0] != PLACEHOLDER_CURRENCY \
                        or placeholder[1] is not True or not _is_zero(placeholder[2]):
                    fail("placeholder vault does not match the expected empty-placeholder shape")
                # One JSON array parameter replaces PostgreSQL's ``= ANY(text[])``.
                cursor.execute(
                    'UPDATE fabric.[BankAccountPairings] SET [IsActive] = 0, [LastModified] = ? '
                    f'WHERE [Id] {_BIN} IN (SELECT [value] FROM OPENJSON(?))',
                    (now.replace(tzinfo=None), json.dumps(placeholder_ids)),
                )

            cursor.execute(
                "SELECT vault_id FROM public.linked_bank_accounts "
                "WHERE regexp_replace(COALESCE(account_number, ''), '\\D', '', 'g') = %s",
                (ACCOUNT_NUMBER,),
            )
            conflicting_links = {row[0] for row in cursor.fetchall()} - {VAULT_ID}
            if conflicting_links:
                fail("account is already linked to a different vault")

            cursor.execute(
                PAIRING_MERGE_SQL,
                (PAIRING_ID, VAULT_ID, BANK_NAME, SWIFT_CODE, ACCOUNT_NUMBER,
                 'bryan@korenet.cloud', JURISDICTION,
                 now.replace(tzinfo=None), now.replace(tzinfo=None)),
            )
            cursor.execute(
                LINK_MERGE_SQL,
                (LINK_ID, VAULT_ID, KORE_ID, ROLE, ACCOUNT_HOLDER, BANK_NAME, SWIFT_CODE,
                 ACCOUNT_NUMBER, CURRENCY, JURISDICTION, now.replace(tzinfo=None), 'bryan@korenet.cloud'),
            )

            cursor.execute(
                'SELECT [Id],[VaultId],[SwiftCode],RIGHT([AccountNumber],4),[IsActive],[LedgerSyncEnabled] '
                f'FROM fabric.[BankAccountPairings] WHERE [Id] {_BIN} = ?',
                (PAIRING_ID,),
            )
            pairing = cursor.fetchone()
            cursor.execute(
                'SELECT [id],[vault_id],[kore_id],[swift_code],RIGHT([account_number],4),[currency],'
                '[available_balance],[pending_balance],[is_reconciled] '
                f'FROM fabric.[linked_bank_accounts] WHERE [id] {_BIN} = ?',
                (LINK_ID,),
            )
            link = _row(cursor.fetchone())
            if pairing != (PAIRING_ID, VAULT_ID, SWIFT_CODE, '6273', True, True) \
                    or not link or link[:6] != (LINK_ID, VAULT_ID, KORE_ID, SWIFT_CODE, '6273', CURRENCY):
                fail("post-write verification failed")
            if link[6] != '0' or link[7] != '0' or link[8] is not False:
                fail("link row must carry zero balances and remain unreconciled")

            cursor.execute(f'SELECT [Balance] FROM fabric.[Vaults] WHERE [Id] {_BIN} = ?', (VAULT_ID,))
            if _row(cursor.fetchone())[0] != balance_before:
                fail("vault balance changed; aborting")

            cursor.execute(
                'SELECT COUNT(*) FROM fabric.[BankAccountPairings] '
                f'WHERE [VaultId] {_BIN} = ? AND [IsActive] = 1',
                (PLACEHOLDER_VAULT_ID,),
            )
            if cursor.fetchone()[0] != 0:
                fail("placeholder pairing is still active")
        connection.commit()

    print(json.dumps({
        "status": "COMPLETED_LOCAL",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "pairingId": PAIRING_ID,
        "linkedAccountId": LINK_ID,
        "vaultId": VAULT_ID,
        "accountEnding": "6273",
        "currency": CURRENCY,
        "retiredPlaceholderPairings": len(placeholder_ids),
        "availableBalance": "0",
        "pendingBalance": "0",
        "isReconciled": False,
        "movesMoney": False,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
