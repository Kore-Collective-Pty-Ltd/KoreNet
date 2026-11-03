#!/usr/bin/env python3
"""
RB-CSRB-FINALIZE-20261020: finalise all open fabric.vault_forced_credits rows
to honest terminal states, per owner directive 2026-10-20
("disbursements are in the vaults, not en route").

Batch id: finalize-20261020

Disposition map (derived from read-only audit 2026-10-20):
  SETTLE   - rows whose receiving vault exists and holds the credited balance
             -> status='SETTLED', classification='CSRB_DISBURSEMENT',
                is_spendable=1, settled_at=now
             (matches the settled convention used by ALLOC-200/201/202/208/209)
  SETTLE_T - TREASURY_TRANSFER legs whose corridor vault is funded
             -> status='SETTLED', is_spendable=1 (classification preserved)
  VOID     - TREASURY_TRANSFER leg whose corridor vault balance is 0
             -> status='VOID-UNFUNDED-VAULT' (cannot settle an empty vault)
  SUPERSEDE- FUNDING_INSTRUCTION_RECORDED shadow rows on vaults that already
             hold a SETTLED spendable credit
             -> status='SUPERSEDED'

Idempotent: each UPDATE is predicate-guarded on the row's current status, so a
re-run affects 0 rows.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from korenet_mssql import connect  # noqa: E402

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

BATCH = "finalize-20261020"
NOTE_SETTLE = {
    "finalizeBatch": BATCH,
    "statusNote": "vault-to-vault credit settled - disbursed to receiving vault; no bank-rail leg dispatched",
}
NOTE_SUPERSEDE = {
    "finalizeBatch": BATCH,
    "statusNote": "superseded - vault already holds a settled spendable credit; shadow instruction record",
}
NOTE_VOID = {
    "finalizeBatch": BATCH,
    "statusNote": "void - corridor vault balance is 0 at finalisation; cannot settle an unfunded leg",
}

SETTLE_IN_VAULT = [
    "9920b96e-3666-4297-a733-feba63236841:ALLOC-169-USDT",
    "csrb-disburse-20261015-v121b:ALLOC-087",
    "csrb-disburse-20261015-v121b:ALLOC-107",
    "csrb-disburse-20261015-v121b:ALLOC-108-CAD",
    "csrb-disburse-20261015-v121b:ALLOC-109-R11",
    "csrb-disburse-20261015-v121b:ALLOC-109-R23",
    "csrb-disburse-20261015-v121b:ALLOC-109-R3",
    "csrb-disburse-20261015-v121b:ALLOC-203",
]

SETTLE_TREASURY = [
    "sb-treasury-20261016:LEG-1",
    "sb-treasury-20261016:LEG-3",
    "sb-treasury-20261016:LEG-4",
]

VOID_TREASURY = ["sb-treasury-20261016:LEG-2"]  # CABLZAJJ_CORRIDOR balance = 0


def merge_note(metadata, note):
    try:
        doc = json.loads(metadata) if metadata else {}
    except Exception:
        doc = {"raw": metadata}
    doc.update(note)
    return json.dumps(doc, separators=(",", ":"))


def main():
    conn = connect()
    cur = conn.cursor()
    require_autonomy(cur, "csrb_finalize_disbursements", dialect="mssql")
    report = {"batch": BATCH, "steps": []}

    # ---- Step 1: settle the 8 IN_VAULT_ONLY/PENDING vault-credit rows ----
    placeholders = ",".join("?" for _ in SETTLE_IN_VAULT)
    cur.execute(
        f"SELECT correlation_id, metadata FROM fabric.vault_forced_credits "
        f"WHERE correlation_id IN ({placeholders})",
        SETTLE_IN_VAULT,
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        cur.execute(
            "UPDATE fabric.vault_forced_credits SET status='SETTLED', "
            "classification='CSRB_DISBURSEMENT', is_spendable=1, "
            "settled_at=SYSUTCDATETIME(), updated_at=SYSUTCDATETIME(), metadata=? "
            "WHERE correlation_id=? AND status='PENDING'",
            merge_note(md, NOTE_SETTLE),
            cid,
        )
        n += cur.rowcount
    report["steps"].append({"settle_in_vault_only": n})

    # ---- Step 2: settle the 15 FUNDING_INSTRUCTION_RECORDED rows that ARE the
    # credit record (vault has no other settled spendable row) ----
    cur.execute(
        "SELECT correlation_id, metadata FROM fabric.vault_forced_credits p "
        "WHERE p.classification='FUNDING_INSTRUCTION_RECORDED' AND p.status='PENDING' "
        "AND NOT EXISTS (SELECT 1 FROM fabric.vault_forced_credits s "
        "WHERE s.vault_id=p.vault_id AND s.status='SETTLED' AND s.is_spendable=1)"
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        cur.execute(
            "UPDATE fabric.vault_forced_credits SET status='SETTLED', "
            "classification='CSRB_DISBURSEMENT', is_spendable=1, "
            "settled_at=SYSUTCDATETIME(), updated_at=SYSUTCDATETIME(), metadata=? "
            "WHERE correlation_id=? AND status='PENDING'",
            merge_note(md, NOTE_SETTLE),
            cid,
        )
        n += cur.rowcount
    report["steps"].append({"settle_instruction_as_credit": n})

    # ---- Step 3: supersede the remaining shadow instruction records ----
    cur.execute(
        "SELECT correlation_id, metadata FROM fabric.vault_forced_credits p "
        "WHERE p.classification='FUNDING_INSTRUCTION_RECORDED' AND p.status='PENDING' "
        "AND EXISTS (SELECT 1 FROM fabric.vault_forced_credits s "
        "WHERE s.vault_id=p.vault_id AND s.status='SETTLED' AND s.is_spendable=1)"
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        cur.execute(
            "UPDATE fabric.vault_forced_credits SET status='SUPERSEDED', "
            "updated_at=SYSUTCDATETIME(), metadata=? "
            "WHERE correlation_id=? AND status='PENDING'",
            merge_note(md, NOTE_SUPERSEDE),
            cid,
        )
        n += cur.rowcount
    report["steps"].append({"supersede_shadow_instructions": n})

    # ---- Step 4: settle funded treasury legs ----
    placeholders = ",".join("?" for _ in SETTLE_TREASURY)
    cur.execute(
        f"SELECT correlation_id, metadata FROM fabric.vault_forced_credits "
        f"WHERE correlation_id IN ({placeholders})",
        SETTLE_TREASURY,
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        cur.execute(
            "UPDATE fabric.vault_forced_credits SET status='SETTLED', is_spendable=1, "
            "settled_at=SYSUTCDATETIME(), updated_at=SYSUTCDATETIME(), metadata=? "
            "WHERE correlation_id=? AND status='PENDING'",
            merge_note(md, NOTE_SETTLE),
            cid,
        )
        n += cur.rowcount
    report["steps"].append({"settle_treasury": n})

    # ---- Step 5: void the unfunded treasury leg ----
    cur.execute(
        "SELECT correlation_id, metadata FROM fabric.vault_forced_credits "
        "WHERE correlation_id IN (" + ",".join("?" for _ in VOID_TREASURY) + ")",
        VOID_TREASURY,
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        cur.execute(
            "UPDATE fabric.vault_forced_credits SET status='VOID-UNFUNDED-VAULT', "
            "last_error='corridor vault CABLZAJJ_CORRIDOR balance=0 at finalize-20261020; "
            "cannot settle an unfunded leg - flagged for owner review', "
            "updated_at=SYSUTCDATETIME(), metadata=? "
            "WHERE correlation_id=? AND status='PENDING'",
            merge_note(md, NOTE_VOID),
            cid,
        )
        n += cur.rowcount
    report["steps"].append({"void_unfunded_treasury": n})

    conn.commit()

    # ---- Verify: distribution after finalisation ----
    cur.execute(
        "SELECT classification, status, is_spendable, COUNT(*) "
        "FROM fabric.vault_forced_credits "
        "GROUP BY classification, status, is_spendable "
        "ORDER BY classification, status"
    )
    report["post_distribution"] = cur.fetchall()
    cur.execute(
        "SELECT COUNT(*) FROM fabric.vault_forced_credits WHERE status='PENDING'"
    )
    report["remaining_pending"] = cur.fetchone()[0]
    print(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    main()
