#!/usr/bin/env python3
"""
RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001 — instruction record handler.

Records the authorised ZAR 7,777,777.77 disbursement instruction:
  Standard Bank nostro REMOVED_SOURCE_ACCOUNT (STANDBANK_ZAR_CORRIDOR / PAIR-OMG777-SB-NOSTRO-001)
  -> Kore Chain (Pty) Ltd, FNB 63193784006 (FIRNZAJJ), via SAMOS RTGS.
  Source switched Investec nostro -> Standard Bank nostro per owner
  directive 2026-10-07 (see runbook spec scope).

Settlement stack: ledger sync (railsync.canonical_payment) -> Universal
Settlement (USETTLE) -> RTN (Rail Termination Node, bank-fnb-southafricanorth)
-> QGM anchor.

KoreNet transmits NO bank instruction. This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the nostro pairing + beneficiary account exist in the ledger,
  3. records ONE canonical_payment row (idempotent on the envelope UETR) with
     finality_state=INSTRUCTION_RECORDED and nostro_posted/gl_posted=false,
  4. seals an evidence JSON under deployments/sovereign_evidence/,
  5. reports bankInstructionSent=false — placement is an authorised human
     action at Investec; credit is only recognised on pacs.002 evidence.
"""
from __future__ import annotations

raise RuntimeError(
    "RETIRED: source treasury account removed; this runbook cannot run until a replacement account is re-onboarded and a new reviewed binding is approved."
)

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "STANDBANK_ZAR_CORRIDOR",
    "sourceNostroAccount": "REMOVED_SOURCE_ACCOUNT",
    "amount": "7777777.77",
    "currency": "ZAR",
    "beneficiaryAccount": "63193784006",
    "beneficiaryBic": "FIRNZAJJ",
    "rail": "SAMOS_RTGS",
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

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING") or _sql_connstr_opt("SQL_CONNECTION_STRING")
    if not conn_str:
        fail("no Postgres connection string in environment")

    uetr = corr or hashlib.sha256(
        json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]

    conn = _sql_connect(conn_str)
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
                'SELECT "Id","IsActive","IsNostroAccount" FROM dbo."BankAccountPairings"'
                " WHERE \"Id\"='PAIR-OMG777-SB-NOSTRO-001'")
            pairing = cur.fetchone()
            if not pairing or not pairing["IsActive"] or not pairing["IsNostroAccount"]:
                fail("nostro pairing PAIR-OMG777-SB-NOSTRO-001 missing/inactive")

            cur.execute(
                "SELECT id FROM fabric.beneficiaries"
                " WHERE account_number='63193784006' AND swift_code='FIRNZAJJ'")
            if not cur.fetchone():
                cur.execute(
                    "SELECT id FROM dbo.linked_bank_accounts"
                    " WHERE account_number='63193784006' AND swift_code='FIRNZAJJ'")
                if not cur.fetchone():
                    fail("beneficiary 63193784006/FIRNZAJJ not onboarded")

            cur.execute(
                "SELECT id, finality_state FROM railsync.canonical_payment WHERE uetr=?",
                (uetr,))
            existing = cur.fetchone()
            if existing:
                print(f"IDEMPOTENT: instruction already recorded id={existing['id']} "
                      f"finality={existing['finality_state']}")
                return 0

            cur.execute(
                """
                INSERT INTO railsync.canonical_payment
                  (id, kore_id, uetr, direction, corridor,
                   expected_gross_amount, expected_net_amount, currency,
                   payer_identifier, payer_name, payer_account, payer_bic,
                   payee_identifier, payee_name, payee_account, payee_bic,
                   sending_account, receiving_account,
                   created_at, value_date_expected,
                   classification, risk_flags,
                   finality_state, economic_finality, rail_sync_state,
                   source_rail, nostro_account_id,
                   nostro_posted, gl_posted, subledger_posted,
                   reconciliation_status, updated_at, metadata_json)
                OUTPUT INSERTED.id VALUES
                  (NEWID(), 'KORE-CHAIN-PTY-LTD', %(uetr)s,
                   'outbound', 'SBZAZAJJ-FIRNZAJJ-ZA',
                   7777777.77, 7777777.77, 'ZAR',
                   'SOV-SBZAZAJJ-REMOVED_SOURCE_ACCOUNT', 'Standard Bank Sovereign Treasury',
                   'REMOVED_SOURCE_ACCOUNT', 'SBZAZAJJ',
                   'BEN-FNB-63193784006', 'Kore Chain (Pty) Ltd',
                   '63193784006', 'FIRNZAJJ',
                   'REMOVED_SOURCE_ACCOUNT', '63193784006',
                   SYSUTCDATETIME(), CURRENT_DATE,
                   'MANUAL_PLACEMENT_PENDING', 'DUAL_APPROVAL_REQUIRED',
                   'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                   'SAMOS_RTGS', 'SBSA-NOSTRO-REMOVED_SOURCE_ACCOUNT',
                   0, 0, 0,
                   'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                {"uetr": uetr, "meta": json.dumps({
                    "runbookId": RUNBOOK,
                    "correlationId": corr,
                    "pairingId": "PAIR-OMG777-SB-NOSTRO-001",
                    "sourceVaultId": "STANDBANK_ZAR_CORRIDOR",
                    "bankInstructionSent": False,
                    "placementMode": "manual-operator-at-standardbank",
                    "evidenceContract": "pacs002-required-before-credit",
                    "settlementStack": "LEDGER_SYNC->USETTLE->RTN->QGM_ANCHOR",
                    "rtnNode": "bank-fnb-southafricanorth",
                    "beneficiaryEvidence": "FNB-e-stamp-VODS2ZBR731Q",
                })})
            payment_id = cur.fetchone()["id"]
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": corr,
        "uetr": uetr,
        "canonicalPaymentId": str(payment_id),
        "executionStatus": "INSTRUCTION_RECORDED",
        "instructionStatus": "AWAITING_OPERATOR_PLACEMENT",
        "bankInstructionSent": False,
        "amount": BOUND["amount"],
        "currency": BOUND["currency"],
        "rail": BOUND["rail"],
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    out = EVIDENCE_DIR / f"{RUNBOOK}-{uetr[:12]}.json"
    out.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    print(f"EVIDENCE: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
