#!/usr/bin/env python3
"""Create one declared bank vault as a locked, zero-balance canonical record.

A vault may only be created if a reviewed declaration file under config/vaults/
already names it. No declaration, no vault. The runbook never funds, unlocks, or
raises a limit - those remain separate, separately-confirmed operations.
"""

from __future__ import annotations

import json
import os
import re
import sys as _sqle_sys
import pathlib as _sqle_plib
from datetime import datetime, timezone
from typing import Any

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

RUNBOOK_ID = "RB-BANK-VAULT-CREATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "CREATE_DECLARED_BANK_VAULT_ZERO_BALANCE"

DECLARATION_ROOT = "config/vaults/"
VAULT_ID_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,63}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
BIC_PATTERN = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")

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
}

INSERT_VAULT_SQL = r"""
MERGE dbo."Vaults" WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS "Id") AS src ON tgt."Id" = src."Id"
WHEN NOT MATCHED THEN INSERT (
    "Id", "OwnerId", "Balance", "VaultType", "OrganizationType",
    "IsPayLockXVault", "MultiSigThreshold", "AuthorizedSigners",
    "WeeklyLimit", "DailyLimit", "PerTxLimit", "RegulatoryComplianceLevel",
    "CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency",
    "VaultName", "PairedWallets", "IssuedCards", "IntegrationTags"
) VALUES (
    src."Id", ?, 0, ?, 0, 0, 1, '{}', 0, 0, 0, 'QUARANTINED',
    SYSUTCDATETIME(), SYSUTCDATETIME(), ?, 1, ?, ?, '{}', '{}', ?
);
"""

INSERT_BALANCE_SQL = r"""
MERGE dbo."VaultBalances" WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS "VaultId") AS src ON tgt."VaultId" = src."VaultId"
WHEN NOT MATCHED THEN INSERT
    ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
VALUES (src."VaultId", ?, 0, 0, SYSUTCDATETIME());
"""

VERIFY_SQL = r"""
SELECT v."Balance", v."IsLocked", v."Currency", v."DailyLimit", v."PerTxLimit",
       v."WeeklyLimit", b."AvailableBalance", b."ReservedBalance"
  FROM dbo."Vaults" v
  JOIN dbo."VaultBalances" b ON b."VaultId" = v."Id"
 WHERE v."Id" = ?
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
        key for key in parameters if key.replace("_", "").lower() in FORBIDDEN_PARAMETER_KEYS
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
    if not isinstance(currency, str) or not CURRENCY_PATTERN.match(currency):
        fail(correlation_id, "currency must be an ISO 4217 alphabetic code")
    if currency == "XXX":
        fail(correlation_id, "a deliberately created vault must state a real currency")
    if currency != entry.get("currency"):
        fail(
            correlation_id,
            "currency does not match the declared vault currency",
            requested=currency,
            declared=entry.get("currency"),
        )

    type_name = str(entry.get("vault_type") or "standard").strip().lower()
    if type_name not in VAULT_TYPES:
        fail(correlation_id, "declared vault_type is not recognised", vaultType=type_name)

    return {
        "vaultId": vault_id,
        "bic": bic,
        "currency": currency,
        "vaultType": VAULT_TYPES[type_name],
        "vaultName": entry.get("bank_name") or declaration.get("bank", {}).get("name") or vault_id,
        "ownerId": parameters.get("ownerId") if isinstance(parameters.get("ownerId"), str) else "",
    }


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    declaration = load_declaration(parameters, correlation_id)
    plan = resolve_declared_vault(declaration, parameters, correlation_id)

    connection_string = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
    if not connection_string:
        fail(correlation_id, "KORENET_SQL_CONNECTION_STRING is required")
    try:
        import pyodbc  # noqa: F401
    except ImportError as exc:
        fail(correlation_id, "pyodbc is required", error=str(exc))

    with _sql_connect(connection_string) as connection:
        connection.set_session(
            isolation_level="SERIALIZABLE", readonly=not should_execute
        )
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT 1 FROM dbo."Vaults" WHERE "Id" = ?', (plan["vaultId"],)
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
                    json.dumps(tags),
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "vault insert did not affect exactly one row")

            cursor.execute(INSERT_BALANCE_SQL, (plan["vaultId"], plan["currency"]))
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


if __name__ == "__main__":
    run()
