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
import pathlib
import pathlib as _sqle_plib
import re
import sys
import sys as _sqle_sys
from datetime import datetime, timezone
from pathlib import Path

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-FNB-ACCOUNT-ONBOARD-001"
REQUESTED_ACTION = "CREATE_VAULT_AND_ONBOARD_FNB_ACCOUNT"

ALLOWED_ROLES = {"BENEFICIARY", "TREASURY", "CHEQUE", "SAVINGS", "NOSTRO"}
REQUIRED_PARAMS = (
    "vaultId",
    "vaultName",
    "ownerId",
    "accountNumber",
    "accountHolder",
    "koreId",
    "bankName",
    "swiftCode",
    "currency",
    "jurisdiction",
    "role",
    "pairingId",
    "linkId",
)

# Mirrors the VaultType used by the existing FNB vaults in this estate.
VAULT_TYPE = 2
# No signer is enrolled at onboarding, so a threshold above zero leaves the
# vault unable to authorise anything until signers are added deliberately.
MULTISIG_THRESHOLD = 3
CUSTODIAN = "KoreNet Custody"
COMPLIANCE_LEVEL = "PENDING_VERIFICATION"
TABLE_WRITE_LOCK = "(TABLOCK, UPDLOCK, HOLDLOCK)"
ACCOUNT_SEPARATORS = (" ", "-", ".", "/", "\t")


def _account_digits_sql(column: str) -> str:
    """Strip common account-number separators in T-SQL so formatted stored
    values match the digits-only number produced by validate()."""
    expression = f"COALESCE({column}, '')"
    for separator in ACCOUNT_SEPARATORS:
        expression = f"REPLACE({expression}, '{separator}', '')"
    return expression


PAIRING_ACCOUNT_DIGITS = _account_digits_sql('"AccountNumber"')
LINK_ACCOUNT_DIGITS = _account_digits_sql("account_number")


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
        fail("SQL connection string is missing host, database, or user")
    return parsed


def connect_postgres(raw: str):
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return _sql_connect(raw)
    return _sql_connect(**parse_connection_string(raw))


def validate(parameters: dict) -> dict:
    issue_owner = parameters.get("issueOwnerIdentity", False)
    if not isinstance(issue_owner, bool):
        fail("issueOwnerIdentity must be a boolean")
    if issue_owner and parameters.get("koreId") is not None:
        fail("koreId must not be supplied when issuing an owner identity")
    for key in REQUIRED_PARAMS:
        if key == "koreId" and issue_owner:
            continue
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
        fail(
            "routingNumber and iban must remain empty until bank-issued values are supplied"
        )

    custodian = parameters.get("custodian", CUSTODIAN)
    if not isinstance(custodian, str) or not custodian.strip() or len(custodian) > 200:
        fail("custodian must be a non-empty string of at most 200 characters")

    return {
        "accountNumber": account_number,
        "currency": currency,
        "swiftCode": swift,
        "role": role,
        "custodian": custodian.strip(),
    }


def resolve_owner_koreid(parameters: dict, service, load_persisted) -> str:
    owner_id = parameters["ownerId"]
    owner_name = parameters["accountHolder"]
    identities = service.list_identities().get("identities", [])
    matches = [
        record
        for record in identities
        if (record.get("claims") or {}).get("ownerId") == owner_id
        or (record.get("claims") or {}).get("koreSlug") == owner_id
    ]
    if len(matches) > 1:
        fail("multiple identities match ownerId; manual reconciliation required")
    if matches:
        record = matches[0]
        if (
            record.get("subject") != owner_name
            or record.get("identity_class") != "LEGAL_ENTITY"
            or record.get("status") != "ACTIVE"
        ):
            fail("existing owner identity conflicts with the requested entity")
        kore_id = record["identity_id"]
    else:
        if any(
            record.get("subject", "").casefold() == owner_name.casefold()
            for record in identities
        ):
            fail("entity name already exists under a different ownerId")
        issued = service.issue_identity(
            owner_name,
            "LEGAL_ENTITY",
            {
                "ownerId": owner_id,
                "koreSlug": owner_id,
                "kind": "legal-entity",
                "verificationStatus": "OPERATOR_SUPPLIED",
                "bankAuthorityGranted": False,
                "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
            },
        )
        kore_id = issued.identity_id
    persisted = load_persisted(kore_id)
    if (
        not persisted
        or persisted.get("identity_id") != kore_id
        or persisted.get("subject") != owner_name
        or persisted.get("identity_class") != "LEGAL_ENTITY"
        or persisted.get("status") != "ACTIVE"
        or (persisted.get("claims") or {}).get("ownerId") != owner_id
        or not persisted.get("canonical_sha256")
        or not persisted.get("lick_signature_hex")
    ):
        fail("owner identity durable readback failed; vault creation refused")
    return kore_id


def issue_persisted_owner(parameters: dict) -> str:
    if any(
        os.environ.get(name, "").lower() in {"1", "true", "yes", "on"}
        for name in ("KORENET_DEV_VOLATILE", "KOREID_ALLOW_DEV_KEY")
    ):
        fail("development identity issuance is forbidden for onboarding")
    if not _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING"):
        fail("durable PostgreSQL configuration is required for owner issuance")
    signing_key = next(
        (
            os.environ[name]
            for name in ("KORE_LICK_HMAC_KEY", "KORENET_SIGNING_KEY", "LICK_HMAC_KEY")
            if os.environ.get(name)
        ),
        None,
    )
    if not signing_key:
        fail("production LICK signing configuration is required for owner issuance")
    evidence_root = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "").strip()
    if not evidence_root or not Path(evidence_root).is_dir():
        fail("configured evidence directory is required for owner issuance")
    repo_root = str(Path(__file__).resolve().parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from korenet_infrastructure.sovereign.koreid_service import (
        _IDENTITY_STORE,
        KoreIDService,
    )

    service = KoreIDService(hmac_key=signing_key, evidence_root=Path(evidence_root))
    return resolve_owner_koreid(parameters, service, _IDENTITY_STORE.get)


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
        print(
            json.dumps(
                {
                    "status": "DRY_RUN",
                    "runbookId": RUNBOOK_ID,
                    "vaultId": parameters["vaultId"],
                    "accountEnding": account_number[-4:],
                    "currency": currency,
                    "role": role,
                    "openingBalance": "0",
                    "wouldIssueOwnerIdentity": parameters.get(
                        "issueOwnerIdentity", False
                    ),
                },
                separators=(",", ":"),
            )
        )
        return

    raw_connection = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not raw_connection:
        fail("KORENET_SQL_CONNECTION_STRING is not configured")

    vault_id = parameters["vaultId"]
    pairing_id = parameters["pairingId"]
    link_id = parameters["linkId"]
    now = datetime.now(timezone.utc)
    naive_now = now.replace(tzinfo=None)
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    with _sql_connect(raw_connection) as connection:
        connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute(
                "DECLARE @lk INT; EXEC @lk = sp_getapplock @Resource=?, "
                "@LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=60000; "
                "SELECT @lk AS lock_rc",
                (RUNBOOK_ID,),
            )
            _lk = cursor.fetchone()
            if _lk is None or int(_lk[0]) < 0:
                fail("could not acquire onboarding applock")

            # Table-level update locks held to commit block concurrent writers that
            # do not take the applock, as the previous table lock did.
            cursor.execute(
                f'SELECT 1 FROM dbo."Vaults" WITH {TABLE_WRITE_LOCK} WHERE "Id" = ?',
                (vault_id,),
            )
            if cursor.fetchone():
                fail("vault already exists; this runbook only creates new vaults")

            cursor.execute(
                f'SELECT "Id" FROM dbo."BankAccountPairings" WITH {TABLE_WRITE_LOCK} '
                f"WHERE {PAIRING_ACCOUNT_DIGITS} = ?",
                (account_number,),
            )
            if cursor.fetchone():
                fail(
                    "account already has a pairing; use the repair runbook, not onboarding"
                )

            cursor.execute(
                f"SELECT id FROM dbo.linked_bank_accounts WITH {TABLE_WRITE_LOCK} "
                f"WHERE {LINK_ACCOUNT_DIGITS} = ?",
                (account_number,),
            )
            if cursor.fetchone():
                fail(
                    "account already has a link row; use the repair runbook, not onboarding"
                )

            cursor.execute(
                'SELECT 1 FROM dbo."BankAccountPairings" WHERE "Id" = ? '
                "UNION ALL SELECT 1 FROM dbo.linked_bank_accounts WHERE id = ?",
                (pairing_id, link_id),
            )
            if cursor.fetchone():
                fail("pairingId or linkId is already in use")

            kore_id = (
                issue_persisted_owner(parameters)
                if parameters.get("issueOwnerIdentity") is True
                else parameters["koreId"]
            )

            cursor.execute(
                """INSERT INTO dbo."Vaults"
                   ("Id","Balance","VaultType","IsPayLockXVault","MultiSigThreshold",
                    "AuthorizedSigners","WeeklyLimit","DailyLimit","PerTxLimit",
                    "RegulatoryComplianceLevel","CreatedAt","LastModified","IsLocked",
                    "Currency","VaultName","OwnerId","OrganizationType",
                    "EnableInfinityFeatures","EnableDrawdownManagement",
                          "EnableImmediateSettlement","Custodian","SecondaryCustodians",
                          "JointOwners","OwnershipTier","OwnershipEvidenceRef",
                          "PairedWallets","IssuedCards","IntegrationTags")
                   VALUES (?,0,?,0,?,'{}',0,0,0,?,?,?,0,?,?,?,0,
                              0,0,0,?,'[]','[]',0,'','{}','{}','{}')""",
                (
                    vault_id,
                    VAULT_TYPE,
                    MULTISIG_THRESHOLD,
                    COMPLIANCE_LEVEL,
                    naive_now,
                    naive_now,
                    currency,
                    parameters["vaultName"],
                    parameters["ownerId"],
                    clean["custodian"],
                ),
            )

            cursor.execute(
                """INSERT INTO dbo."BankAccountPairings"
                   ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber",
                    "AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified",
                    "IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount",
                    "CollateralAccountType","NostroAccountReference","EscrowEnabled",
                    "LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled",
                    "GoldCertificatesEnabled","IsClientFacing")
                   VALUES (?,?,?,?,'','',?,?,?,1,?,?,0,0,0,?,'',
                           0,0,0,0,0,1)""",
                (
                    pairing_id,
                    vault_id,
                    parameters["bankName"],
                    swift_code,
                    account_number,
                    parameters.get("authorizedSigners", "bryan@korenet.cloud"),
                    parameters["jurisdiction"],
                    naive_now,
                    naive_now,
                    f"{role}_ACCOUNT",
                ),
            )

            cursor.execute(
                """INSERT INTO dbo.linked_bank_accounts
                   (id,vault_id,kore_id,role,account_name,bank_name,swift_code,account_number,
                    currency,jurisdiction,available_balance,pending_balance,is_reconciled,
                    linked_at,linked_by)
                   VALUES (?,?,?,?,?,?,?,?,?,?,0,0,0,?,?)""",
                (
                    link_id,
                    vault_id,
                    kore_id,
                    role,
                    parameters["accountHolder"],
                    parameters["bankName"],
                    swift_code,
                    account_number,
                    currency,
                    parameters["jurisdiction"],
                    naive_now,
                    parameters.get("linkedBy", "bryan@korenet.cloud"),
                ),
            )

            cursor.execute(
                'SELECT "Balance","IsLocked","Currency","PerTxLimit","DailyLimit","WeeklyLimit" '
                'FROM dbo."Vaults" WHERE "Id" = ?',
                (vault_id,),
            )
            vault = cursor.fetchone()
            if (
                not vault
                or float(vault[0]) != 0.0
                or vault[1] not in (False, 0)
                or vault[2] != currency
            ):
                fail(
                    "created vault must be zero balance, unlocked, and the approved currency"
                )
            if any(float(limit) != 0.0 for limit in vault[3:6]):
                fail("created vault must carry zero movement limits")

            cursor.execute(
                'SELECT "OwnerId","Custodian" FROM dbo."Vaults" WHERE "Id" = ?',
                (vault_id,),
            )
            _vrow = cursor.fetchone()
            if _vrow is None or (_vrow[0], _vrow[1]) != (
                parameters["ownerId"],
                clean["custodian"],
            ):
                fail("vault owner and custodian post-write verification failed")

            cursor.execute(
                'SELECT "VaultId","SwiftCode",right("AccountNumber",4),"IsActive",'
                '"LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled" '
                'FROM dbo."BankAccountPairings" WHERE "Id" = ?',
                (pairing_id,),
            )
            pairing = cursor.fetchone()
            if pairing is None or (
                pairing[0],
                pairing[1],
                pairing[2],
                bool(pairing[3]),
                bool(pairing[4]),
                bool(pairing[5]),
                bool(pairing[6]),
            ) != (vault_id, swift_code, account_number[-4:], True, False, False, False):
                fail("pairing post-write verification failed")

            cursor.execute(
                "SELECT vault_id,kore_id,swift_code,right(account_number,4),currency,"
                "CAST(available_balance AS nvarchar(50)),CAST(pending_balance AS nvarchar(50)),"
                "is_reconciled FROM dbo.linked_bank_accounts WHERE id = ?",
                (link_id,),
            )
            link = cursor.fetchone()
            if link is None or (link[0], link[1], link[2], link[3], link[4]) != (
                vault_id,
                kore_id,
                swift_code,
                account_number[-4:],
                currency,
            ):
                fail("link post-write verification failed")
            if (
                float(link[5]) != 0.0
                or float(link[6]) != 0.0
                or link[7] not in (False, 0)
            ):
                fail("link row must carry zero balances and remain unreconciled")

            cursor.execute(
                'SELECT count(*) FROM "TreasuryTransfers" WHERE "FromVaultId" = ?',
                (vault_id,),
            )
            if cursor.fetchone()[0] != 0:
                fail("onboarding must not create or reference any treasury transfer")
        connection.commit()

    print(
        json.dumps(
            {
                "status": "COMPLETED",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "vaultId": vault_id,
                "pairingId": pairing_id,
                "linkedAccountId": link_id,
                "ownerId": parameters["ownerId"],
                "koreId": kore_id,
                "accountEnding": account_number[-4:],
                "currency": currency,
                "role": role,
                "openingBalance": "0",
                "isReconciled": False,
                "ledgerSyncEnabled": False,
                "stpEnabled": False,
                "movesMoney": False,
            },
            separators=(",", ":"),
        )
    )


if __name__ == "__main__":
    main()
