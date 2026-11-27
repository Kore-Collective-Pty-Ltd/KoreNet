#!/usr/bin/env python3
"""Register the Pipeline Project treasury vault set as locked, zero-balance records.

Creates the master treasury vault and the Pipeline Project treasury vault (plus one
sibling vault per additional currency, following the VAULT-KORE-TREASURY-<CCY>
precedent, because fabric."VaultBalances" is keyed one row per vault).

Balances are always zero. Limits are copied verbatim from the canonical registry --
this runbook never originates a limit, so granting spend headroom stays a reviewable
change to config/treasury/treasury-accounts-global.yaml rather than a runbook argument.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-PIPELINE-TREASURY-INIT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "REGISTER_PIPELINE_TREASURY_VAULTS_ZERO_BALANCE"

REPO_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = REPO_ROOT / "config" / "treasury" / "treasury-accounts-global.yaml"
PROPOSAL_PATH = (
    REPO_ROOT / "config" / "treasury" / "pipeline-project-treasury.proposal.yaml"
)
PIPELINE_TREASURY_ID = "TREASURY-PIPELINE-PROJECT-USD-001"

# Refused outright rather than ignored: a caller who passes one of these believes it
# will take effect, and silently dropping it is how an unfunded vault gets reported
# as funded.
FORBIDDEN_PARAMETERS = (
    "balance",
    "amount",
    "availableBalance",
    "reservedBalance",
    "fund",
    "funding",
    "hydrate",
    "isLocked",
    "unlock",
    "dailyLimit",
    "weeklyLimit",
    "perTxLimit",
)

# VaultType enum (Fabric.Data/Data/Models/VaultType.cs): 3 Sovereign, 5 Perpetual.
VAULT_TYPE_SOVEREIGN = 3
VAULT_TYPE_PERPETUAL = 5

# SQL Server schema per Fabric.Data/Migrations/20261005092932_SqlServerBaseline.cs:
# tables live in the "fabric" schema, string-array columns are nvarchar(max) JSON
# arrays, and every NOT NULL column without a default is supplied explicitly using
# the VaultRecord model defaults so a raw insert matches what EF would write.
VAULT_COLUMNS = (
    '"Id", "OwnerId", "Balance", "VaultType", "OrganizationType", '
    '"IsPayLockXVault", "MultiSigThreshold", "AuthorizedSigners", '
    '"WeeklyLimit", "DailyLimit", "PerTxLimit", "RegulatoryComplianceLevel", '
    '"CreatedAt", "LastModified", "AuditTrail", "IsLocked", "Currency", '
    '"VaultName", "PairedWallets", "IssuedCards", "IntegrationTags", "Custodian", '
    '"EncryptedOwnerId", "CallableInsuranceBondId", "EnableInfinityFeatures", '
    '"EnableDrawdownManagement", "EnableImmediateSettlement", '
    '"SecondaryCustodians", "JointOwners", "OwnershipTier", "OwnershipEvidenceRef"'
)

INSERT_VAULT_SQL = (
    'INSERT INTO fabric."Vaults" (' + VAULT_COLUMNS + ")\n"
    "SELECT src.* FROM (VALUES (\n"
    "    ?, ?, 0, ?, 0, 0, ?, '[]', ?, ?, ?, ?,\n"
    "    SYSUTCDATETIME(), SYSUTCDATETIME(), ?, 1, ?, ?, '[]', '[]', ?, ?,\n"
    "    '', '', 0, 0, 0, '[]', '[]', 0, ''\n"
    ")) AS src (" + VAULT_COLUMNS + ")\n"
    'WHERE NOT EXISTS (SELECT 1 FROM fabric."Vaults" v WHERE v."Id" = src."Id")'
)

INSERT_BALANCE_SQL = r"""
INSERT INTO fabric."VaultBalances"
    ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT src.* FROM (VALUES (?, ?, 0, 0, SYSUTCDATETIME()))
    AS src ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
WHERE NOT EXISTS (
    SELECT 1 FROM fabric."VaultBalances" b WHERE b."VaultId" = src."VaultId"
)
"""

# fabric.Vaults carries CHECK CK_Vault_Limits_Positive (WeeklyLimit, DailyLimit and
# PerTxLimit > 0). The registry declares zero limits for an immovable treasury, so a
# write would be rejected by the database; refuse up front with a precise reason.
LIMITS_CONSTRAINT = "CK_Vault_Limits_Positive"


def non_positive_limits(context: dict[str, Any]) -> dict[str, Any]:
    return {
        name: context[name]
        for name in ("dailyLimit", "weeklyLimit", "perTxLimit")
        if not context[name] or context[name] <= 0
    }


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "pipeline.treasury.vault.registration",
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
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    supplied = [name for name in FORBIDDEN_PARAMETERS if name in parameters]
    if supplied:
        fail(
            correlation_id,
            "this runbook refuses funding or unlock parameters",
            forbiddenParameters=supplied,
        )
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    return parameters.get("execute") is True


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path, correlation_id: str) -> dict[str, Any]:
    if not path.is_file():
        fail(correlation_id, "required config file is absent", path=str(path))
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        fail(
            correlation_id,
            "config file is not valid YAML",
            path=str(path),
            error=str(exc),
        )
    if not isinstance(loaded, dict):
        fail(correlation_id, "config file must be a mapping", path=str(path))
    return loaded


def resolve_currencies(
    parameters: dict[str, Any], base: str, correlation_id: str
) -> list[str]:
    requested = parameters.get("currencies", [base])
    if not isinstance(requested, list) or not requested:
        fail(correlation_id, "currencies must be a non-empty list")
    codes: list[str] = []
    for entry in requested:
        if not isinstance(entry, str) or len(entry) != 3 or not entry.isalpha():
            fail(correlation_id, "each currency must be a 3-letter code", value=entry)
        code = entry.upper()
        if code not in codes:
            codes.append(code)
    if base not in codes:
        codes.insert(0, base)
    return codes


def build_plan(
    registry: dict[str, Any],
    proposal: dict[str, Any],
    parameters: dict[str, Any],
    correlation_id: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    master = registry.get("masterTreasury")
    if not isinstance(master, dict) or not master.get("vaultId"):
        fail(correlation_id, "registry masterTreasury.vaultId is absent")

    accounts = registry.get("treasuryAccounts")
    if not isinstance(accounts, list):
        fail(correlation_id, "registry treasuryAccounts is absent")
    declared = next(
        (
            a
            for a in accounts
            if isinstance(a, dict) and a.get("treasuryId") == PIPELINE_TREASURY_ID
        ),
        None,
    )
    if declared is None:
        fail(
            correlation_id,
            "pipeline treasury is not declared in the registry",
            treasuryId=PIPELINE_TREASURY_ID,
        )

    limits = declared.get("limits") if isinstance(declared.get("limits"), dict) else {}
    daily = limits.get("dailyOutflowLimit", 0) or 0
    maximum = limits.get("maximumBalance", 0) or 0
    movement_allowed = bool(
        (declared.get("mirror") or {}).get("movementAllowed", False)
    )

    # A declared limit above zero on a treasury that may not move funds is a
    # contradictory declaration; refuse rather than silently granting headroom.
    if not movement_allowed and (daily or maximum):
        fail(
            correlation_id,
            "registry declares non-zero limits on a treasury with movementAllowed=false",
            dailyOutflowLimit=daily,
            maximumBalance=maximum,
        )

    vault_id = proposal.get("vaultId")
    vault_name = proposal.get("vaultName") or vault_id
    if not vault_id:
        fail(correlation_id, "proposal vaultId is absent")

    base_currency = str(proposal.get("mirror", {}).get("baseCurrency") or "USD").upper()
    currencies = resolve_currencies(parameters, base_currency, correlation_id)
    threshold = int(master.get("multiSigThreshold") or 1)

    plan: list[dict[str, Any]] = [
        {
            "vaultId": master["vaultId"],
            "vaultName": master.get("name") or master["vaultId"],
            "currency": str(master.get("baseCurrency") or "USD").upper(),
            "vaultType": VAULT_TYPE_SOVEREIGN,
            "role": "MASTER_TREASURY",
        }
    ]
    for code in currencies:
        plan.append(
            {
                "vaultId": vault_id if code == base_currency else f"{vault_id}-{code}",
                "vaultName": (
                    vault_name if code == base_currency else f"{vault_name} ({code})"
                ),
                "currency": code,
                "vaultType": VAULT_TYPE_PERPETUAL,
                "role": (
                    "PIPELINE_TREASURY"
                    if code == base_currency
                    else "PIPELINE_TREASURY_CCY"
                ),
            }
        )

    context = {
        "koreId": proposal.get("koreId"),
        "multiSigThreshold": threshold,
        "dailyLimit": daily,
        "weeklyLimit": daily,
        "perTxLimit": maximum,
        "movementAllowed": movement_allowed,
        "registrySha256": sha256_of(REGISTRY_PATH),
        "proposalSha256": sha256_of(PROPOSAL_PATH),
        "complianceLevel": "DECLARED_NOT_VERIFIED",
        "custodian": master.get("name") or "KoreNet Master Treasury",
    }
    return plan, context


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)

    registry = load_yaml(REGISTRY_PATH, correlation_id)
    proposal = load_yaml(PROPOSAL_PATH, correlation_id)
    plan, context = build_plan(registry, proposal, parameters, correlation_id)

    blocked_limits = non_positive_limits(context)
    if should_execute and blocked_limits:
        fail(
            correlation_id,
            f"fabric.Vaults {LIMITS_CONSTRAINT} requires positive limits; the "
            "registry declares non-positive limits for this treasury, so the insert "
            "would be rejected. Owner decision required: set limits in "
            "config/treasury/treasury-accounts-global.yaml or amend the constraint",
            constraint=LIMITS_CONSTRAINT,
            nonPositiveLimits=blocked_limits,
            sourcedFrom=str(REGISTRY_PATH.relative_to(REPO_ROOT)),
        )

    try:
        import pathlib as _sqle_plib
        import sys as _sqle_sys

        for _sqle_d in [
            *_sqle_plib.Path(__file__).resolve().parents,
            _sqle_plib.Path.cwd(),
        ]:
            if (_sqle_d / "Scripts" / "_sql_env.py").exists():
                _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
                break
        from _sql_env import connect as _sql_connect
        from _sql_env import sql_cmd as _sql_cmd
        from _sql_env import sql_connection_string as _sql_connstr
        from _sql_env import sql_errors as _sql_errors  # noqa: E402
        from _sql_env import try_sql_connection_string as _sql_connstr_opt
    except ImportError as exc:
        fail(correlation_id, "pyodbc/_sql_env is required", error=str(exc))

    connection_string = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
    if not connection_string:
        fail(correlation_id, "KORENET_SQL_CONNECTION_STRING is required")

    vault_ids = [entry["vaultId"] for entry in plan]

    with _sql_connect(connection_string) as connection:
        connection.set_session(readonly=not should_execute)
        # _sql_env.set_session has no isolation argument; set it explicitly.
        connection.set_isolation_level("SERIALIZABLE")
        with connection.cursor() as cursor:
            # ANY($1) is expanded to a parameterised IN list by _sql_env.
            cursor.execute(
                'SELECT "Id" FROM fabric."Vaults" WHERE "Id" = ANY($1)', (vault_ids,)
            )
            existing = {row[0] for row in cursor.fetchall()}
            pending = [entry for entry in plan if entry["vaultId"] not in existing]

            if not should_execute:
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "registration plan generated",
                    plannedVaults=len(plan),
                    alreadyPresent=len(existing),
                    toCreate=len(pending),
                    limits={
                        "dailyLimit": context["dailyLimit"],
                        "weeklyLimit": context["weeklyLimit"],
                        "perTxLimit": context["perTxLimit"],
                        "sourcedFrom": str(REGISTRY_PATH.relative_to(REPO_ROOT)),
                    },
                    executable=not blocked_limits,
                    executionBlocker=(
                        {
                            "constraint": LIMITS_CONSTRAINT,
                            "nonPositiveLimits": blocked_limits,
                        }
                        if blocked_limits
                        else None
                    ),
                    plan=plan,
                    context=context,
                )
                connection.rollback()
                return

            created: list[str] = []
            for entry in plan:
                audit = json.dumps(
                    {
                        "event": "PIPELINE_TREASURY_VAULT_REGISTERED_ZERO_BALANCE",
                        "correlationId": correlation_id,
                        "runbookId": RUNBOOK_ID,
                        "role": entry["role"],
                        "koreId": context["koreId"],
                        "registrySha256": context["registrySha256"],
                        "proposalSha256": context["proposalSha256"],
                    },
                    separators=(",", ":"),
                )
                tags = [
                    "pipeline-treasury-init",
                    "zero-balance",
                    "locked",
                    entry["role"].lower().replace("_", "-"),
                ]
                cursor.execute(
                    INSERT_VAULT_SQL,
                    (
                        entry["vaultId"],
                        context["koreId"] or "",
                        entry["vaultType"],
                        context["multiSigThreshold"],
                        context["weeklyLimit"],
                        context["dailyLimit"],
                        context["perTxLimit"],
                        context["complianceLevel"],
                        audit,
                        entry["currency"],
                        entry["vaultName"],
                        json.dumps(tags, separators=(",", ":")),
                        context["custodian"],
                    ),
                )
                if cursor.rowcount == 1:
                    created.append(entry["vaultId"])
                cursor.execute(
                    INSERT_BALANCE_SQL, (entry["vaultId"], entry["currency"])
                )

            cursor.execute(
                """SELECT count(*) FROM fabric."Vaults" v
                    LEFT JOIN fabric."VaultBalances" b ON b."VaultId" = v."Id"
                    WHERE v."Id" = ANY($1)
                      AND (v."Balance" <> 0
                           OR COALESCE(b."AvailableBalance", 0) <> 0
                           OR COALESCE(b."ReservedBalance", 0) <> 0)""",
                (vault_ids,),
            )
            nonzero = cursor.fetchone()[0]

            cursor.execute(
                """SELECT count(*) FROM fabric."Vaults" v
                    WHERE v."Id" = ANY($1)
                      AND NOT EXISTS (SELECT 1 FROM fabric."VaultBalances" b
                                      WHERE b."VaultId" = v."Id")""",
                (vault_ids,),
            )
            missing_balance_rows = cursor.fetchone()[0]

            cursor.execute(
                'SELECT count(*) FROM fabric."Vaults" WHERE "Id" = ANY($1)',
                (vault_ids,),
            )
            registered = cursor.fetchone()[0]

            if nonzero or missing_balance_rows or registered != len(vault_ids):
                connection.rollback()
                fail(
                    correlation_id,
                    "post-registration invariant failed",
                    nonZeroBalances=nonzero,
                    missingBalanceRows=missing_balance_rows,
                    registered=registered,
                    expected=len(vault_ids),
                )

            connection.commit()
            emit(
                "COMPLETED",
                correlation_id,
                "pipeline treasury vault set registered",
                createdVaults=len(created),
                createdVaultIds=created,
                alreadyPresent=len(vault_ids) - len(created),
                registeredVaults=registered,
                nonZeroBalances=0,
                missingBalanceRows=0,
            )


if __name__ == "__main__":
    run()
