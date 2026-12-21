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
from datetime import datetime, timezone

import psycopg2
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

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
    require_autonomy(cursor, "rb_fnb_kore_collective_account_pair_sync_001")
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
                'LOCK TABLE public."BankAccountPairings", public.linked_bank_accounts IN SHARE ROW EXCLUSIVE MODE'
            )
            cursor.execute(
                'SELECT "Currency", "IsLocked" FROM public."Vaults" WHERE "Id" = %s FOR SHARE',
                (VAULT_ID,),
            )
            vault = cursor.fetchone()
            if vault != (CURRENCY, False):
                fail("target vault is absent, locked, or not ZAR")

            cursor.execute(
                "SELECT \"VaultId\" FROM public.\"BankAccountPairings\" WHERE regexp_replace(COALESCE(\"AccountNumber\", ''), '\\D', '', 'g') = %s",
                (ACCOUNT_NUMBER,),
            )
            conflicting_pairings = {row[0] for row in cursor.fetchall()} - {VAULT_ID}
            cursor.execute(
                "SELECT vault_id FROM public.linked_bank_accounts WHERE regexp_replace(COALESCE(account_number, ''), '\\D', '', 'g') = %s",
                (ACCOUNT_NUMBER,),
            )
            conflicting_links = {row[0] for row in cursor.fetchall()} - {VAULT_ID}
            if conflicting_pairings or conflicting_links:
                fail("account is already paired to a different vault")

            cursor.execute(
                """INSERT INTO public."BankAccountPairings"
                   ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
                   VALUES (%s,%s,%s,%s,'','',%s,%s,%s,true,%s,%s,false,false,false,'TREASURY_ACCOUNT','KORE-ENT-F6EEC49B-DF09',false,true,false,false,false,true)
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
                   VALUES (%s,%s,%s,'TREASURY',%s,%s,%s,%s,%s,%s,0,0,false,%s,%s)
                   ON CONFLICT (id) DO UPDATE SET vault_id=EXCLUDED.vault_id,kore_id=EXCLUDED.kore_id,role=EXCLUDED.role,account_name=EXCLUDED.account_name,bank_name=EXCLUDED.bank_name,swift_code=EXCLUDED.swift_code,account_number=EXCLUDED.account_number,currency=EXCLUDED.currency,jurisdiction=EXCLUDED.jurisdiction,linked_at=EXCLUDED.linked_at,linked_by=EXCLUDED.linked_by""",
                (
                    LINK_ID,
                    VAULT_ID,
                    KORE_ID,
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
                'SELECT "Id","VaultId","SwiftCode",right("AccountNumber",4),"IsActive","LedgerSyncEnabled" FROM public."BankAccountPairings" WHERE "Id"=%s',
                (PAIRING_ID,),
            )
            pairing = cursor.fetchone()
            cursor.execute(
                "SELECT id,vault_id,kore_id,swift_code,right(account_number,4),currency,available_balance::text,pending_balance::text,is_reconciled FROM public.linked_bank_accounts WHERE id=%s",
                (LINK_ID,),
            )
            link = cursor.fetchone()
            if (
                pairing != (PAIRING_ID, VAULT_ID, SWIFT_CODE, "9155", True, True)
                or not link
                or link[:6]
                != (LINK_ID, VAULT_ID, KORE_ID, SWIFT_CODE, "9155", CURRENCY)
            ):
                fail("post-write verification failed")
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
                "accountEnding": "9155",
                "currency": CURRENCY,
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
