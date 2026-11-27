#!/usr/bin/env python3
"""Attribute one bank-confirmed statement credit to a vault balance.

This is the only sanctioned way a vault balance becomes non-zero. It does not move
money and cannot originate an amount: the figure is read from a captured bank
statement entry, and the resulting balance is RECOMPUTED from the attribution table
rather than incremented, so a balance is always reconstructible from its evidence.

Refuses, in order: a debit, a reversal, a currency that disagrees with the vault, an
entry already attributed, and any caller-supplied amount.
"""

from __future__ import annotations

import json
import os
import pathlib as _sqle_plib
import sys as _sqle_sys
from datetime import datetime, timezone
from typing import Any

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_cmd as _sql_cmd
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import sql_errors as _sql_errors
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ATTRIBUTE_BANK_CONFIRMED_CREDIT_TO_VAULT"

# The amount is evidence, never an argument. A caller who supplies one is trying to
# decide the figure rather than read it, so the request is refused outright.
FORBIDDEN_PARAMETERS = ("amount", "balance", "availableBalance", "currency", "hydrate")

ENTRY_SQL = r"""
SELECT e.id, e.statement_id, e.credit_debit, e.is_reversal, e.amount, e.currency,
       e.value_date, e.narrative, e.uetr,
       s.account, s.statement_reference, s.source, s.bank_name, s.swift
  FROM settlement.inward_statement_entries e
  JOIN settlement.inward_statements s ON s.id = e.statement_id
 WHERE e.id = ?
"""

INSERT_ATTRIBUTION_SQL = r"""
MERGE settlement.vault_attributions WITH (HOLDLOCK) AS tgt
USING (SELECT ? AS statement_entry_id) AS src
  ON tgt.statement_entry_id = src.statement_entry_id
WHEN NOT MATCHED THEN INSERT (
    vault_id, statement_entry_id, statement_id, amount, currency, account,
    evidence_ref, runbook_id, correlation_id, attributed_by
) VALUES (?, src.statement_entry_id, ?, ?, ?, ?, ?, ?, ?, ?);
"""

# Recomputed from evidence, never incremented -- an increment would drift silently
# if a single run were ever retried.
RECOMPUTE_BALANCE_SQL = r"""
UPDATE b
   SET "AvailableBalance" = COALESCE((
           SELECT sum(a.amount) FROM settlement.vault_attributions a
            WHERE a.vault_id = b."VaultId"), 0),
       "UpdatedAt" = SYSUTCDATETIME()
  FROM dbo."VaultBalances" b
 WHERE b."VaultId" = ?
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.attribution.confirmed.credit",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "amountOriginatedByCaller": False,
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
            "the amount is read from bank evidence and cannot be supplied",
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
    if (
        not isinstance(parameters.get("vaultId"), str)
        or not parameters["vaultId"].strip()
    ):
        fail(correlation_id, "vaultId is required")
    if (
        not isinstance(parameters.get("statementEntryId"), str)
        or not parameters["statementEntryId"].strip()
    ):
        fail(correlation_id, "statementEntryId is required")
    return parameters.get("execute") is True


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    vault_id = parameters["vaultId"].strip()
    entry_id = parameters["statementEntryId"].strip()
    actor = os.environ.get("KORENET_RUNBOOK_ACTOR", "runbook-executor")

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
                'SELECT "Currency", "IsLocked" FROM dbo."Vaults" WHERE "Id" = ?',
                (vault_id,),
            )
            vault = cursor.fetchone()
            if vault is None:
                fail(correlation_id, "vault is not registered", vaultId=vault_id)
            vault_currency = (vault[0] or "").upper()

            try:
                cursor.execute(ENTRY_SQL, (entry_id,))
            except Exception as exc:  # malformed uuid is a caller error, not a crash
                connection.rollback()
                fail(
                    correlation_id,
                    "statementEntryId is not a valid identifier",
                    error=str(exc),
                )
            entry = cursor.fetchone()
            if entry is None:
                fail(
                    correlation_id,
                    "statement entry not found",
                    statementEntryId=entry_id,
                )

            columns = [c[0] for c in cursor.description]
            e = dict(zip(columns, entry))

            if (e["credit_debit"] or "").upper() not in {"CRDT", "CREDIT", "C"}:
                fail(
                    correlation_id,
                    "statement entry is not a credit",
                    creditDebit=e["credit_debit"],
                )
            if e["is_reversal"]:
                fail(correlation_id, "statement entry is a reversal")
            if e["amount"] is None or e["amount"] <= 0:
                fail(
                    correlation_id,
                    "statement entry has no positive amount",
                    amount=e["amount"],
                )
            entry_currency = (e["currency"] or "").upper()
            if entry_currency != vault_currency:
                fail(
                    correlation_id,
                    "entry currency does not match the vault currency",
                    entryCurrency=entry_currency,
                    vaultCurrency=vault_currency,
                )

            cursor.execute(
                "SELECT vault_id FROM settlement.vault_attributions WHERE statement_entry_id = ?",
                (entry_id,),
            )
            already = cursor.fetchone()
            if already is not None:
                fail(
                    correlation_id,
                    "statement entry has already been attributed",
                    attributedToVaultId=already[0],
                )

            if not should_execute:
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "attribution plan generated",
                    vaultId=vault_id,
                    statementEntryId=entry_id,
                    amount=e["amount"],
                    currency=entry_currency,
                    bankAccount=e["account"],
                    statementReference=e["statement_reference"],
                    source=e["source"],
                    bankName=e["bank_name"],
                    valueDate=e["value_date"],
                )
                connection.rollback()
                return

            cursor.execute(
                INSERT_ATTRIBUTION_SQL,
                (
                    entry_id,
                    vault_id,
                    e["statement_id"],
                    e["amount"],
                    entry_currency,
                    e["account"],
                    e["statement_reference"],
                    RUNBOOK_ID,
                    correlation_id,
                    actor,
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "attribution was not inserted")

            cursor.execute(RECOMPUTE_BALANCE_SQL, (vault_id,))
            if cursor.rowcount != 1:
                connection.rollback()
                fail(
                    correlation_id,
                    "vault has no balance row to update",
                    vaultId=vault_id,
                )

            cursor.execute(
                """SELECT b."AvailableBalance",
                          COALESCE((SELECT sum(a.amount) FROM settlement.vault_attributions a
                                     WHERE a.vault_id = b."VaultId"), 0)
                     FROM dbo."VaultBalances" b WHERE b."VaultId" = ?""",
                (vault_id,),
            )
            balance, evidenced = cursor.fetchone()
            if balance != evidenced:
                connection.rollback()
                fail(
                    correlation_id,
                    "balance does not equal the sum of its evidence",
                    balance=balance,
                    evidencedTotal=evidenced,
                )

            connection.commit()
            emit(
                "COMPLETED",
                correlation_id,
                "bank-confirmed credit attributed to vault",
                vaultId=vault_id,
                statementEntryId=entry_id,
                amount=e["amount"],
                currency=entry_currency,
                bankAccount=e["account"],
                statementReference=e["statement_reference"],
                vaultBalanceAfter=balance,
                evidencedTotal=evidenced,
            )


if __name__ == "__main__":
    run()
