#!/usr/bin/env python3
"""
RB-FNB-RTC-KORE-CHAIN-ZAR20000-001 — live RTC dispatch handler.

Records AND dispatches the authorised ZAR 20,000.00 transfer:
  Kore Collective Pty Ltd, FNB 63193789155
    -> Kore Chain (Pty) Ltd, FNB 63193784006 (FIRNZAJJ),
  via FNB Real-Time Clearing (RTC), FNB-to-FNB instant rail.

Owner instruction 2026-10-27: "PLEASE DO r20000 FROM FNBROUTING TO KORE
CHAIN ... USE RTC FOR THE 20K". Dispatch is the KoreNet API FNB RTC
endpoint (POST /api/v1/fnb/payments/rtc, LICK-HMAC-SHA256 signed, JWT
resolved from Key Vault) — the same live rail admitted under
FnbApi:TrustedTopology=true.

This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the beneficiary account exists in the ledger,
  3. records ONE canonical_payment row (idempotent on the envelope UETR),
  4. POSTs the RTC instruction to the KoreNet API FNB endpoint,
  5. seals an evidence JSON under deployments/sovereign_evidence/,
  6. reports the bank response verbatim — credit is only recognised on
     beneficiary-bank evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-FNB-RTC-KORE-CHAIN-ZAR20000-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "KORE-COLLECTIVE-FNB-63193789155",
    "sourceAccount": "63193789155",
    "amount": "20000.00",
    "currency": "ZAR",
    "beneficiaryAccount": "63193784006",
    "beneficiaryBic": "FIRNZAJJ",
    "rail": "RTC",
}

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"))


def fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}", file=sys.stderr)
    sys.exit(2)


def dispatch_rtc(uetr: str, kore_id: str, corr: str) -> dict:
    """Live FNB RTC dispatch via the KoreNet API. LICK-signed + JWT — the
    admitted TrustedTopology path. Returns the bank response verbatim."""
    api_base = os.environ.get("KORENET_API_URL") or os.environ.get("KORENET_API_BASE", "")
    if not api_base:
        raise RuntimeError("KORENET_API_URL/KORENET_API_BASE not set — cannot reach the FNB rail")
    api_base = api_base.rstrip("/")

    import sys as _sys
    if "/app" not in _sys.path:
        _sys.path.append("/app")
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        api_post,
        warmup_sovereign_api_auth,
    )

    payload = {
        "instructionId": uetr,
        "senderAccount": BOUND["sourceAccount"],
        "beneficiaryAccount": BOUND["beneficiaryAccount"],
        "beneficiaryName": "Kore Chain (Pty) Ltd",
        "amount": float(BOUND["amount"]),
        "currency": BOUND["currency"],
        "reference": f"{RUNBOOK}-{uetr[:12]}",
        "uetr": uetr,
        "koreId": kore_id,
        "correlationId": corr,
    }

    lick_key = warmup_sovereign_api_auth()
    status, body = api_post(
        "/api/v1/fnb/payments/rtc",
        payload,
        phase="fnb-rtc-kore-chain-20k",
        lick_key=lick_key,
        use_lick=True,
        require_ok=False,
        extra_headers={
            "X-Correlation-Id": corr,
            "X-Runbook-Id": RUNBOOK,
            "X-Dispatch-Channel": "FNB_RTC",
        },
    )
    return {"success": status < 400 and isinstance(body, dict) and bool(body.get("success", True)),
            "http_status": status, "api_response": body}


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
                          try_sql_connection_string as _sql_connstr_opt)  # noqa: E402

    conn_str = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING") or _sql_connstr_opt("SQL_CONNECTION_STRING")
    if not conn_str:
        fail("no SQL connection string in environment")

    uetr = corr or hashlib.sha256(
        json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]
    kore_id = f"KORE-CHAIN-PTY-LTD-{uetr.replace('-', '')[:24]}"

    payment_id = None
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
                payment_id = existing["id"]
            else:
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
                       'outbound', 'FIRNZAJJ-FIRNZAJJ-ZA',
                       20000.00, 20000.00, 'ZAR',
                       'KORE-COLLECTIVE-FNB-63193789155', 'Kore Collective Pty Ltd',
                       '63193789155', 'FIRNZAJJ',
                       'BEN-FNB-63193784006', 'Kore Chain (Pty) Ltd',
                       '63193784006', 'FIRNZAJJ',
                       '63193789155', '63193784006',
                       SYSUTCDATETIME(), CURRENT_DATE,
                       'KORENET_API_DISPATCH_PENDING', 'DUAL_APPROVAL_REQUIRED',
                       'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                       'FNB_RTC', 'FNB-INTERNAL-63193789155',
                       0, 0, 0,
                       'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                    {"uetr": uetr, "kore_id": kore_id, "meta": json.dumps({
                        "runbookId": RUNBOOK,
                        "correlationId": corr,
                        "beneficiaryKoreId": "KORE-CHAIN-PTY-LTD",
                        "sourceVaultId": BOUND["sourceVaultId"],
                        "placementMode": "korenet-api-fnb-rtc-lick",
                        "dispatchEndpoint": "/api/v1/fnb/payments/rtc",
                        "dispatchSignatureScheme": "LICK-HMAC-SHA256",
                        "reference": f"{RUNBOOK}-{uetr[:12]}",
                        "requestedValueDate": "T0",
                        "evidenceContract": "rtc-ack-required-before-credit",
                        "meshRelay": "korenet.bank-rail.fnb.production.southafricanorth",
                        "rtnNode": "bank-fnb-southafricanorth",
                    })})
                payment_id = cur.fetchone()["id"]
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    if payment_id is None:
        fail("canonical payment row missing after recording")

    rtc_result = dispatch_rtc(uetr, kore_id, corr)

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": corr,
        "uetr": uetr,
        "canonicalPaymentId": str(payment_id),
        "executionStatus": "DISPATCHED" if rtc_result["success"] else "DISPATCH_FAILED",
        "bankInstructionSent": rtc_result["success"],
        "amount": BOUND["amount"],
        "currency": BOUND["currency"],
        "rail": BOUND["rail"],
        "rtcDispatch": rtc_result,
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    out = EVIDENCE_DIR / f"{RUNBOOK}-{uetr[:12]}.json"
    out.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    print(f"EVIDENCE: {out}")
    if not rtc_result["success"]:
        print(f"FAIL-CLOSED: RTC dispatch refused by API: {rtc_result['api_response']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
