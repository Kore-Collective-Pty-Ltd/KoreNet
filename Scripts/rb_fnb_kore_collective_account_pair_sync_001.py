#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

import json
import os
import re
import sys
from contextlib import closing
from datetime import datetime, timezone

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt  # noqa: E402

RUNBOOK_ID = "RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001"
VAULT_ID = "FNB-ZAR-VAULT-TREASURY-627921"
ACCOUNT_NUMBER = "63193789155"
PAIRING_ID = "PAIR-FNB-KC-63193789155"
LINK_ID = "LINK-FNB-KORE-COLLECTIVE-63193789155"
KORE_ID = "KORE-COLLECTIVE-PTY-LTD"
BANK_NAME = "First National Bank"
SWIFT_CODE = "FIRNZAJJ"
CURRENCY = "ZAR"
JURISDICTION = "SARB"
ACCOUNT_HOLDER = "Kore Collective Pty Ltd"

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"

# PostgreSQL text comparison is case-sensitive; the Azure SQL default collation
# is not. A binary collation keeps identifier matching exactly as strict.
_BIN = "COLLATE Latin1_General_100_BIN2"

# LOCK TABLE ... IN SHARE ROW EXCLUSIVE MODE equivalent: an exclusive table lock
# held to the end of the transaction blocks every concurrent writer (and every
# other runbook taking this lock). Row-versioned readers are not blocked.
LOCK_STATEMENTS = (
    "SELECT COUNT_BIG(*) FROM fabric.[BankAccountPairings] WITH (TABLOCKX, HOLDLOCK)",
    "SELECT COUNT_BIG(*) FROM fabric.[linked_bank_accounts] WITH (TABLOCKX, HOLDLOCK)",
)

PAIRING_MERGE_SQL = f"""MERGE fabric.[BankAccountPairings] WITH (HOLDLOCK) AS t
USING (SELECT ? AS [Id], ? AS [VaultId], ? AS [BankName], ? AS [SwiftCode], ? AS [AccountNumber], ? AS [AuthorizedSigners], ? AS [Jurisdiction], ? AS [CreatedAt], ? AS [LastModified]) AS s
ON t.[Id] {_BIN} = s.[Id]
WHEN MATCHED THEN UPDATE SET [VaultId]=s.[VaultId],[BankName]=s.[BankName],[SwiftCode]=s.[SwiftCode],[AccountNumber]=s.[AccountNumber],[AuthorizedSigners]=s.[AuthorizedSigners],[Jurisdiction]=s.[Jurisdiction],[IsActive]=1,[LastModified]=s.[LastModified],[LedgerSyncEnabled]=1,[IsClientFacing]=1
WHEN NOT MATCHED THEN INSERT ([Id],[VaultId],[BankName],[SwiftCode],[RoutingNumber],[IBAN],[AccountNumber],[AuthorizedSigners],[Jurisdiction],[IsActive],[CreatedAt],[LastModified],[IsGlobalCollateralAccount],[IsNostroAccount],[IsInfinityAccount],[CollateralAccountType],[NostroAccountReference],[EscrowEnabled],[LedgerSyncEnabled],[STPEnabled],[MoneyCreationEnabled],[GoldCertificatesEnabled],[IsClientFacing])
VALUES (s.[Id],s.[VaultId],s.[BankName],s.[SwiftCode],N'',N'',s.[AccountNumber],s.[AuthorizedSigners],s.[Jurisdiction],1,s.[CreatedAt],s.[LastModified],0,0,0,N'TREASURY_ACCOUNT',N'KORE-ENT-F6EEC49B-DF09',0,1,0,0,0,1);"""

# Balances are initialised to zero on INSERT only and never touched on UPDATE.
LINK_MERGE_SQL = f"""MERGE fabric.[linked_bank_accounts] WITH (HOLDLOCK) AS t
USING (SELECT ? AS [id], ? AS [vault_id], ? AS [kore_id], N'TREASURY' AS [role], ? AS [account_name], ? AS [bank_name], ? AS [swift_code], ? AS [account_number], ? AS [currency], ? AS [jurisdiction], ? AS [linked_at], ? AS [linked_by]) AS s
ON t.[id] {_BIN} = s.[id]
WHEN MATCHED THEN UPDATE SET [vault_id]=s.[vault_id],[kore_id]=s.[kore_id],[role]=s.[role],[account_name]=s.[account_name],[bank_name]=s.[bank_name],[swift_code]=s.[swift_code],[account_number]=s.[account_number],[currency]=s.[currency],[jurisdiction]=s.[jurisdiction],[linked_at]=s.[linked_at],[linked_by]=s.[linked_by]
WHEN NOT MATCHED THEN INSERT ([id],[vault_id],[kore_id],[role],[account_name],[bank_name],[swift_code],[account_number],[currency],[jurisdiction],[available_balance],[pending_balance],[is_reconciled],[linked_at],[linked_by])
VALUES (s.[id],s.[vault_id],s.[kore_id],s.[role],s.[account_name],s.[bank_name],s.[swift_code],s.[account_number],s.[currency],s.[jurisdiction],0,0,0,s.[linked_at],s.[linked_by]);"""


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


def connect_sql(raw: str):
    """Open a transactional (autocommit off) Azure SQL connection."""
    return _sql_connect(raw, autocommit=False, timeout=30, database=DATABASE)


def _row(row):
    """pyodbc rows do not compare equal to tuples; normalise before comparing."""
    return tuple(row) if row is not None else None


def _digits(value) -> str:
    """regexp_replace(COALESCE(v, ''), '\\D', '', 'g') equivalent."""
    return re.sub(r"\D", "", value or "")


def _digits_like(number: str) -> str:
    """LIKE superset of every value whose digits equal ``number``; exact check in Python."""
    return "%" + "%".join(number) + "%"


def main() -> None:
    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "PAIR_AND_SYNC_FNB_KORE_COLLECTIVE_ACCOUNT",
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

    raw_connection = resolve_connection_string()

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception, including fail()'s SystemExit.
    with closing(connect_sql(raw_connection)) as connection, connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            for statement in LOCK_STATEMENTS:
                cursor.execute(statement)
                cursor.fetchone()
            cursor.execute(f'SELECT [Currency], [IsLocked] FROM fabric.[Vaults] WITH (HOLDLOCK) WHERE [Id] {_BIN} = ?', (VAULT_ID,))
            vault = _row(cursor.fetchone())
            if vault != (CURRENCY, False):
                fail("target vault is absent, locked, or not ZAR")

            cursor.execute('SELECT [VaultId], [AccountNumber] FROM fabric.[BankAccountPairings] WHERE [AccountNumber] LIKE ?', (_digits_like(ACCOUNT_NUMBER),))
            conflicting_pairings = {row[0] for row in cursor.fetchall() if _digits(row[1]) == ACCOUNT_NUMBER} - {VAULT_ID}
            cursor.execute("SELECT [vault_id], [account_number] FROM fabric.[linked_bank_accounts] WHERE [account_number] LIKE ?", (_digits_like(ACCOUNT_NUMBER),))
            conflicting_links = {row[0] for row in cursor.fetchall() if _digits(row[1]) == ACCOUNT_NUMBER} - {VAULT_ID}
            if conflicting_pairings or conflicting_links:
                fail("account is already paired to a different vault")

            cursor.execute(
                PAIRING_MERGE_SQL,
                (PAIRING_ID, VAULT_ID, BANK_NAME, SWIFT_CODE, ACCOUNT_NUMBER, 'bryan@korenet.cloud', JURISDICTION, now.replace(tzinfo=None), now.replace(tzinfo=None)),
            )
            cursor.execute(
                LINK_MERGE_SQL,
                (LINK_ID, VAULT_ID, KORE_ID, ACCOUNT_HOLDER, BANK_NAME, SWIFT_CODE, ACCOUNT_NUMBER, CURRENCY, JURISDICTION, now.replace(tzinfo=None), 'bryan@korenet.cloud'),
            )
            cursor.execute(f'SELECT [Id],[VaultId],[SwiftCode],RIGHT([AccountNumber],4),[IsActive],[LedgerSyncEnabled] FROM fabric.[BankAccountPairings] WHERE [Id] {_BIN} = ?', (PAIRING_ID,))
            pairing = _row(cursor.fetchone())
            cursor.execute(f'SELECT [id],[vault_id],[kore_id],[swift_code],RIGHT([account_number],4),[currency],[available_balance],[pending_balance],[is_reconciled] FROM fabric.[linked_bank_accounts] WHERE [id] {_BIN} = ?', (LINK_ID,))
            link = _row(cursor.fetchone())
            if pairing != (PAIRING_ID, VAULT_ID, SWIFT_CODE, '9155', True, True) or not link or link[:6] != (LINK_ID, VAULT_ID, KORE_ID, SWIFT_CODE, '9155', CURRENCY):
                fail("post-write verification failed")
        connection.commit()

    print(json.dumps({
        "status": "COMPLETED_LOCAL",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "pairingId": PAIRING_ID,
        "linkedAccountId": LINK_ID,
        "vaultId": VAULT_ID,
        "accountEnding": "9155",
        "currency": CURRENCY,
        "availableBalance": "0",
        "pendingBalance": "0",
        "isReconciled": False,
        "movesMoney": False,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
