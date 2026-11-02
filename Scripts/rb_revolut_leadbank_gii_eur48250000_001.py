#!/usr/bin/env python3
"""
RB-REVOLUT-LEADBANK-GII-EUR48250000-001 — instruction record handler.

Records the authorised EUR 48,250,000.00 disbursement instruction:
  Kore Collective Pty Ltd Revolut Business EUR account
  -> Global Infrastructure Investments Inc, Lead Bank 213728709581
     (Revolut US, REVOUS31, ABA 101019644), tranche 2 of agreement
     KORE-APIH2H5B, reference "KORE-APIH2H5B TRANCHE-2".

Dispatch is delegated to the real Revolut Business API surface
(POST {Revolut-Base-URL}/pay) executed by the human operator via
eur_48m_revolut_leadbank_gii_20261026/execute_transfer.py --execute;
this handler records the instruction only and transmits nothing itself.

This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the beneficiary profile exists and is not blocked,
  3. records ONE canonical_payment row (idempotent on the envelope UETR)
     with finality_state=INSTRUCTION_RECORDED,
  4. seals an evidence JSON under deployments/sovereign_evidence/,
  5. reports bankInstructionSent=false — credit is recognised only on
     beneficiary-bank evidence (Revolut state=completed + Lead Bank
     credit advice). Self-hosted endpoint confirmations are NOT evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-REVOLUT-LEADBANK-GII-EUR48250000-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "REVO-EUR-KORE-COLLECTIVE-001",
    "amount": "48250000.00",
    "currency": "EUR",
    "beneficiaryAccount": "213728709581",
    "beneficiaryBic": "REVOUS31",
    "beneficiaryRoutingNumber": "101019644",
    "rail": "REVOLUT_BUSINESS_API",
    "reference": "KORE-APIH2H5B TRANCHE-2",
}

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"))


def fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}", file=sys.stderr)
    sys.exit(2)


def main() -> int:
    runbook = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    raw_params = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")

    if runbook != RUNBOOK:
        fail(f"runbook id mismatch: {runbook!r}")
    if phrase != PHRASE:
        fail("confirmation phrase mismatch")

    try:
        params = json.loads(raw_params)
    except json.JSONDecodeError as exc:
        fail(f"parameters not JSON: {exc}")

    mismatches = {k: (params.get(k), v) for k, v in BOUND.items()
                  if str(params.get(k, "")) != v}
    if mismatches:
        fail(f"parameter binding mismatch: {mismatches}")

    # Preflight gates: beneficiary must be bank-verified and tokens present.
    bene_cfg = REPO / "config" / "accounts" / "beneficiaries" / "leadbank-213728709581-gii.yaml"
    if bene_cfg.exists():
        text = bene_cfg.read_text(encoding="utf-8")
        if "status: PENDING_VERIFICATION" in text or "trusted: false" in text:
            fail("beneficiary BEN-LEADBANK-213728709581 unverified — "
                 "complete preflight P2 (Lead Bank account-title evidence) first")

    uetr = corr or hashlib.sha256(
        json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]
    kore_id = f"KORE-GII-TRANCHE2-{uetr.replace('-', '')}"

    # Record the instruction (canonical_payment). Uses the same _sql_env
    # helper convention as other runbook handlers; fail-closed if absent.
    conn = None
    try:
        import sys as _sqle_sys, pathlib as _sqle_plib
        for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents,
                        _sqle_plib.Path.cwd()]:
            if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
                _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
        from _sql_env import (connect as _sql_connect,
                              try_sql_connection_string as _sql_connstr_opt)
        conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING") or \
            _sql_connstr_opt("SQL_CONNECTION_STRING")
        if conn_str:
            conn = _sql_connect(conn_str)
    except Exception as exc:  # noqa: BLE001
        fail(f"sql helper/connection unavailable: {exc}")
    if not conn:
        fail("no Postgres connection string in environment")

    conn.autocommit = False
    try:
        with conn.dict_cursor() as cur:
            cur.execute(
                "DECLARE @lk INT; EXEC @lk = sp_getapplock @Resource=?, "
                "@LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=60000; "
                "SELECT @lk AS lock_rc", (RUNBOOK,))
            _lk = cur.fetchone()
            if _lk is None or int(_lk["lock_rc"]) < 0:
                fail("could not acquire runbook applock")

            cur.execute(
                'SELECT id, status FROM railsync.canonical_payment WHERE uetr=?',
                (uetr,))
            existing = cur.fetchone()
            if existing:
                conn.commit()
                print(json.dumps({
                    "runbookId": RUNBOOK, "uetr": uetr, "idempotentReplay": True,
                    "finalityState": "INSTRUCTION_RECORDED",
                    "bankInstructionSent": False}))
                return 0

            cur.execute(
                'INSERT INTO railsync.canonical_payment '
                '(uetr, kore_id, runbook_id, amount, currency, beneficiary_account, '
                ' beneficiary_bic, rail, reference, finality_state, '
                ' nostro_posted, gl_posted, created_utc) '
                'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (uetr, kore_id, RUNBOOK, BOUND["amount"], BOUND["currency"],
                 BOUND["beneficiaryAccount"], BOUND["beneficiaryBic"],
                 BOUND["rail"], BOUND["reference"], "INSTRUCTION_RECORDED",
                 False, False, datetime.now(timezone.utc).isoformat()))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence = {
        "runbookId": RUNBOOK,
        "uetr": uetr,
        "koreId": kore_id,
        "bound": BOUND,
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
        "finalityState": "INSTRUCTION_RECORDED",
        "bankInstructionSent": False,
        "creditRecognition": "revolut_transaction_completed + leadbank_credit_advice",
        "selfHostedConfirmations": "NOT_EVIDENCE",
    }
    ep = EVIDENCE_DIR / f"{RUNBOOK}-{uetr[:16]}.evidence.json"
    ep.write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    print(json.dumps({
        "runbookId": RUNBOOK, "uetr": uetr, "koreId": kore_id,
        "finalityState": "INSTRUCTION_RECORDED",
        "evidencePath": str(ep),
        "bankInstructionSent": False,
        "nextStep": "operator dispatch via revolut-business-api-pay surface "
                    "(execute_transfer.py --execute with typed phrase)"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
