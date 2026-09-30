"""Post CSRB disbursement instruction records into the vault ledger.

Consumes the plan emitted by rb_csrb_disbursement_001.py (EXECUTE-mode
evidence JSON or DRY_RUN plan JSON) and inserts one row per executable
allocation into public.vault_forced_credits.

Idempotent: correlation_id is '<runCorrelationId>:<allocationId>' and the
table enforces uniqueness; replays skip already-posted rows.

Default mode is a dry run. Posting requires BOTH:
  --commit                      explicit flag
  KORENET_VAULT_DB_DSN          write-capable Postgres DSN (env only)

Posted rows land as status='PENDING', is_spendable=false — they are ledger
records of an emitted instruction, not settled funds. Bank-side acceptance
remains a separate downstream stage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

INSERT_SQL = """
INSERT INTO public.vault_forced_credits
    (vault_id, correlation_id, amount, currency, beneficiary_name,
     target_bank_name, target_bank_swift, settlement_reference,
     status, classification, initiator_kore_id, priority, metadata)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'PENDING', 'CSRB_DISBURSEMENT',
        %s, %s, %s)
ON CONFLICT (correlation_id) DO NOTHING
RETURNING id
"""

RUNBOOK_ID = "RB-CSRB-DISBURSEMENT-001"


def wallet_bic(paired_wallet: str) -> str | None:
    """'ABNANL2A-PAIRED-ALLOC-033' -> 'ABNANL2A'."""
    head = str(paired_wallet or "").split("-PAIRED")[0]
    return head if head and head.isalnum() else None


def to_row(run_corr: str, instr: dict) -> tuple | None:
    """Map one emitted instruction to a vault_forced_credits row."""
    alloc_id = instr.get("allocationId")
    amount = str(instr.get("amount", ""))
    if not alloc_id or not amount.replace(",", "").isdigit():
        return None
    return (
        instr.get("receivingVault"),
        f"{run_corr}:{alloc_id}",
        amount.replace(",", ""),
        str(instr.get("currency", ""))[:3],
        instr.get("beneficiary"),
        instr.get("vaultBank"),
        wallet_bic(instr.get("pairedWallet")),
        alloc_id,
        f"runbook:{RUNBOOK_ID}",
        instr.get("priority", "STANDARD"),
        json.dumps(
            {"instruction": instr, "runbook": RUNBOOK_ID, "runCorrelationId": run_corr}
        ),
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "plan_json",
        type=Path,
        help="Evidence/plan JSON emitted by the disbursement runbook",
    )
    ap.add_argument(
        "--commit",
        action="store_true",
        help="Write rows. Without it, prints the would-be inserts.",
    )
    ap.add_argument("--expect-hash", help="Expected sha256 of the plan file")
    args = ap.parse_args()

    raw = args.plan_json.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if args.expect_hash and digest != args.expect_hash:
        print(
            f"FAIL-CLOSED: plan hash {digest[:16]}… != expected {args.expect_hash[:16]}…"
        )
        return 2
    doc = json.loads(raw)
    if doc.get("runbook") != RUNBOOK_ID or "plan" not in doc:
        print("FAIL-CLOSED: not a RB-CSRB-DISBURSEMENT-001 plan/evidence document")
        return 2

    run_corr = doc.get("correlationId") or "UNBOUND"
    rows, skipped = [], []
    for instr in doc["plan"]:
        row = to_row(run_corr, instr)
        (rows if row else skipped).append(row or instr)

    print(
        json.dumps(
            {
                "mode": "COMMIT" if args.commit else "DRY_RUN",
                "planSha256": digest,
                "runCorrelationId": run_corr,
                "instructionsIn": len(doc["plan"]),
                "rowsMappable": len(rows),
                "skippedNoAmount": [s.get("allocationId") for s in skipped],
            },
            indent=2,
        )
    )

    if not args.commit:
        for r in rows[:5]:
            print(f"  would post: {r[1]}  {r[3]} {r[2]}  -> {r[0]} ({r[5]})")
        if len(rows) > 5:
            print(f"  … and {len(rows) - 5} more")
        return 0

    dsn = os.environ.get("KORENET_VAULT_DB_DSN")
    if not dsn:
        print("FAIL-CLOSED: --commit requires KORENET_VAULT_DB_DSN")
        return 2

    import psycopg2

    posted, replayed = 0, 0
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        for row in rows:
            cur.execute(INSERT_SQL, row)
            if cur.fetchone():
                posted += 1
            else:
                replayed += 1
    print(f"posted={posted} already-present={replayed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
