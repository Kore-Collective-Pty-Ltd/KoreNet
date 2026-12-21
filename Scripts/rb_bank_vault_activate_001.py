#!/usr/bin/env python3
"""RB-BANK-VAULT-ACTIVATE-001 — unlock a funded declared bank vault and set
movement limits at its funded balance.

Owner-directive activation (2026-12-19): the vault is unlocked and its
Daily/PerTx/Weekly movement limits are set to exactly the funded declared
balance. QUARANTINED compliance is deliberately PRESERVED — bank-side
confirmation (gate F3) remains an external dependency and the compliance
level honestly reflects that it is still outstanding.

Hard rules:
  * The vault must already exist, be funded at exactly the declared amount,
    be locked, QUARANTINED, with all movement limits zero.
  * The amount and currency come ONLY from the declaration.
  * Activation never changes the balance, never asserts bank confirmation,
    never leaves QUARANTINED.
  * Idempotent: re-running against an already-activated vault in exactly the
    target state completes without change; any other state fails.
  * One SERIALIZABLE transaction; any invariant breach rolls back.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

RUNBOOK_ID = "RB-BANK-VAULT-ACTIVATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ACTIVATE_DECLARED_BANK_VAULT_UNLOCK_LIMITS"
DECLARATION_ROOT = "config/vaults/"

SELECT_VAULT_SQL = r"""
SELECT v.Balance, v.IsLocked, v.Currency, v.RegulatoryComplianceLevel,
       v.DailyLimit, v.PerTxLimit, v.WeeklyLimit, v.AuditTrail,
       b.AvailableBalance, b.ReservedBalance
  FROM fabric.Vaults v
  JOIN fabric.VaultBalances b ON b.VaultId = v.Id
 WHERE v.Id = ?
"""

UPDATE_VAULT_SQL = r"""
UPDATE fabric.Vaults
   SET IsLocked = 0, DailyLimit = ?, PerTxLimit = ?, WeeklyLimit = ?,
       LastModified = SYSUTCDATETIME(), AuditTrail = ?
 WHERE Id = ?
"""

VERIFY_SQL = SELECT_VAULT_SQL


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.bank.activate",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "unlocksVault": True,
                "raisesLimits": True,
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
    forbidden = sorted(
        key
        for key in parameters
        if key.replace("_", "").lower()
        in {
            "balance",
            "amount",
            "credit",
            "funding",
            "limit",
            "limits",
            "dailylimit",
            "pertxlimit",
            "weeklylimit",
        }
    )
    if forbidden:
        fail(
            correlation_id,
            "amount or limit parameters are not accepted; values come from the declaration only",
            forbiddenParameters=forbidden,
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


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)

    vault_id = parameters.get("vaultId")
    if not isinstance(vault_id, str) or not vault_id:
        fail(correlation_id, "vaultId is required")

    declaration = load_declaration(parameters, correlation_id)
    amount, currency = resolve_declaration_amount(declaration, vault_id, correlation_id)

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
            fail(correlation_id, "vault does not exist", vaultId=vault_id)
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
        daily = Decimal(str(daily))
        per_tx = Decimal(str(per_tx))
        weekly = Decimal(str(weekly))

        if live_currency != currency:
            connection.rollback()
            fail(
                correlation_id,
                "vault currency mismatch with declaration",
                vaultId=vault_id,
            )
        if compliance != "QUARANTINED":
            connection.rollback()
            fail(
                correlation_id,
                "vault is not QUARANTINED; unexpected compliance state",
                compliance=compliance,
            )
        if balance != amount or available != amount or reserved != 0:
            connection.rollback()
            fail(
                correlation_id,
                "vault is not funded at exactly the declared amount; fund first",
                vaultId=vault_id,
                balance=str(balance),
                available=str(available),
                reserved=str(reserved),
                declaredAmount=str(amount),
            )

        already_active = (
            not is_locked and daily == amount and per_tx == amount and weekly == amount
        )
        if not should_execute:
            emit(
                "DRY_RUN",
                correlation_id,
                "activation plan generated",
                vaultId=vault_id,
                amount=str(amount),
                currency=currency,
                currentlyLocked=bool(is_locked),
                alreadyActive=already_active,
                targetLimits={
                    "daily": str(amount),
                    "perTx": str(amount),
                    "weekly": str(amount),
                },
            )
            connection.rollback()
            return

        if already_active:
            connection.rollback()
            emit(
                "COMPLETED",
                correlation_id,
                "vault already activated in exactly the target state; nothing to do",
                vaultId=vault_id,
                activatedVaults=0,
            )
            return

        if not is_locked and (daily != 0 or per_tx != 0 or weekly != 0):
            connection.rollback()
            fail(
                correlation_id,
                "vault is partially activated in an unexpected state; refusing to guess",
                vaultId=vault_id,
                isLocked=bool(is_locked),
                daily=str(daily),
                perTx=str(per_tx),
                weekly=str(weekly),
            )

        activation_event = {
            "event": "BANK_VAULT_ACTIVATED_OWNER_DIRECTIVE",
            "correlationId": correlation_id,
            "activationByOwnerDirective": "2026-12-19",
            "limitsSetToFundedBalance": str(amount),
            "bankConfirmationPending": True,
            "compliancePreserved": "QUARANTINED",
            "activatedAt": datetime.now(timezone.utc).isoformat(),
        }
        existing_audit = audit_trail or ""
        try:
            parsed = json.loads(existing_audit) if existing_audit else None
        except Exception:
            parsed = None
        if isinstance(parsed, list):
            events = parsed + [activation_event]
        elif isinstance(parsed, dict):
            events = [parsed, activation_event]
        elif existing_audit:
            events = [{"legacyAudit": existing_audit}, activation_event]
        else:
            events = [activation_event]
        new_audit = json.dumps(events, separators=(",", ":"))

        famt = float(amount)
        require_autonomy(cursor, "bank_vault_activate", dialect="mssql")
        cursor.execute(UPDATE_VAULT_SQL, (famt, famt, famt, new_audit, vault_id))
        if cursor.rowcount != 1:
            connection.rollback()
            fail(correlation_id, "activation update did not affect exactly one row")

        cursor.execute(VERIFY_SQL, (vault_id,))
        row = cursor.fetchone()
        if row is None:
            connection.rollback()
            fail(correlation_id, "activated vault could not be read back")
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
            or v_locked
            or v_currency != currency
            or v_compliance != "QUARANTINED"
            or Decimal(str(v_daily)) != amount
            or Decimal(str(v_per_tx)) != amount
            or Decimal(str(v_weekly)) != amount
        ):
            connection.rollback()
            fail(
                correlation_id,
                "post-activation invariant failed",
                vaultId=vault_id,
                isLocked=bool(v_locked),
                daily=str(v_daily),
                perTx=str(v_per_tx),
                weekly=str(v_weekly),
                compliance=v_compliance,
            )

        connection.commit()
        emit(
            "COMPLETED",
            correlation_id,
            "bank vault activated: unlocked, limits at funded balance, QUARANTINED preserved pending bank confirmation",
            vaultId=vault_id,
            amount=str(amount),
            currency=currency,
            limits={"daily": str(amount), "perTx": str(amount), "weekly": str(amount)},
            compliance=v_compliance,
            bankConfirmationPending=True,
            activatedVaults=1,
        )
    finally:
        connection.close()


if __name__ == "__main__":
    run()
