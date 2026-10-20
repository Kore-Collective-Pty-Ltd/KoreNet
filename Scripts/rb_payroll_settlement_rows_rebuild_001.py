#!/usr/bin/env python3
"""RB-PAYROLL-SETTLEMENT-ROWS-REBUILD-001 — rebuild collapsed EscrowSettlements rows.

Background: the pre-75f5763255 persistence path keyed escrow settlement rows on
the shared escrow contract address when OnChainEscrowId was empty, so every
payroll settlement overwrote a single row. The authoritative per-settlement
record survives in audit_trail (EscrowSettlementInitiated /
TreasuryQueueSubmission_PRODUCTION / EscrowStep2 / TreasuryFundsReserved) and
on-chain. This script reconstructs one EscrowSettlements row per settlement
escrowId so the dual sign-off gate can operate per instruction.

Gates (fail-closed):
  KORENET_RUNBOOK_ID              must equal the runbook id
  KORENET_CONFIRMATION_PHRASE     exact phrase
  KORENET_RUNBOOK_PARAMETERS      JSON object bound to the signed envelope
      payPeriod    e.g. "2026-09" (required)
      sinceUtc     ISO timestamp lower bound for audit scan (required)
      execute      default false -> plan only, no writes
      executionIntentObject       strict {movesMoney:true, ...}

Requires KORENET_SQL_CONNECTION_STRING (FabricDb). Evidence on the sovereign PVC.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

RUNBOOK_ID = "RB-PAYROLL-SETTLEMENT-ROWS-REBUILD-001"
REQUIRED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

REPO = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = Path(
    os.getenv("KORENET_PAYROLL_EVIDENCE_DIR")
    or (
        Path(os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")) / "payroll_settlement"
        if os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
        else REPO / "deployments" / "payroll_settlement"
    )
)

PURPOSE_RE = re.compile(r"PAYROLL\s+(\d{4}-\d{2}(?:-ACE)?)\s+(EMP-\d+)")
ESCROW_GUID_RE = re.compile(r"\d{8}/[0-9a-f-]{20,}")


def _params() -> dict:
    raw = os.getenv("KORENET_RUNBOOK_PARAMETERS", "")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid KORENET_RUNBOOK_PARAMETERS: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parsed


def _connect():
    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    conn = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not conn:
        raise RuntimeError("KORENET_SQL_CONNECTION_STRING not set")
    return _sql_connect(conn)


def _audit_json(detail):
    if isinstance(detail, (dict, list)):
        return detail
    try:
        return json.loads(detail)
    except Exception:
        return {}


def collect_settlements(cur, pay_period: str, since_utc: str) -> list[dict]:
    """Per-settlement record from durable audit events, keyed by escrowId GUID."""
    settlements: dict[str, dict] = {}

    cur.execute(
        "select details from audit_trail where timestamp >= ? and action = 'EscrowSettlementInitiated'",
        (since_utc,),
    )
    for (details,) in cur.fetchall():
        ev = _audit_json(details)
        data = ev.get("Data") or {}
        escrow_id = str(data.get("escrowId") or "")
        if not escrow_id:
            continue
        s = settlements.setdefault(escrow_id, {"escrowId": escrow_id})
        s.update(
            amount=data.get("amount"),
            currency=data.get("currency"),
            beneficiary=data.get("beneficiary"),
            uetr=data.get("uetr"),
            treasuryHoldId=data.get("treasuryHoldId"),
            status=data.get("status"),
            initiatedAt=ev.get("Timestamp"),
        )

    # TreasuryQueueSubmission carries the payroll purpose + beneficiary bank fields.
    cur.execute(
        "select details from audit_trail where timestamp >= ? and action = 'TreasuryQueueSubmission_PRODUCTION'",
        (since_utc,),
    )
    for (details,) in cur.fetchall():
        ev = _audit_json(details)
        data = ev.get("Data") or {}
        pi = data.get("paymentInstruction") or {}
        purpose = str(pi.get("Purpose") or "")
        m = PURPOSE_RE.search(purpose)
        if not m:
            continue
        escrow_id = str(data.get("escrowId") or "")
        if not escrow_id:
            continue
        ben = pi.get("Beneficiary") or {}
        swift = str(data.get("swiftMessage") or "")
        ref_match = re.search(r":20:(\S+)", swift)
        s = settlements.setdefault(escrow_id, {"escrowId": escrow_id})
        s.update(
            payPeriod=m.group(1),
            employeeId=m.group(2),
            purpose=purpose,
            beneficiaryAcct=ben.get("AccountNumber"),
            beneficiaryName=ben.get("AccountName") or ben.get("AccountHolderName"),
            beneficiaryBank=ben.get("BankName"),
            beneficiarySwift=ben.get("SwiftCode"),
            beneficiaryBranch=ben.get("BranchCode") or ben.get("RoutingNumber"),
            uetr=data.get("paymentInstruction", {}).get("Uetr") or s.get("uetr"),
            amount=s.get("amount") if s.get("amount") is not None else pi.get("Amount"),
            currency=s.get("currency") or pi.get("Currency"),
            bankInstructionRef=ref_match.group(1) if ref_match else "",
            swiftMessage=bool(swift),
        )

    # EscrowStep2 gives the contract/tx hash per escrowId (parsed from details text).
    cur.execute(
        "select details from audit_trail where timestamp >= ? and action = 'EscrowStep2'",
        (since_utc,),
    )
    for (details,) in cur.fetchall():
        ev = _audit_json(details)
        data = ev.get("Data") or {}
        text = str(data.get("details") or "")
        gm = ESCROW_GUID_RE.search(text)
        hm = re.search(r"Hash:\s*(0x[0-9a-fA-F]{64})", text)
        if not gm:
            continue
        s = settlements.get(gm.group(0))
        if s is not None and hm:
            s["contractHash"] = hm.group(1)

    # TreasuryFundsReserved gives hold + vault per escrowId.
    cur.execute(
        "select details from audit_trail where timestamp >= ? and action = 'TreasuryFundsReserved_PRODUCTION'",
        (since_utc,),
    )
    for (details,) in cur.fetchall():
        ev = _audit_json(details)
        data = ev.get("Data") or {}
        escrow_id = str(data.get("escrowId") or "")
        s = settlements.get(escrow_id)
        if s is not None:
            s["treasuryHoldId"] = data.get("holdId") or s.get("treasuryHoldId")
            s["vaultId"] = data.get("vaultId")
            s["vaultDebitSucceeded"] = bool(data.get("vaultDebitSucceeded"))

    return [
        s
        for s in settlements.values()
        if s.get("payPeriod") == pay_period and s.get("employeeId")
    ]


def main() -> int:
    params = _params()
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    now = datetime.now(timezone.utc).isoformat()

    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        print(json.dumps({"status": "FAILED_CLOSED", "reason": "runbook id mismatch"}))
        return 1
    if os.getenv("KORENET_CONFIRMATION_PHRASE", "") != REQUIRED_CONFIRMATION:
        print(
            json.dumps(
                {"status": "FAILED_CLOSED", "reason": "confirmation phrase mismatch"}
            )
        )
        return 1
    intent = params.get("executionIntentObject")
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "REBUILD_PAYROLL_SETTLEMENT_ROWS"
        or intent.get("verificationOnly") is not False
        or intent.get("movesMoney") is not True
    ):
        print(
            json.dumps(
                {"status": "FAILED_CLOSED", "reason": "executionIntentObject invalid"}
            )
        )
        return 1

    pay_period = str(params.get("payPeriod") or "").strip()
    since_utc = str(params.get("sinceUtc") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}(-ACE)?", pay_period):
        print(
            json.dumps(
                {
                    "status": "FAILED_CLOSED",
                    "reason": "payPeriod must be YYYY-MM or YYYY-MM-ACE",
                }
            )
        )
        return 1
    if not since_utc:
        print(json.dumps({"status": "FAILED_CLOSED", "reason": "sinceUtc required"}))
        return 1
    execute = params.get("execute") is True

    conn = _connect()
    cur = conn.cursor()
    if execute:
        require_autonomy(cur, "payroll_settlement_rows_rebuild")
    settlements = collect_settlements(cur, pay_period, since_utc)

    by_emp: dict[str, list[str]] = {}
    for s in settlements:
        by_emp.setdefault(s["employeeId"], []).append(s["escrowId"])
    duplicates = {e: ids for e, ids in by_emp.items() if len(ids) > 1}

    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "payPeriod": pay_period,
        "sinceUtc": since_utc,
        "settlementsFound": len(settlements),
        "distinctEmployees": len(by_emp),
        "duplicateEmployees": len(duplicates),
        "execute": execute,
        "status": "REBUILD_PLAN",
    }

    if not execute:
        plan["duplicates"] = duplicates
        plan["sample"] = [
            {
                k: s.get(k)
                for k in ("escrowId", "employeeId", "amount", "currency", "uetr")
            }
            for s in settlements[:10]
        ]
        print(json.dumps(plan, indent=2, default=str))
        return 0

    inserted, skipped_existing, ambiguous = 0, 0, 0
    for s in settlements:
        try:
            cur.execute(
                """INSERT INTO "EscrowSettlements"
                   ("EscrowId","Amount","Currency","Purpose","BeneficiaryAccountName",
                    "BeneficiaryAccountNumber","BeneficiaryBankName","BeneficiaryRoutingNumber",
                    "EscrowContractHash","TreasuryHoldId","Uetr","BankInstructionReference",
                    "ClientPortalRef","FinalStatus","InitiatedAt","CreatedAt","UpdatedAt",
                    "VaultDebitSucceeded","SwiftDispatchSucceeded","BankCreditConfirmed")
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT ("EscrowId") DO NOTHING""",
                (
                    s["escrowId"],
                    s.get("amount"),
                    s.get("currency"),
                    s.get("purpose") or f"PAYROLL {pay_period} {s['employeeId']}",
                    s.get("beneficiaryName") or s.get("beneficiary") or "",
                    s.get("beneficiaryAcct") or "",
                    s.get("beneficiaryBank") or "",
                    s.get("beneficiaryBranch") or "",
                    s.get("contractHash") or "",
                    s.get("treasuryHoldId") or "",
                    s.get("uetr") or "",
                    s.get("bankInstructionRef") or "",
                    "",
                    "INITIATED_AWAITING_BANK_CONFIRMATION",
                    s.get("initiatedAt") or now,
                    now,
                    now,
                    bool(s.get("vaultDebitSucceeded")),
                    bool(s.get("swiftMessage")),
                    False,
                ),
            )
            inserted += cur.rowcount
            skipped_existing += 0 if cur.rowcount else 1
        except Exception as exc:
            conn.rollback()
            ambiguous += 1
            s["rebuildError"] = str(exc)[:200]
    conn.commit()

    evidence = {
        **plan,
        "status": "ROWS_REBUILT",
        "inserted": inserted,
        "skippedExisting": skipped_existing,
        "rowErrors": ambiguous,
        "duplicates": duplicates,
    }
    try:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out = (
            EVIDENCE_DIR
            / f"payroll-rows-rebuild-{pay_period}-{correlation_id or 'manual'}.json"
        )
        out.write_text(
            json.dumps({**evidence, "settlements": settlements}, indent=2, default=str)
        )
        evidence["evidencePack"] = str(out)
    except OSError as exc:
        evidence["evidenceWriteError"] = str(exc)

    print(json.dumps(evidence, indent=2, default=str))
    return 0 if ambiguous == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
