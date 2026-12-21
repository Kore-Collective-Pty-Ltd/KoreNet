#!/usr/bin/env python3
"""RB-BANK-VAULT-FUND-001 — fund a declared bank vault to its declared balance.

Governed, fail-closed funding of an existing zero-balance locked vault created by
RB-BANK-VAULT-CREATE-001 (or equivalent). Direct-write pattern identical to the
proven creation path: one SERIALIZABLE transaction against the canonical vault
tables (fabric.Vaults / fabric.VaultBalances) in Azure SQL via the canonical
pyodbc connector.

Funding semantics (hard rules):
  * The vault must already exist, be locked, at zero balance, QUARANTINED.
  * The amount comes ONLY from the vault declaration (never from parameters).
  * The funding must be authorized by a sealed CSRB allocation whose amount,
    currency and receiving vault match exactly.
  * Funding credits balances but NEVER unlocks the vault, NEVER raises limits,
    NEVER asserts bank-side confirmation.
  * Idempotent: re-running against an already-funded vault at exactly the
    declared amount completes without change; any other balance state fails.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

RUNBOOK_ID = "RB-BANK-VAULT-FUND-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "FUND_DECLARED_BANK_VAULT_TO_DECLARED_AMOUNT"
DECLARATION_ROOT = "config/vaults/"
REGISTER_ROOT = "config/blockchain/"

SELECT_VAULT_SQL = r"""
SELECT v.Balance, v.IsLocked, v.Currency, v.RegulatoryComplianceLevel,
       v.DailyLimit, v.PerTxLimit, v.WeeklyLimit, v.AuditTrail,
       b.AvailableBalance, b.ReservedBalance
  FROM fabric.Vaults v
  JOIN fabric.VaultBalances b ON b.VaultId = v.Id
 WHERE v.Id = ?
"""

UPDATE_BALANCE_SQL = r"""
UPDATE fabric.VaultBalances
   SET AvailableBalance = ?, ReservedBalance = 0, UpdatedAt = SYSUTCDATETIME()
 WHERE VaultId = ? AND Currency = ?
"""

UPDATE_VAULT_SQL = r"""
UPDATE fabric.Vaults
   SET Balance = ?, LastModified = SYSUTCDATETIME(), AuditTrail = ?
 WHERE Id = ?
"""

VERIFY_SQL = SELECT_VAULT_SQL


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.bank.fund",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": True,
                "unlocksVault": False,
                "raisesLimits": False,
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
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")
    return parameters.get("execute") is True


def load_yaml_ref(
    ref: Any, root: str, kind: str, correlation_id: str
) -> dict[str, Any]:
    if not isinstance(ref, str) or not ref:
        fail(correlation_id, f"{kind} reference is required")
    normalised = ref.replace("\\", "/")
    if not normalised.startswith(root) or ".." in normalised:
        fail(correlation_id, f"{kind} reference must be a path under {root}")
    if not normalised.endswith((".yaml", ".yml", ".json")):
        fail(correlation_id, f"{kind} reference must be yaml/json")
    repo_root = os.environ.get("KORENET_REPO_ROOT", os.getcwd())
    path = os.path.join(repo_root, normalised)
    if not os.path.isfile(path):
        fail(correlation_id, f"{kind} not found", ref=normalised)
    try:
        if normalised.endswith(".json"):
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        import yaml

        with open(path, "r", encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except Exception as exc:
        fail(correlation_id, f"{kind} could not be parsed", error=str(exc))


def resolve_declaration_amount(
    declaration: dict[str, Any], vault_id: str, correlation_id: str
) -> tuple[Decimal, str]:
    for entry in declaration.get("vaults") or []:
        if entry.get("vault_id") == vault_id:
            currency = entry.get("currency")
            amount = entry.get("declared_balance_usd") or entry.get(
                "declared_balance_m1"
            )
            if amount is None:
                amount = entry.get("balance")
            if amount is None or not currency:
                fail(
                    correlation_id,
                    "declaration entry lacks amount or currency",
                    vaultId=vault_id,
                )
            return Decimal(str(amount)), str(currency)
    fail(correlation_id, "vault not present in declaration", vaultId=vault_id)
    raise SystemExit(1)


def resolve_allocation(
    register: dict[str, Any],
    vault_id: str,
    amount: Decimal,
    currency: str,
    correlation_id: str,
) -> dict[str, Any]:
    seal = register.get("seal") or {}
    if seal.get("status") != "SEALED":
        fail(correlation_id, "allocation register is not sealed")
    for alloc in register.get("allocations") or []:
        if alloc.get("receivingVaultId") != vault_id:
            continue
        if alloc.get("status") != "AUTHORIZED_FOR_GOVERNED_DISBURSEMENT":
            fail(
                correlation_id,
                "allocation not authorized for governed disbursement",
                allocationId=alloc.get("id"),
            )
        if (
            Decimal(str(alloc.get("amount"))) != amount
            or alloc.get("currency") != currency
        ):
            fail(
                correlation_id,
                "allocation amount/currency mismatch with declaration",
                allocationId=alloc.get("id"),
                allocationAmount=alloc.get("amount"),
                declarationAmount=str(amount),
            )
        return alloc
    fail(
        correlation_id, "no allocation authorizes funding this vault", vaultId=vault_id
    )
    raise SystemExit(1)


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)

    vault_id = parameters.get("vaultId")
    if not isinstance(vault_id, str) or not vault_id:
        fail(correlation_id, "vaultId is required")

    declaration = load_yaml_ref(
        parameters.get("bankDeclarationRef"),
        DECLARATION_ROOT,
        "bank declaration",
        correlation_id,
    )
    register = load_yaml_ref(
        parameters.get("allocationRegisterRef"),
        REGISTER_ROOT,
        "allocation register",
        correlation_id,
    )
    amount, currency = resolve_declaration_amount(declaration, vault_id, correlation_id)
    allocation = resolve_allocation(
        register, vault_id, amount, currency, correlation_id
    )

    connection_string = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
    if not connection_string:
        fail(correlation_id, "KORENET_PG_CONNECTION_STRING is required")
    repo_root = os.environ.get("KORENET_REPO_ROOT", os.getcwd())
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    try:
        from korenet_infrastructure.gates.autonomy_latch import require_autonomy
        from korenet_infrastructure.persistence.sync_ledger_schema import pyodbc_connect
    except ImportError as exc:
        fail(correlation_id, "canonical pyodbc connector is required", error=str(exc))

    connection = pyodbc_connect(connection_string, timeout=60)
    try:
        connection.autocommit = False
        cursor = connection.cursor()
        cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        cursor.execute(SELECT_VAULT_SQL, (vault_id,))
        row = cursor.fetchone()
        if row is None:
            fail(
                correlation_id,
                "vault does not exist; create it first",
                vaultId=vault_id,
            )
        (
            balance,
            is_locked,
            live_currency,
            compliance,
            daily,
            per_tx,
            weekly,
            audit_trail,
            available,
            reserved,
        ) = row
        balance = Decimal(str(balance))
        available = Decimal(str(available))
        reserved = Decimal(str(reserved))

        base_checks = (
            (bool(is_locked), "vault is not locked"),
            (live_currency == currency, "vault currency mismatch with declaration"),
            (compliance == "QUARANTINED", "vault is not QUARANTINED"),
            (
                Decimal(str(daily)) == 0
                and Decimal(str(per_tx)) == 0
                and Decimal(str(weekly)) == 0,
                "movement limits are not zero",
            ),
            (reserved == 0, "reserved balance is not zero"),
        )
        for ok, reason in base_checks:
            if not ok:
                connection.rollback()
                fail(
                    correlation_id,
                    "pre-funding invariant failed: " + reason,
                    vaultId=vault_id,
                )

        already_funded = balance == amount and available == amount
        if not should_execute:
            emit(
                "DRY_RUN",
                correlation_id,
                "funding plan generated",
                vaultId=vault_id,
                amount=str(amount),
                currency=currency,
                allocationId=allocation.get("id"),
                alreadyFunded=already_funded,
                currentBalance=str(balance),
            )
            connection.rollback()
            return

        if already_funded:
            connection.rollback()
            emit(
                "COMPLETED",
                correlation_id,
                "vault already funded at exactly the declared amount; nothing to do",
                vaultId=vault_id,
                amount=str(amount),
                currency=currency,
                allocationId=allocation.get("id"),
                fundedVaults=0,
            )
            return

        if balance != 0 or available != 0:
            connection.rollback()
            fail(
                correlation_id,
                "vault is neither zero nor exactly funded at the declared amount; refusing to guess",
                vaultId=vault_id,
                currentBalance=str(balance),
                currentAvailable=str(available),
                declaredAmount=str(amount),
            )

        funding_event = {
            "event": "BANK_VAULT_FUNDED_CSRB_ALLOCATION",
            "correlationId": correlation_id,
            "allocationId": allocation.get("id"),
            "allocationRegisterVersion": register.get("amendmentVersion"),
            "amount": str(amount),
            "currency": currency,
            "fundedAt": datetime.now(timezone.utc).isoformat(),
        }
        existing_audit = audit_trail or ""
        try:
            parsed = json.loads(existing_audit) if existing_audit else None
        except Exception:
            parsed = None
        if isinstance(parsed, list):
            events = parsed + [funding_event]
        elif isinstance(parsed, dict):
            events = [parsed, funding_event]
        elif existing_audit:
            events = [{"legacyAudit": existing_audit}, funding_event]
        else:
            events = [funding_event]
        new_audit = json.dumps(events, separators=(",", ":"))

        require_autonomy(cursor, "bank_vault_fund", dialect="mssql")
        cursor.execute(UPDATE_BALANCE_SQL, (float(amount), vault_id, currency))
        if cursor.rowcount != 1:
            connection.rollback()
            fail(correlation_id, "balance update did not affect exactly one row")
        cursor.execute(UPDATE_VAULT_SQL, (float(amount), new_audit, vault_id))
        if cursor.rowcount != 1:
            connection.rollback()
            fail(correlation_id, "vault update did not affect exactly one row")

        cursor.execute(VERIFY_SQL, (vault_id,))
        row = cursor.fetchone()
        if row is None:
            connection.rollback()
            fail(correlation_id, "funded vault could not be read back")
        (
            v_balance,
            v_locked,
            v_currency,
            v_compliance,
            v_daily,
            v_per_tx,
            v_weekly,
            _audit,
            v_available,
            v_reserved,
        ) = row
        if (
            Decimal(str(v_balance)) != amount
            or Decimal(str(v_available)) != amount
            or Decimal(str(v_reserved)) != 0
            or not v_locked
            or v_currency != currency
            or v_compliance != "QUARANTINED"
            or Decimal(str(v_daily)) != 0
            or Decimal(str(v_per_tx)) != 0
            or Decimal(str(v_weekly)) != 0
        ):
            connection.rollback()
            fail(
                correlation_id,
                "post-funding invariant failed",
                vaultId=vault_id,
                balance=str(v_balance),
                available=str(v_available),
                isLocked=bool(v_locked),
                compliance=v_compliance,
            )

        connection.commit()
        emit(
            "COMPLETED",
            correlation_id,
            "bank vault funded to declared amount; remains locked, quarantined, zero-limit",
            vaultId=vault_id,
            amount=str(amount),
            currency=currency,
            allocationId=allocation.get("id"),
            allocationRegisterVersion=register.get("amendmentVersion"),
            fundedVaults=1,
        )
    finally:
        connection.close()


if __name__ == "__main__":
    run()
