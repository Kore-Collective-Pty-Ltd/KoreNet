#!/usr/bin/env python3
"""
RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001 — instruction record handler.

Records the authorised USD 5,000,000,000.00 same-bank book transfer:
  Citibank NY Kore Collective Operational 418767302989 (Kore Collective Pty Ltd)
  -> Citibank NY NEMSL Operational 85225684935
     (Nature Environmental Management and Solutions Private Limited).

Internal Citibank book transfer (rail=BOOK_TRANSFER): no external rail leaves
the bank. KoreNet transmits NO bank instruction. This handler:
  1. validates the governed parameters against the bound scope (fail-closed),
  2. verifies the CITIUS33_CORRIDOR source pairing exists and is active,
  3. records ONE canonical_payment row (idempotent on the envelope UETR) with
     finality_state=INSTRUCTION_RECORDED and nostro_posted/gl_posted=false,
  4. seals an evidence JSON under deployments/sovereign_evidence/,
  5. reports bankInstructionSent=false — placement is an authorised human
     action at Citibank; credit is only recognised on statement-line /
     debit+credit advice evidence.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK = "RB-CITI-BOOK-KORECOLL-NEMSL-US5B-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "sourceVaultId": "CITIUS33_CORRIDOR",
    "sourceAccount": "418767302989",
    "amount": "5000000000.00",
    "currency": "USD",
    "beneficiaryAccount": "85225684935",
    "beneficiaryBic": "CITIUS33",
    "rail": "BOOK_TRANSFER",
}

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"
    )
)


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

    mismatches = {
        k: (params.get(k), v) for k, v in BOUND.items() if str(params.get(k, "")) != v
    }
    if mismatches:
        fail(f"parameter binding mismatch: {mismatches}")

    import pathlib as _sqle_plib
    import sys as _sqle_sys

    for _sqle_d in [
        *_sqle_plib.Path(__file__).resolve().parents,
        _sqle_plib.Path.cwd(),
    ]:
        if (_sqle_d / "Scripts" / "_sql_env.py").exists():
            _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
            break
    from _sql_env import connect as _sql_connect  # noqa: E402
    from _sql_env import sql_connection_string as _sql_connstr

    try:
        conn_str = _sql_connstr("KORENET_SQL_CONNECTION_STRING")
    except RuntimeError:
        conn_str = _sql_connstr("SQL_CONNECTION_STRING")

    uetr = (
        corr
        or hashlib.sha256(json.dumps(BOUND, sort_keys=True).encode()).hexdigest()[:32]
    )

    conn = _sql_connect(conn_str)
    conn.autocommit = False
    try:
        with conn.dict_cursor() as cur:
            lock = cur.execute(
                "DECLARE @lock int; EXEC @lock = sp_getapplock"
                " @Resource = 'rb-citi-book-korecoll-nemsl-us5b-001',"
                " @LockMode = 'Exclusive', @LockOwner = 'Transaction',"
                " @LockTimeout = 10000; SELECT @lock AS code"
            )
            lock.fetchone()
            cur.execute(
                'SELECT TOP 1 "Id","IsActive" FROM dbo."BankAccountPairings"'
                " WHERE \"VaultId\"='CITIUS33_CORRIDOR'"
                " AND \"BankName\" LIKE 'Citibank%'"
            )
            pairing = cur.fetchone()
            if not pairing or not pairing["IsActive"]:
                fail("source pairing for CITIUS33_CORRIDOR missing/inactive")

            cur.execute(
                "SELECT id, finality_state FROM railsync.canonical_payment WHERE uetr=?",
                (uetr,),
            )
            existing = cur.fetchone()
            if existing:
                print(
                    f"IDEMPOTENT: instruction already recorded id={existing['id']} "
                    f"finality={existing['finality_state']}"
                )
                return 0

            meta = json.dumps(
                {
                    "runbookId": RUNBOOK,
                    "correlationId": corr,
                    "sourceVaultId": "CITIUS33_CORRIDOR",
                    "sourcePairingId": str(pairing["Id"]),
                    "placementChannel": "Citibank book-transfer desk — RM Michael Berkowitz",
                    "senderLegalName": "Kore Collective Pty Ltd",
                    "senderRegistration": "2020/118214/07",
                    "senderAccountLabel": "Operational",
                    "beneficiaryLegalName": "Nature Environmental Management and Solutions Private Limited",
                    "beneficiaryShortName": "NEMSL",
                    "beneficiaryAccountLabel": "Operational",
                    "beneficiaryRelationship": "GROUP_ENTITY",
                    "reference": "KORE COLLECTIVE TO NEMSL OPERATIONAL FUNDING",
                    "bankInstructionSent": False,
                    "placementMode": "manual-operator-at-citibank",
                    "evidenceContract": "book-transfer-acceptance-plus-debit-and-credit-advice",
                }
            )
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
                  (NEWID(), 'BEN-NEMSL-85225684935', ?,
                   'outbound', 'CITIUS33-CITIUS33-US',
                   5000000000.00, 5000000000.00, 'USD',
                   'KORE-COLLECTIVE-PTY-LTD',
                   'Kore Collective Pty Ltd',
                   '418767302989', 'CITIUS33',
                   'BEN-NEMSL-85225684935',
                   'Nature Environmental Management and Solutions Private Limited (NEMSL)',
                   '85225684935', 'CITIUS33',
                   '418767302989', '85225684935',
                   SYSUTCDATETIME(), CAST(SYSUTCDATETIME() AS date),
                   'MANUAL_PLACEMENT_PENDING',
                   '["DUAL_APPROVAL_REQUIRED","LARGE_VALUE_OWNER_DIRECTED","SAME_BANK_BOOK_TRANSFER"]',
                   'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                   'BOOK_TRANSFER', 'CITIUS33-TREASURY-1095827401',
                   0, 0, 0,
                   'PENDING_EVIDENCE', SYSUTCDATETIME(), ?)""",
                (uetr, meta),
            )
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
