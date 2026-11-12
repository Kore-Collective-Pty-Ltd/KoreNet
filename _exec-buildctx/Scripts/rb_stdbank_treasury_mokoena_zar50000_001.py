#!/usr/bin/env python3
"""
RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001 — instruction record handler.

Records the authorised ZAR 50,000.00 disbursement instruction:
  Standard Bank sovereign treasury (STANDBANK_ZAR_CORRIDOR / PAIR-SBZAZAJJ,
  treasury account SOV-SBZAZAJJ-421058796, bank-side funding account
  05100727463) -> same Standard Bank treasury position, for further credit
  to Thabiso Morrison Mokoena, Standard Bank 335405991 (SBZAZAJJ), via
  INTRA_BANK_BOOK_TRANSFER (intra-bank — settles inside Standard Bank,
  value T+0). Remittance reference: MOKOENA ONBOARDING TREASURY TRANSFER.

Owner instruction 2026-11-07 ("send R50000 to the account from standard
bank treasury"). Settlement stack: ledger sync (railsync.canonical_payment)
-> Universal Settlement (USETTLE) -> RTN (bank-standardbank-southafricanorth)
-> QGM anchor.

KoreNet transmits NO bank instruction. This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the treasury pairing + beneficiary account exist in the ledger,
  3. records ONE canonical_payment row (idempotent on the envelope UETR) with
     finality_state=INSTRUCTION_RECORDED and nostro_posted/gl_posted=false,
  4. seals an evidence JSON under deployments/sovereign_evidence/,
  5. reports bankInstructionSent=false — placement is an authorised human
     action inside Standard Bank's channel; credit is only recognised on
     pacs.002 / beneficiary-account evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "STANDBANK_ZAR_CORRIDOR",
    "sourceTreasuryAccount": "421058796",
    "amount": "50000.00",
    "currency": "ZAR",
    "beneficiaryAccount": "335405991",
    "beneficiaryBic": "SBZAZAJJ",
    "rail": "INTRA_BANK_BOOK_TRANSFER",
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
        fail("no SQL connection string in environment")

    uetr = corr or hashlib.sha256(
        json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]
    kore_id = f"MOKOENA-335405991-{uetr.replace('-', '')}"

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
                'SELECT "Id","IsActive" FROM fabric."BankAccountPairings"'
                " WHERE \"Id\"='PAIR-SBZAZAJJ'")
            pairing = cur.fetchone()
            if not pairing or not pairing["IsActive"]:
                fail("treasury pairing PAIR-SBZAZAJJ missing/inactive")

            cur.execute(
                "SELECT id FROM fabric.beneficiaries"
                " WHERE account_number='335405991' AND swift_code='SBZAZAJJ'")
            if not cur.fetchone():
                cur.execute(
                    "SELECT id FROM fabric.linked_bank_accounts"
                    " WHERE account_number='335405991' AND swift_code='SBZAZAJJ'")
                if not cur.fetchone():
                    fail("beneficiary 335405991/SBZAZAJJ not onboarded")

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
                  (NEWID(), %(kore_id)s, %(uetr)s,
                   'outbound', 'SBZAZAJJ-SBZAZAJJ-ZA',
                   50000.00, 50000.00, 'ZAR',
                   'SOV-SBZAZAJJ-421058796', 'KoreNet Standard Bank ZAR Sovereign Treasury',
                   '421058796', 'SBZAZAJJ',
                   'BEN-SBZA-335405991', 'Thabiso Morrison Mokoena',
                   '335405991', 'SBZAZAJJ',
                   '421058796', '421058796',
                   SYSUTCDATETIME(), CURRENT_DATE,
                   'MANUAL_PLACEMENT_PENDING', 'DUAL_APPROVAL_REQUIRED',
                   'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                   'INTRA_BANK_BOOK_TRANSFER', 'NOSTRO-STD-ZAR-001',
                   0, 0, 0,
                   'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                {"uetr": uetr, "kore_id": kore_id, "meta": json.dumps({
                    "runbookId": RUNBOOK,
                    "correlationId": corr,
                    "pairingId": "PAIR-SBZAZAJJ",
                    "beneficiaryId": "BEN-SBZA-335405991",
                    "sourceVaultId": "STANDBANK_ZAR_CORRIDOR",
                    "sourceFundingAccount": "05100727463",
                    "forFurtherCreditTo": "335405991",
                    "remittanceReference": "MOKOENA ONBOARDING TREASURY TRANSFER",
                    "bankInstructionSent": False,
                    "placementMode": "manual-operator-at-standard-bank",
                    "evidenceContract": "pacs002-required-before-credit",
                    "settlementStack": "LEDGER_SYNC->USETTLE->RTN->QGM_ANCHOR",
                    "ackStage": "PRE_ACK",
                    "ackRecordedAt": "rail_sync_ledger.last_ack_at",
                    "meshRelay": "korenet.bank-rail.standardbank.production.southafricanorth",
                    "rtnNode": "bank-standardbank-southafricanorth",
                    "topologyTier": "SOVEREIGN",
                    "topologyTrustProfile": "NTRUSTED",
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
        "ackStage": "PRE_ACK",
        "bankInstructionSent": False,
        "amount": BOUND["amount"],
        "currency": BOUND["currency"],
        "rail": BOUND["rail"],
        "remittanceReference": "MOKOENA ONBOARDING TREASURY TRANSFER",
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    out = EVIDENCE_DIR / f"{RUNBOOK}-{uetr[:12]}.json"
    out.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    print(f"EVIDENCE: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
