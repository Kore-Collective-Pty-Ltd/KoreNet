#!/usr/bin/env python3
"""
RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001 — instruction record handler.

Records the authorised ZAR 7,777,777.77 disbursement instruction:
  Investec nostro 50023258486 (kcsa_vault / PAIR-KCSA-INVESTEC-NOSTRO-58486)
  -> DELTA RESORTS (PVT) LTD, Bank of Ceylon Male 6320339633 (BCEYMVMV),
     via SWIFT MT103 + MT202COV cover (USD credit; bank-side ZAR->USD FX).

Settlement stack: ledger sync (railsync.canonical_payment) -> Universal
Settlement (USETTLE) -> QGM anchor. NO RTN exists for BCEYMVMV (blocker
BOCMV-04): credit evidence is manual bank confirmation only.

KoreNet transmits NO bank instruction. This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies beneficiary trust posture from the declared config record —
     a PROPOSED/UNTRUSTED/NOT_SCREENED beneficiary fails closed; trust is
     conferred only by a completed gated onboarding, never by this handler,
  3. verifies the nostro pairing + beneficiary linked account exist,
  4. records ONE canonical_payment row (idempotent on the envelope UETR) with
     finality_state=INSTRUCTION_RECORDED and nostro_posted/gl_posted=false,
  5. seals an evidence JSON under deployments/sovereign_evidence/,
  6. reports bankInstructionSent=false — placement is an authorised human
     action at Investec; credit is only recognised on pacs.002/MT910 or
     manual bank evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "kcsa_vault",
    "sourceNostroAccount": "50023258486",
    "amount": "7777777.77",
    "currency": "ZAR",
    "beneficiaryAccount": "6320339633",
    "beneficiaryBic": "BCEYMVMV",
    "rail": "SWIFT_MT103",
}

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"))
BENEFICIARY_CONFIG = REPO / "config" / "beneficiaries" / "delta-resorts-maldives-beneficiary.yaml"


def fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}", file=sys.stderr)
    sys.exit(2)


def beneficiary_is_trusted() -> bool:
    """Fail-closed trust check on the declared beneficiary config record.

    Trust is conferred by a completed gated onboarding or an explicit owner
    directive recorded in the beneficiary file. The record must parse, carry
    status: ACTIVE and beneficiary.trustStatus: TRUSTED; anything else —
    missing file, unparsable YAML, PROPOSED/UNTRUSTED — fails closed.
    """
    if not BENEFICIARY_CONFIG.exists():
        return False
    try:
        import yaml  # noqa: E402 — optional dependency, gate fails closed without it
        cfg = yaml.safe_load(
            BENEFICIARY_CONFIG.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return False
    if not isinstance(cfg, dict):
        return False
    if cfg.get("status") != "ACTIVE":
        return False
    return cfg.get("beneficiary", {}).get("trustStatus") == "TRUSTED"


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

    if not beneficiary_is_trusted():
        fail("beneficiary BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001 not trusted: "
             "gated onboarding not completed (blockers DR-ONB-01..04)")

    conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING") or _sql_connstr_opt("SQL_CONNECTION_STRING")
    if not conn_str:
        fail("no Postgres connection string in environment")

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    uetr = corr or hashlib.sha256(
        json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]

    conn = _sql_connect(conn_str)
    conn.autocommit = False
    try:
        with conn.dict_cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(?))", (RUNBOOK,))

            cur.execute(
                'SELECT "Id","IsActive","IsNostroAccount" FROM dbo."BankAccountPairings"'
                " WHERE \"Id\"='PAIR-KCSA-INVESTEC-NOSTRO-58486'")
            pairing = cur.fetchone()
            if not pairing or not pairing["IsActive"] or not pairing["IsNostroAccount"]:
                fail("nostro pairing PAIR-KCSA-INVESTEC-NOSTRO-58486 missing/inactive")

            cur.execute(
                "SELECT id FROM dbo.linked_bank_accounts"
                " WHERE account_number='6320339633' AND swift_code='BCEYMVMV'")
            if not cur.fetchone():
                fail("beneficiary linked account 6320339633/BCEYMVMV not onboarded")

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
                  (NEWID(), 'BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001', %(uetr)s,
                   'outbound', 'IVESZAJJ-BCEYMVMV-MV',
                   7777777.77, 7777777.77, 'ZAR',
                   'SOV-IVESZAJJ-50023258486', 'KCSA Institutional Vault',
                   '50023258486', 'IVESZAJJ',
                   'BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001', 'DELTA RESORTS (PVT) LTD',
                   '6320339633', 'BCEYMVMV',
                   '50023258486', '6320339633',
                   SYSUTCDATETIME(), CURRENT_DATE,
                   'MANUAL_PLACEMENT_PENDING', ARRAY['DUAL_APPROVAL_REQUIRED','CROSS_BORDER_FX','CORRESPONDENT_CHAIN_UNCONFIRMED'],
                   'INSTRUCTION_RECORDED', false, 'NOT_SYNCED',
                   'SWIFT_MT103', 'INVESTEC-NOSTRO-50023258486',
                   false, false, false,
                   'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                {"uetr": uetr, "meta": json.dumps({
                    "runbookId": RUNBOOK,
                    "correlationId": corr,
                    "pairingId": "PAIR-KCSA-INVESTEC-NOSTRO-58486",
                    "sourceVaultId": "kcsa_vault",
                    "bankInstructionSent": False,
                    "placementMode": "manual-operator-at-investec",
                    "instructedCurrency": "ZAR",
                    "creditCurrency": "USD",
                    "fx": "BANK_SIDE_CONVERSION_AT_EXECUTION",
                    "cover": "MT202COV",
                    "correspondentChainUsd": ["BKTRUS33", "HANYUS33"],
                    "ffc": "FFC DELTA RESORTS PVT LTD ACCT 6320339633",
                    "evidenceContract": "pacs002-or-manual-bank-confirmation-required-before-credit",
                    "settlementStack": "LEDGER_SYNC->USETTLE->QGM_ANCHOR",
                    "rtnNode": None,
                    "rtnBlocker": "BOCMV-04",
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
