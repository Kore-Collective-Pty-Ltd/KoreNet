#!/usr/bin/env python3
"""Create one declared bank vault as a locked, zero-balance canonical record.

A vault may only be created if a reviewed declaration file under config/vaults/
already names it. No declaration, no vault. The runbook never funds, unlocks, or
raises a limit - those remain separate, separately-confirmed operations.
"""

from __future__ import annotations

import json
import os
<<<<<<< origin/main
=======
import sys
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
import re
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-BANK-VAULT-CREATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "CREATE_DECLARED_BANK_VAULT_ZERO_BALANCE"

DECLARATION_ROOT = "config/vaults/"
VAULT_ID_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,63}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
BIC_PATTERN = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")

<<<<<<< origin/main
=======
# Non-ISO token instruments are not generally accepted. M1 is admitted only
# when the reviewed declaration binds it to the canonical KoreChain KUSDv2
# contract, chain and decimals; this prevents a ticker-only token claim.
CANONICAL_TOKEN_CURRENCIES = {
    "M1": {
        "chainId": 7777,
        "contract": "0x7ac4ed71f628501c596eec7fc7cc367bbe2a6df9",
        "decimals": 6,
        "tokenSymbol": "kusdv2",
    }
}

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
# Any of these in the parameter object means the caller is trying to fund or
# unlock through a creation runbook. Refuse rather than silently ignore.
FORBIDDEN_PARAMETER_KEYS = {
    "balance",
    "openingbalance",
    "availablebalance",
    "reservedbalance",
    "amount",
    "credit",
    "fund",
    "funding",
    "islocked",
    "unlock",
    "dailylimit",
    "pertxlimit",
    "weeklylimit",
}

VAULT_TYPES = {
    "standard": 0,
    "paylockx": 1,
    "institutional": 2,
    "sovereign": 3,
    "reserve": 4,
    "perpetual": 5,
    "callable": 6,
<<<<<<< origin/main
}

INSERT_VAULT_SQL = r"""
INSERT INTO public."Vaults" (
    "Id", "OwnerId", "Balance", "VaultType", "OrganizationType",
    "IsPayLockXVault", "MultiSigThreshold", "AuthorizedSigners",
    "WeeklyLimit", "DailyLimit", "PerTxLimit", "RegulatoryComplianceLevel",
    "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency",
    "VaultName", "PairedWallets", "IssuedCards", "IntegrationTags"
) VALUES (
    %s, %s, 0, %s, 0, FALSE, 1, '{}', 0, 0, 0, 'QUARANTINED',
    NOW(), NOW(), %s, TRUE, %s, %s, '{}', '{}', %s
) ON CONFLICT ("Id") DO NOTHING
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO public."VaultBalances"
    ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
VALUES (%s, %s, 0, 0, NOW())
ON CONFLICT ("VaultId") DO NOTHING
"""

VERIFY_SQL = r"""
SELECT v."Balance", v."IsLocked", v."Currency", v."DailyLimit", v."PerTxLimit",
       v."WeeklyLimit", b."AvailableBalance", b."ReservedBalance"
  FROM public."Vaults" v
  JOIN public."VaultBalances" b ON b."VaultId" = v."Id"
 WHERE v."Id" = %s
=======
    "operational": 7,
}

INSERT_VAULT_SQL = r"""
INSERT INTO fabric.Vaults (
    Id, Balance, EncryptedOwnerId, VaultType, IsPayLockXVault, MultiSigThreshold,
    AuthorizedSigners, WeeklyLimit, DailyLimit, PerTxLimit, CallableInsuranceBondId,
    Jurisdiction, RegulatoryComplianceLevel, CreatedAt, LastModified, AuditTrail,
    IsLocked, Currency, VaultName, PairedWallets, IssuedCards, OwnerId,
    OrganizationType, EnableInfinityFeatures, EnableDrawdownManagement,
    EnableImmediateSettlement, Custodian, IntegrationTags, SecondaryCustodians,
    JointOwners, OwnershipTier, OwnershipEvidenceRef
)
SELECT ?, 0, NULL, ?, 0, 1,
       '[]', 0, 0, 0, NULL,
       NULL, 'QUARANTINED', SYSUTCDATETIME(), SYSUTCDATETIME(), ?,
       1, ?, ?, '[]', '[]', ?,
       0, 0, 0,
       0, '', ?, '[]',
       '[]', 0, ''
WHERE NOT EXISTS (SELECT 1 FROM fabric.Vaults WHERE Id = ?)
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO fabric.VaultBalances
    (VaultId, Currency, AvailableBalance, ReservedBalance, UpdatedAt)
SELECT ?, ?, 0, 0, SYSUTCDATETIME()
WHERE NOT EXISTS (SELECT 1 FROM fabric.VaultBalances WHERE VaultId = ?)
"""

VERIFY_SQL = r"""
SELECT v.Balance, v.IsLocked, v.Currency, v.DailyLimit, v.PerTxLimit,
       v.WeeklyLimit, b.AvailableBalance, b.ReservedBalance
  FROM fabric.Vaults v
  JOIN fabric.VaultBalances b ON b.VaultId = v.Id
 WHERE v.Id = ?
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.bank.create",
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
    offending = sorted(
        key
        for key in parameters
        if key.replace("_", "").lower() in FORBIDDEN_PARAMETER_KEYS
    )
    if offending:
        fail(
            correlation_id,
            "funding or unlock parameters are not accepted by a creation runbook",
            forbiddenParameters=offending,
        )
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


def load_declaration(parameters: dict[str, Any], correlation_id: str) -> dict[str, Any]:
    ref = parameters.get("bankDeclarationRef")
    if not isinstance(ref, str) or not ref:
        fail(correlation_id, "bankDeclarationRef is required")
    normalised = ref.replace("\\", "/")
    if not normalised.startswith(DECLARATION_ROOT) or ".." in normalised:
        fail(correlation_id, "bankDeclarationRef must be a path under config/vaults/")
    if not normalised.endswith((".yaml", ".yml")):
        fail(correlation_id, "bankDeclarationRef must be a YAML declaration")
    repo_root = os.environ.get("KORENET_REPO_ROOT", os.getcwd())
    path = os.path.join(repo_root, normalised)
    if not os.path.isfile(path):
        fail(correlation_id, "bank declaration not found", declarationRef=normalised)
    try:
        import yaml
    except ImportError as exc:
        fail(correlation_id, "pyyaml is required", error=str(exc))
    try:
        with open(path, "r", encoding="utf-8") as handle:
            declaration = yaml.safe_load(handle)
    except Exception as exc:
        fail(correlation_id, "bank declaration could not be parsed", error=str(exc))
    if not isinstance(declaration, dict):
        fail(correlation_id, "bank declaration must be a mapping")
    return declaration


<<<<<<< origin/main
=======
def validate_currency_binding(
    currency: str, entry: dict[str, Any], correlation_id: str
) -> None:
    if CURRENCY_PATTERN.match(currency):
        if currency == "XXX":
            fail(correlation_id, "a deliberately created vault must state a real currency")
        return

    required = CANONICAL_TOKEN_CURRENCIES.get(currency)
    if required is None:
        fail(
            correlation_id,
            "currency must be an ISO 4217 alphabetic code or a canonical token instrument",
            currency=currency,
        )

    asset = entry.get("asset")
    if not isinstance(asset, dict):
        fail(correlation_id, "token currency requires a declared asset binding", currency=currency)
    actual = {
        "chainId": asset.get("chainId"),
        "contract": str(asset.get("contract") or "").lower(),
        "decimals": asset.get("decimals"),
        "tokenSymbol": str(asset.get("tokenSymbol") or "").lower(),
    }
    if actual != required:
        fail(
            correlation_id,
            "token currency asset binding is not canonical",
            currency=currency,
            required=required,
            actual=actual,
        )


>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
def resolve_declared_vault(
    declaration: dict[str, Any], parameters: dict[str, Any], correlation_id: str
) -> dict[str, Any]:
    """The requested vault must already be named in the reviewed declaration."""
    vault_id = parameters.get("vaultId")
    if not isinstance(vault_id, str) or not VAULT_ID_PATTERN.match(vault_id):
        fail(correlation_id, "vaultId is required and must be an uppercase handle")

    bic = (declaration.get("bank") or {}).get("swiftBic")
    if not isinstance(bic, str) or not BIC_PATTERN.match(bic):
        fail(correlation_id, "declaration does not carry a valid bank.swiftBic")

    declared = [
        entry
        for entry in (declaration.get("vaults") or [])
        if isinstance(entry, dict) and entry.get("vault_id") == vault_id
    ]
    if not declared:
        fail(
            correlation_id,
            "vaultId is not declared in the bank declaration",
            vaultId=vault_id,
            declaredVaultIds=[
                entry.get("vault_id")
                for entry in (declaration.get("vaults") or [])
                if isinstance(entry, dict)
            ],
        )
    entry = declared[0]

    currency = parameters.get("currency") or entry.get("currency")
<<<<<<< origin/main
    if not isinstance(currency, str) or not CURRENCY_PATTERN.match(currency):
        fail(correlation_id, "currency must be an ISO 4217 alphabetic code")
    if currency == "XXX":
        fail(correlation_id, "a deliberately created vault must state a real currency")
=======
    if not isinstance(currency, str) or not currency:
        fail(correlation_id, "currency is required")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    if currency != entry.get("currency"):
        fail(
            correlation_id,
            "currency does not match the declared vault currency",
            requested=currency,
            declared=entry.get("currency"),
        )
<<<<<<< origin/main
=======
    validate_currency_binding(currency, entry, correlation_id)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    type_name = str(entry.get("vault_type") or "standard").strip().lower()
    if type_name not in VAULT_TYPES:
        fail(
            correlation_id, "declared vault_type is not recognised", vaultType=type_name
        )

    return {
        "vaultId": vault_id,
        "bic": bic,
        "currency": currency,
        "vaultType": VAULT_TYPES[type_name],
<<<<<<< origin/main
=======
<<<<<<<< origin/main:Scripts/rb_bank_vault_create_001.py
        "vaultName": entry.get("vault_name") or entry.get("bank_name") or declaration.get("bank", {}).get("name") or vault_id,
        "ownerId": parameters.get("ownerId") if isinstance(parameters.get("ownerId"), str) else str(declaration.get("ownerEntity") or ""),
========
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "vaultName": entry.get("bank_name")
        or declaration.get("bank", {}).get("name")
        or vault_id,
        "ownerId": (
            parameters.get("ownerId")
            if isinstance(parameters.get("ownerId"), str)
            else ""
        ),
<<<<<<< origin/main
=======
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-scripts/rb_bank_vault_create_001.py
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    }


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    declaration = load_declaration(parameters, correlation_id)
    plan = resolve_declared_vault(declaration, parameters, correlation_id)

    connection_string = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
    if not connection_string:
        fail(correlation_id, "KORENET_PG_CONNECTION_STRING is required")
<<<<<<< origin/main
    try:
        import psycopg2
    except ImportError as exc:
        fail(correlation_id, "psycopg2 is required", error=str(exc))

    with psycopg2.connect(connection_string) as connection:
        connection.set_session(
            isolation_level="SERIALIZABLE", readonly=not should_execute
        )
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT 1 FROM public."Vaults" WHERE "Id" = %s', (plan["vaultId"],)
            )
            already_exists = cursor.fetchone() is not None

=======
    repo_root = os.environ.get("KORENET_REPO_ROOT", os.getcwd())
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect
    except ImportError as exc:
        fail(correlation_id, "canonical pyodbc connector is required", error=str(exc))

    connection = pyodbc_connect(connection_string, timeout=60)
    try:
        connection.autocommit = False
        cursor = connection.cursor()
        cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        cursor.execute(
            'SELECT 1 FROM fabric.Vaults WHERE Id = ?', (plan["vaultId"],)
        )
        already_exists = cursor.fetchone() is not None

        if not should_execute:
            emit(
                "DRY_RUN",
                correlation_id,
                "vault creation plan generated",
                alreadyExists=already_exists,
                plan=plan,
            )
            connection.rollback()
            return

<<<<<<<< origin/main:Scripts/rb_bank_vault_create_001.py
        if already_exists:
            connection.rollback()
========
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            if not should_execute:
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "vault creation plan generated",
                    alreadyExists=already_exists,
                    plan=plan,
                )
                connection.rollback()
                return

            if already_exists:
                connection.rollback()
                emit(
                    "COMPLETED",
                    correlation_id,
                    "vault already exists; nothing to create",
                    createdVaults=0,
                    vaultId=plan["vaultId"],
                )
                return

            audit = json.dumps(
                {
                    "event": "BANK_VAULT_CREATED_ZERO_BALANCE_LOCKED",
                    "correlationId": correlation_id,
                    "swiftBic": plan["bic"],
                    "declarationRef": parameters.get("bankDeclarationRef"),
                },
                separators=(",", ":"),
            )
            tags = [
                "bank-vault-create",
                "zero-balance",
                "locked",
                f"bic-{plan['bic'].lower()}",
            ]
            cursor.execute(
                INSERT_VAULT_SQL,
                (
                    plan["vaultId"],
                    plan["ownerId"],
                    plan["vaultType"],
                    audit,
                    plan["currency"],
                    plan["vaultName"],
<<<<<<< origin/main
                    tags,
=======
                    json.dumps(tags, separators=(",", ":")),
                    plan["vaultId"],
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "vault insert did not affect exactly one row")

<<<<<<< origin/main
            cursor.execute(INSERT_BALANCE_SQL, (plan["vaultId"], plan["currency"]))
=======
            cursor.execute(
                INSERT_BALANCE_SQL,
                (plan["vaultId"], plan["currency"], plan["vaultId"]),
            )
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "balance insert did not affect exactly one row")

            cursor.execute(VERIFY_SQL, (plan["vaultId"],))
            row = cursor.fetchone()
            if row is None:
                connection.rollback()
                fail(correlation_id, "created vault could not be read back")
            balance, is_locked, currency, daily, per_tx, weekly, available, reserved = (
                row
            )
            if (
                balance != 0
                or available != 0
                or reserved != 0
                or not is_locked
                or currency != plan["currency"]
                or daily != 0
                or per_tx != 0
                or weekly != 0
            ):
                connection.rollback()
                fail(
                    correlation_id,
                    "post-create invariant failed",
                    balance=balance,
                    isLocked=is_locked,
                    currency=currency,
                    availableBalance=available,
                    reservedBalance=reserved,
                )

            connection.commit()
<<<<<<< origin/main
            emit(
                "COMPLETED",
                correlation_id,
                "bank vault created locked at zero balance",
                createdVaults=1,
                vaultId=plan["vaultId"],
                swiftBic=plan["bic"],
                currency=plan["currency"],
                isLocked=True,
            )
=======
>>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f:retired/pg-scripts/rb_bank_vault_create_001.py
            emit(
                "COMPLETED",
                correlation_id,
                "vault already exists; nothing to create",
                createdVaults=0,
                vaultId=plan["vaultId"],
            )
            return

        audit = json.dumps(
            {
                "event": "BANK_VAULT_CREATED_ZERO_BALANCE_LOCKED",
                "correlationId": correlation_id,
                "swiftBic": plan["bic"],
                "declarationRef": parameters.get("bankDeclarationRef"),
            },
            separators=(",", ":"),
        )
        tags = [
            "bank-vault-create",
            "zero-balance",
            "locked",
            f"bic-{plan['bic'].lower()}",
        ]
        cursor.execute(
            INSERT_VAULT_SQL,
            (
                plan["vaultId"],
                plan["vaultType"],
                audit,
                plan["currency"],
                plan["vaultName"],
                plan["ownerId"],
                json.dumps(tags),
                plan["vaultId"],
            ),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            fail(correlation_id, "vault insert did not affect exactly one row")

        cursor.execute(INSERT_BALANCE_SQL, (plan["vaultId"], plan["currency"], plan["vaultId"]))
        if cursor.rowcount != 1:
            connection.rollback()
            fail(correlation_id, "balance insert did not affect exactly one row")

        cursor.execute(VERIFY_SQL, (plan["vaultId"],))
        row = cursor.fetchone()
        if row is None:
            connection.rollback()
            fail(correlation_id, "created vault could not be read back")
        balance, is_locked, currency, daily, per_tx, weekly, available, reserved = row
        if (
            balance != 0
            or available != 0
            or reserved != 0
            or not is_locked
            or currency != plan["currency"]
            or daily != 0
            or per_tx != 0
            or weekly != 0
        ):
            connection.rollback()
            fail(
                correlation_id,
                "post-create invariant failed",
                balance=balance,
                isLocked=is_locked,
                currency=currency,
                availableBalance=available,
                reservedBalance=reserved,
            )

        connection.commit()
        emit(
            "COMPLETED",
            correlation_id,
            "bank vault created locked at zero balance",
            createdVaults=1,
            vaultId=plan["vaultId"],
            swiftBic=plan["bic"],
            currency=plan["currency"],
            isLocked=True,
        )
    finally:
        connection.close()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


if __name__ == "__main__":
    run()
