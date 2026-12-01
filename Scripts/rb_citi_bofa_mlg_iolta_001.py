#!/usr/bin/env python3
"""
RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001 — instruction record handler.

Records the authorised USD 7,777,777.77 disbursement instruction:
  Citibank USD treasury 1095827401 (CITIUS33_CORRIDOR, RM Michael Berkowitz)
  -> Media Law Group Inc IOLTA Attorney Trust Account, Bank of America
     138135116634 / wire routing 026009593 (BOFAUS3N), via Fedwire.

KoreNet transmits NO bank instruction. This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the CITIUS33_CORRIDOR source pairing exists and is active,
  3. records ONE canonical_payment row (idempotent on the envelope UETR) with
     finality_state=INSTRUCTION_RECORDED and nostro_posted/gl_posted=false,
  4. flags the UNRESOLVED beneficiary-account collision: the stated BofA
     IOLTA number collides with KoreNet's own recorded BofA treasury
     corridor account (SOV-BOFAUS3N-138135116634). Placement is gated on the
     operator obtaining bank confirmation of who holds 138135116634,
  5. seals an evidence JSON under deployments/sovereign_evidence/,
  6. reports bankInstructionSent=false — placement is an authorised human
     action at Citibank; credit is only recognised on IMAD/debit+credit
     evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "CITIUS33_CORRIDOR",
    "sourceAccount": "1095827401",
    "amount": "7777777.77",
    "currency": "USD",
    "beneficiaryAccount": "138135116634",
    "beneficiaryWireRouting": "026009593",
    "beneficiaryBic": "BOFAUS3N",
    "rail": "FEDWIRE",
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
                'SELECT "Id","IsActive" FROM dbo."BankAccountPairings"'
                " WHERE \"VaultId\"='CITIUS33_CORRIDOR'"
                " AND \"BankName\" ILIKE 'Citibank%' LIMIT 1")
            pairing = cur.fetchone()
            if not pairing or not pairing["IsActive"]:
                fail("source pairing for CITIUS33_CORRIDOR missing/inactive")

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
                  (NEWID(), 'BEN-BOFA-138135116634', %(uetr)s,
                   'outbound', 'CITIUS33-BOFAUS3N-US',
                   7777777.77, 7777777.77, 'USD',
                   'SOV-CITIUS33-USD-TREASURY',
                   'KoreNet Sovereign Treasury (Citibank USD)',
                   '1095827401', 'CITIUS33',
                   'BEN-BOFA-138135116634',
                   'Media Law Group Inc IOLTA Attorney Trust Account',
                   '138135116634', 'BOFAUS3N',
                   '1095827401', '138135116634',
                   SYSUTCDATETIME(), CURRENT_DATE,
                   'MANUAL_PLACEMENT_PENDING',
                   ARRAY['DUAL_APPROVAL_REQUIRED','BENEFICIARY_COLLISION_UNRESOLVED'],
                   'INSTRUCTION_RECORDED', false, 'NOT_SYNCED',
                   'FEDWIRE', 'CITIUS33-TREASURY-1095827401',
                   false, false, false,
                   'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                {"uetr": uetr, "meta": json.dumps({
                    "runbookId": RUNBOOK,
                    "correlationId": corr,
                    "sourceVaultId": "CITIUS33_CORRIDOR",
                    "sourcePairingId": str(pairing["Id"]),
                    "placementChannel": "Citibank wire desk — RM Michael Berkowitz",
                    "beneficiaryWireRouting": "026009593",
                    "remittanceMustState": "ON BEHALF OF KORE COLLECTIVE PTY LTD",
                    "beneficiaryProvenance": "AS-STATED-BY-BENEFICIARY",
                    "beneficiaryCollisionUnresolved": True,
                    "collisionWith": "SOV-BOFAUS3N-138135116634",
                    "placementBlockedUntil": "bank-confirms-holder-of-138135116634",
                    "bankInstructionSent": False,
                    "placementMode": "manual-operator-at-citibank",
                    "evidenceContract": "IMAD-fed-reference-plus-debit-and-credit-advice",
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
        "placementBlockedUntil": "bank-confirms-holder-of-138135116634",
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
