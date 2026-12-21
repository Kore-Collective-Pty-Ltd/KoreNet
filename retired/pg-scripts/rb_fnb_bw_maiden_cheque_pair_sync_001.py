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
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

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


def parse_connection_string(raw: str) -> dict[str, str]:
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    result = {
        "host": values.get("host") or values.get("server"),
        "port": values.get("port", "5432"),
        "dbname": values.get("database"),
        "user": values.get("username") or values.get("userid") or values.get("user"),
        "password": values.get("password"),
        "sslmode": "require",
    }
    parsed = {key: value for key, value in result.items() if value}
    if not all(parsed.get(key) for key in ("host", "dbname", "user")):
        fail("Npgsql connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    return psycopg2.connect(**parse_connection_string(raw))


def main() -> None:
    require_autonomy(cursor, "rb_fnb_bw_maiden_cheque_pair_sync_001")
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
        fail(
            "routingNumber and iban must remain empty until bank-issued values are supplied"
        )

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
                "IN SHARE ROW EXCLUSIVE MODE"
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
                'SELECT "Id", "VaultId" FROM public."BankAccountPairings" '
                "WHERE regexp_replace(COALESCE(\"AccountNumber\", ''), '\\D', '', 'g') = %s",
                (ACCOUNT_NUMBER,),
            )
            existing = cursor.fetchall()
            stale = [
                row
                for row in existing
                if row[1] not in (VAULT_ID, PLACEHOLDER_VAULT_ID)
            ]
            if stale:
                fail("account is paired to an unexpected vault; refusing to clobber")

            placeholder_ids = [
                row[0] for row in existing if row[1] == PLACEHOLDER_VAULT_ID
            ]
            if placeholder_ids:
                cursor.execute(
                    'SELECT "Currency", "IsLocked", "Balance" FROM public."Vaults" WHERE "Id" = %s FOR SHARE',
                    (PLACEHOLDER_VAULT_ID,),
                )
                placeholder = cursor.fetchone()
                if (
                    not placeholder
                    or placeholder[0] != PLACEHOLDER_CURRENCY
                    or placeholder[1] is not True
                    or float(placeholder[2]) != 0.0
                ):
                    fail(
                        "placeholder vault does not match the expected empty-placeholder shape"
                    )
                cursor.execute(
                    'UPDATE public."BankAccountPairings" SET "IsActive" = false, "LastModified" = %s '
                    'WHERE "Id" = ANY(%s)',
                    (now.replace(tzinfo=None), placeholder_ids),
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
                """INSERT INTO public."BankAccountPairings"
                   ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
                   VALUES (%s,%s,%s,%s,'','',%s,%s,%s,true,%s,%s,false,false,false,'CHEQUE_ACCOUNT','',false,true,false,false,false,true)
                   ON CONFLICT ("Id") DO UPDATE SET "VaultId"=EXCLUDED."VaultId","BankName"=EXCLUDED."BankName","SwiftCode"=EXCLUDED."SwiftCode","AccountNumber"=EXCLUDED."AccountNumber","AuthorizedSigners"=EXCLUDED."AuthorizedSigners","Jurisdiction"=EXCLUDED."Jurisdiction","IsActive"=true,"LastModified"=EXCLUDED."LastModified","LedgerSyncEnabled"=true,"IsClientFacing"=true""",
                (
                    PAIRING_ID,
                    VAULT_ID,
                    BANK_NAME,
                    SWIFT_CODE,
                    ACCOUNT_NUMBER,
                    "bryan@korenet.cloud",
                    JURISDICTION,
                    now.replace(tzinfo=None),
                    now.replace(tzinfo=None),
                ),
            )
            cursor.execute(
                """INSERT INTO public.linked_bank_accounts
                   (id,vault_id,kore_id,role,account_name,bank_name,swift_code,account_number,currency,jurisdiction,available_balance,pending_balance,is_reconciled,linked_at,linked_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,0,false,%s,%s)
                   ON CONFLICT (id) DO UPDATE SET vault_id=EXCLUDED.vault_id,kore_id=EXCLUDED.kore_id,role=EXCLUDED.role,account_name=EXCLUDED.account_name,bank_name=EXCLUDED.bank_name,swift_code=EXCLUDED.swift_code,account_number=EXCLUDED.account_number,currency=EXCLUDED.currency,jurisdiction=EXCLUDED.jurisdiction,linked_at=EXCLUDED.linked_at,linked_by=EXCLUDED.linked_by""",
                (
                    LINK_ID,
                    VAULT_ID,
                    KORE_ID,
                    ROLE,
                    ACCOUNT_HOLDER,
                    BANK_NAME,
                    SWIFT_CODE,
                    ACCOUNT_NUMBER,
                    CURRENCY,
                    JURISDICTION,
                    now,
                    "bryan@korenet.cloud",
                ),
            )

            cursor.execute(
                'SELECT "Id","VaultId","SwiftCode",right("AccountNumber",4),"IsActive","LedgerSyncEnabled" '
                'FROM public."BankAccountPairings" WHERE "Id"=%s',
                (PAIRING_ID,),
            )
            pairing = cursor.fetchone()
            cursor.execute(
                "SELECT id,vault_id,kore_id,swift_code,right(account_number,4),currency,"
                "available_balance::text,pending_balance::text,is_reconciled "
                "FROM public.linked_bank_accounts WHERE id=%s",
                (LINK_ID,),
            )
            link = cursor.fetchone()
            if (
                pairing != (PAIRING_ID, VAULT_ID, SWIFT_CODE, "6273", True, True)
                or not link
                or link[:6]
                != (LINK_ID, VAULT_ID, KORE_ID, SWIFT_CODE, "6273", CURRENCY)
            ):
                fail("post-write verification failed")
            if link[6] != "0" or link[7] != "0" or link[8] is not False:
                fail("link row must carry zero balances and remain unreconciled")

            cursor.execute(
                'SELECT "Balance" FROM public."Vaults" WHERE "Id" = %s', (VAULT_ID,)
            )
            if cursor.fetchone()[0] != balance_before:
                fail("vault balance changed; aborting")

            cursor.execute(
                'SELECT count(*) FROM public."BankAccountPairings" '
                'WHERE "VaultId" = %s AND "IsActive" = true',
                (PLACEHOLDER_VAULT_ID,),
            )
            if cursor.fetchone()[0] != 0:
                fail("placeholder pairing is still active")
        connection.commit()

    print(
        json.dumps(
            {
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
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
