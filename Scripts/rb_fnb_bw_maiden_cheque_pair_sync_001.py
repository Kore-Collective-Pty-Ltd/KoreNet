#!/usr/bin/env python3
"""Repair and complete the FNB BW Maiden cheque account onboarding.

The account is paired to a locked XXX-currency placeholder vault and has no
linked_bank_accounts row. This repoints the pairing at the real ZAR vault and
creates the missing link, atomically. No balance is written or moved.
"""
import json
import os
import sys
from datetime import datetime, timezone

import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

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


def connect_db(raw: str):
    if "=" not in raw:
        fail("SQL connection string is not in ADO/ODBC key=value form")
    return _sql_connect(raw)


# T-SQL has no regexp_replace; strip the separators banks commonly embed in
# account numbers so digit-equivalent values still match.
_DIGIT_STRIP = (
    "REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE("
    "COALESCE({col}, ''), ' ', ''), '-', ''), '/', ''), '.', ''), '(', ''), ')', '')"
)


def _digits_only(col: str) -> str:
    return _DIGIT_STRIP.format(col=col)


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

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

    now = datetime.now(timezone.utc)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    with connect_db(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute('SELECT TOP (0) * FROM dbo."BankAccountPairings" WITH (TABLOCKX, HOLDLOCK)')
            cursor.execute('SELECT TOP (0) * FROM dbo.linked_bank_accounts WITH (TABLOCKX, HOLDLOCK)')

            cursor.execute(
                'SELECT "Currency", "IsLocked", "Balance" FROM dbo."Vaults" WITH (UPDLOCK, HOLDLOCK) WHERE "Id" = ?',
                (VAULT_ID,),
            )
            vault = cursor.fetchone()
            if not vault or (vault[0], vault[1]) != (CURRENCY, False):
                fail("target vault is absent, locked, or not ZAR")
            balance_before = vault[2]

            cursor.execute(
                'SELECT "Id", "VaultId" FROM dbo."BankAccountPairings" '
                'WHERE ' + _digits_only('"AccountNumber"') + ' = ?',
                (ACCOUNT_NUMBER,),
            )
            existing = cursor.fetchall()
            stale = [row for row in existing if row[1] not in (VAULT_ID, PLACEHOLDER_VAULT_ID)]
            if stale:
                fail("account is paired to an unexpected vault; refusing to clobber")

            placeholder_ids = [row[0] for row in existing if row[1] == PLACEHOLDER_VAULT_ID]
            if placeholder_ids:
                cursor.execute(
                    'SELECT "Currency", "IsLocked", "Balance" FROM dbo."Vaults" WITH (UPDLOCK, HOLDLOCK) WHERE "Id" = ?',
                    (PLACEHOLDER_VAULT_ID,),
                )
                placeholder = cursor.fetchone()
                if not placeholder or placeholder[0] != PLACEHOLDER_CURRENCY \
                        or placeholder[1] is not True or float(placeholder[2]) != 0.0:
                    fail("placeholder vault does not match the expected empty-placeholder shape")
                in_marks = ", ".join("?" for _ in placeholder_ids)
                cursor.execute(
                    'UPDATE dbo."BankAccountPairings" SET "IsActive" = 0, "LastModified" = ? '
                    f'WHERE "Id" IN ({in_marks})',
                    (now.replace(tzinfo=None), *placeholder_ids),
                )

            cursor.execute(
                "SELECT vault_id FROM dbo.linked_bank_accounts "
                "WHERE " + _digits_only("account_number") + " = ?",
                (ACCOUNT_NUMBER,),
            )
            conflicting_links = {row[0] for row in cursor.fetchall()} - {VAULT_ID}
            if conflicting_links:
                fail("account is already linked to a different vault")

            cursor.execute(
                '''MERGE dbo."BankAccountPairings" WITH (HOLDLOCK) AS tgt
                   USING (SELECT ? AS "Id", ? AS "VaultId", ? AS "BankName", ? AS "SwiftCode",
                                 '' AS "RoutingNumber", '' AS "IBAN", ? AS "AccountNumber",
                                 ? AS "AuthorizedSigners", ? AS "Jurisdiction",
                                 CAST(1 AS bit) AS "IsActive", ? AS "CreatedAt", ? AS "LastModified") AS src
                   ON tgt."Id" = src."Id"
                   WHEN MATCHED THEN UPDATE SET "VaultId"=src."VaultId","BankName"=src."BankName","SwiftCode"=src."SwiftCode","AccountNumber"=src."AccountNumber","AuthorizedSigners"=src."AuthorizedSigners","Jurisdiction"=src."Jurisdiction","IsActive"=1,"LastModified"=src."LastModified","LedgerSyncEnabled"=1,"IsClientFacing"=1
                   WHEN NOT MATCHED THEN INSERT
                   ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
                   VALUES (src."Id",src."VaultId",src."BankName",src."SwiftCode",src."RoutingNumber",src."IBAN",src."AccountNumber",src."AuthorizedSigners",src."Jurisdiction",src."IsActive",src."CreatedAt",src."LastModified",0,0,0,'CHEQUE_ACCOUNT','',0,1,0,0,0,1);''',
                (PAIRING_ID, VAULT_ID, BANK_NAME, SWIFT_CODE, ACCOUNT_NUMBER,
                 'bryan@korenet.cloud', JURISDICTION,
                 now.replace(tzinfo=None), now.replace(tzinfo=None)),
            )
            cursor.execute(
                '''MERGE dbo.linked_bank_accounts WITH (HOLDLOCK) AS tgt
                   USING (SELECT ? AS id, ? AS vault_id, ? AS kore_id, ? AS role,
                                 ? AS account_name, ? AS bank_name, ? AS swift_code,
                                 ? AS account_number, ? AS currency, ? AS jurisdiction,
                                 ? AS linked_at, ? AS linked_by) AS src
                   ON tgt.id = src.id
                   WHEN MATCHED THEN UPDATE SET vault_id=src.vault_id,kore_id=src.kore_id,role=src.role,account_name=src.account_name,bank_name=src.bank_name,swift_code=src.swift_code,account_number=src.account_number,currency=src.currency,jurisdiction=src.jurisdiction,linked_at=src.linked_at,linked_by=src.linked_by
                   WHEN NOT MATCHED THEN INSERT
                   (id,vault_id,kore_id,role,account_name,bank_name,swift_code,account_number,currency,jurisdiction,available_balance,pending_balance,is_reconciled,linked_at,linked_by)
                   VALUES (src.id,src.vault_id,src.kore_id,src.role,src.account_name,src.bank_name,src.swift_code,src.account_number,src.currency,src.jurisdiction,0,0,0,src.linked_at,src.linked_by);''',
                (LINK_ID, VAULT_ID, KORE_ID, ROLE, ACCOUNT_HOLDER, BANK_NAME, SWIFT_CODE,
                 ACCOUNT_NUMBER, CURRENCY, JURISDICTION, now, 'bryan@korenet.cloud'),
            )

            cursor.execute(
                'SELECT "Id","VaultId","SwiftCode",right("AccountNumber",4),"IsActive","LedgerSyncEnabled" '
                'FROM dbo."BankAccountPairings" WHERE "Id"=?',
                (PAIRING_ID,),
            )
            pairing = cursor.fetchone()
            cursor.execute(
                'SELECT id,vault_id,kore_id,swift_code,right(account_number,4),currency,'
                'CONVERT(NVARCHAR(MAX), available_balance),CONVERT(NVARCHAR(MAX), pending_balance),is_reconciled '
                'FROM dbo.linked_bank_accounts WHERE id=?',
                (LINK_ID,),
            )
            link = cursor.fetchone()
            if pairing != (PAIRING_ID, VAULT_ID, SWIFT_CODE, '6273', True, True) \
                    or not link or link[:6] != (LINK_ID, VAULT_ID, KORE_ID, SWIFT_CODE, '6273', CURRENCY):
                fail("post-write verification failed")
            if link[6] != '0' or link[7] != '0' or link[8] is not False:
                fail("link row must carry zero balances and remain unreconciled")

            cursor.execute('SELECT "Balance" FROM dbo."Vaults" WHERE "Id" = ?', (VAULT_ID,))
            if cursor.fetchone()[0] != balance_before:
                fail("vault balance changed; aborting")

            cursor.execute(
                'SELECT count(*) FROM dbo."BankAccountPairings" '
                'WHERE "VaultId" = ? AND "IsActive" = 1',
                (PLACEHOLDER_VAULT_ID,),
            )
            if cursor.fetchone()[0] != 0:
                fail("placeholder pairing is still active")
        connection.commit()

    print(json.dumps({
        "status": "COMPLETED",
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
