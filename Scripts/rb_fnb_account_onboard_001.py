#!/usr/bin/env python3
"""Onboard a new FNB account: create its vault, pairing, and link atomically.

This is the create path, not the repair path. It refuses to touch an account
that already carries a pairing or a link, and refuses to reuse an existing
vault id. The vault is created at zero balance with all movement features off
and per-transaction limits at zero, so onboarding can never assert funds or
open a payment path. Enabling any of that is a separate, separately-approved
action.

Account details are supplied as parameters rather than hardcoded, because the
approval envelope is signed over the parameters JSON. The signer therefore pins
the exact account number cryptographically at approval time.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

import psycopg2

RUNBOOK_ID = "RB-FNB-ACCOUNT-ONBOARD-001"
REQUESTED_ACTION = "CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT"

ALLOWED_ROLES = {"BENEFICIARY", "TREASURY", "CHEQUE", "SAVINGS", "NOSTRO"}
REQUIRED_PARAMS = (
    "vaultId", "vaultName", "ownerId", "accountNumber", "accountHolder",
    "koreId", "bankName", "swiftCode", "currency", "jurisdiction", "role",
    "pairingId", "linkId",
)

# Mirrors the VaultType used by the existing FNB vaults in this estate.
VAULT_TYPE = 2
# No signer is enrolled at onboarding, so a threshold above zero leaves the
# vault unable to authorise anything until signers are added deliberately.
MULTISIG_THRESHOLD = 3
CUSTODIAN = "KoreNet Custody"
COMPLIANCE_LEVEL = "PENDING_VERIFICATION"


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


def validate(parameters: dict) -> dict:
    for key in REQUIRED_PARAMS:
        value = parameters.get(key)
        if not isinstance(value, str) or not value.strip():
            fail(f"{key} is required and must be a non-empty string")

    account_number = re.sub(r"\D", "", parameters["accountNumber"])
    if not 6 <= len(account_number) <= 17:
        fail("accountNumber must contain between 6 and 17 digits")

    currency = parameters["currency"]
    if not re.fullmatch(r"[A-Z]{3}", currency):
        fail("currency must be a three-letter uppercase ISO 4217 code")
    if currency == "XXX":
        fail("currency XXX is the placeholder marker and is not a real currency")

    swift = parameters["swiftCode"]
    if not re.fullmatch(r"[A-Z0-9]{8}|[A-Z0-9]{11}", swift):
        fail("swiftCode must be 8 or 11 uppercase alphanumeric characters")

    role = parameters["role"]
    if role not in ALLOWED_ROLES:
        fail(f"role must be one of {sorted(ALLOWED_ROLES)}")

    # Optional pin. When the caller supplies the expected digest, the account
    # number must hash to it, so an approved onboarding cannot be redirected to
    # a different account by editing the number alone.
    expected_digest = parameters.get("accountNumberSha256")
    if expected_digest:
        actual = hashlib.sha256(account_number.encode("utf-8")).hexdigest()
        if actual != expected_digest.lower():
            fail("accountNumber does not match the pinned accountNumberSha256")

    if parameters.get("routingNumber", "") != "" or parameters.get("iban", "") != "":
        fail("routingNumber and iban must remain empty until bank-issued values are supplied")

    return {"accountNumber": account_number, "currency": currency, "swiftCode": swift, "role": role}


def main() -> None:
    if os.environ.get("RUNBOOK_DISABLE_FNB_ACCOUNT_ONBOARD") == "true":
        fail("runbook is disabled by RUNBOOK_DISABLE_FNB_ACCOUNT_ONBOARD")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected.items()):
        fail("executionIntentObject mismatch")

    clean = validate(parameters)
    account_number = clean["accountNumber"]
    currency = clean["currency"]
    swift_code = clean["swiftCode"]
    role = clean["role"]

    if parameters.get("execute") is not True:
        print(json.dumps({
            "status": "DRY_RUN",
            "runbookId": RUNBOOK_ID,
            "vaultId": parameters["vaultId"],
            "accountEnding": account_number[-4:],
            "currency": currency,
            "role": role,
            "openingBalance": "0",
        }, separators=(",", ":")))
        return

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    vault_id = parameters["vaultId"]
    pairing_id = parameters["pairingId"]
    link_id = parameters["linkId"]
    now = datetime.now(timezone.utc)
    naive_now = now.replace(tzinfo=None)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    with connect_postgres(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                'LOCK TABLE public."Vaults", public."BankAccountPairings", '
                'public.linked_bank_accounts IN SHARE ROW EXCLUSIVE MODE'
            )

            cursor.execute('SELECT 1 FROM public."Vaults" WHERE "Id" = %s', (vault_id,))
            if cursor.fetchone():
                fail("vault already exists; this runbook only creates new vaults")

            cursor.execute(
                'SELECT "Id" FROM public."BankAccountPairings" '
                'WHERE regexp_replace(COALESCE("AccountNumber", \'\'), \'\\D\', \'\', \'g\') = %s',
                (account_number,),
            )
            if cursor.fetchone():
                fail("account already has a pairing; use the repair runbook, not onboarding")

            cursor.execute(
                "SELECT id FROM public.linked_bank_accounts "
                "WHERE regexp_replace(COALESCE(account_number, ''), '\\D', '', 'g') = %s",
                (account_number,),
            )
            if cursor.fetchone():
                fail("account already has a link row; use the repair runbook, not onboarding")

            cursor.execute(
                'SELECT 1 FROM public."BankAccountPairings" WHERE "Id" = %s '
                'UNION ALL SELECT 1 FROM public.linked_bank_accounts WHERE id = %s',
                (pairing_id, link_id),
            )
            if cursor.fetchone():
                fail("pairingId or linkId is already in use")

            cursor.execute(
                '''INSERT INTO public."Vaults"
                   ("Id","Balance","VaultType","IsPayLockXVault","MultiSigThreshold",
                    "AuthorizedSigners","WeeklyLimit","DailyLimit","PerTxLimit",
                    "RegulatoryComplianceLevel","CreatedAt","LastModified","IsLocked",
                    "Currency","VaultName","OwnerId","OrganizationType",
                    "EnableInfinityFeatures","EnableDrawdownManagement",
                    "EnableImmediateSettlement","Custodian","OwnershipTier","OwnershipEvidenceRef")
                   VALUES (%s,0,%s,false,%s,'{}',0,0,0,%s,%s,%s,false,%s,%s,%s,0,
                           false,false,false,%s,0,'')''',
                (vault_id, VAULT_TYPE, MULTISIG_THRESHOLD, COMPLIANCE_LEVEL,
                 now, now, currency, parameters["vaultName"], parameters["ownerId"], CUSTODIAN),
            )

            cursor.execute(
                '''INSERT INTO public."BankAccountPairings"
                   ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber",
                    "AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified",
                    "IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount",
                    "CollateralAccountType","NostroAccountReference","EscrowEnabled",
                    "LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled",
                    "GoldCertificatesEnabled","IsClientFacing")
                   VALUES (%s,%s,%s,%s,'','',%s,%s,%s,true,%s,%s,false,false,false,%s,'',
                           false,false,false,false,false,true)''',
                (pairing_id, vault_id, parameters["bankName"], swift_code, account_number,
                 parameters.get("authorizedSigners", "bryan@korenet.cloud"),
                 parameters["jurisdiction"], naive_now, naive_now, f"{role}_ACCOUNT"),
            )

            cursor.execute(
                '''INSERT INTO public.linked_bank_accounts
                   (id,vault_id,kore_id,role,account_name,bank_name,swift_code,account_number,
                    currency,jurisdiction,available_balance,pending_balance,is_reconciled,
                    linked_at,linked_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0,0,false,%s,%s)''',
                (link_id, vault_id, parameters["koreId"], role, parameters["accountHolder"],
                 parameters["bankName"], swift_code, account_number, currency,
                 parameters["jurisdiction"], now,
                 parameters.get("linkedBy", "bryan@korenet.cloud")),
            )

            cursor.execute(
                'SELECT "Balance","IsLocked","Currency","PerTxLimit","DailyLimit","WeeklyLimit" '
                'FROM public."Vaults" WHERE "Id" = %s',
                (vault_id,),
            )
            vault = cursor.fetchone()
            if not vault or float(vault[0]) != 0.0 or vault[1] is not False or vault[2] != currency:
                fail("created vault must be zero balance, unlocked, and the approved currency")
            if any(float(limit) != 0.0 for limit in vault[3:6]):
                fail("created vault must carry zero movement limits")

            cursor.execute(
                'SELECT "VaultId","SwiftCode",right("AccountNumber",4),"IsActive",'
                '"LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled" '
                'FROM public."BankAccountPairings" WHERE "Id" = %s',
                (pairing_id,),
            )
            pairing = cursor.fetchone()
            if pairing != (vault_id, swift_code, account_number[-4:], True, False, False, False):
                fail("pairing post-write verification failed")

            cursor.execute(
                'SELECT vault_id,kore_id,swift_code,right(account_number,4),currency,'
                'available_balance::text,pending_balance::text,is_reconciled '
                'FROM public.linked_bank_accounts WHERE id = %s',
                (link_id,),
            )
            link = cursor.fetchone()
            if not link or link[:5] != (vault_id, parameters["koreId"], swift_code,
                                        account_number[-4:], currency):
                fail("link post-write verification failed")
            if link[5] != "0" or link[6] != "0" or link[7] is not False:
                fail("link row must carry zero balances and remain unreconciled")

            cursor.execute(
                'SELECT count(*) FROM "TreasuryTransfers" WHERE "FromVaultId" = %s',
                (vault_id,),
            )
            if cursor.fetchone()[0] != 0:
                fail("onboarding must not create or reference any treasury transfer")
        connection.commit()

    print(json.dumps({
        "status": "COMPLETED",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "vaultId": vault_id,
        "pairingId": pairing_id,
        "linkedAccountId": link_id,
        "accountEnding": account_number[-4:],
        "currency": currency,
        "role": role,
        "openingBalance": "0",
        "isReconciled": False,
        "ledgerSyncEnabled": False,
        "stpEnabled": False,
        "movesMoney": False,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
