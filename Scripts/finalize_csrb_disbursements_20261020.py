#!/usr/bin/env python3
"""
RB-CSRB-FINALIZE-20261020: finalise all open fabric.vault_forced_credits rows
to honest terminal states, per owner directive 2026-10-20
("disbursements are in the vaults, not en route").

Batch id: finalize-20261020

Disposition map (derived from read-only audit 2026-10-20), remediated per
BYPASS-AUDIT H1 / payment_truth controls:
  VAULT-DELIVERED - rows whose receiving vault holds the credited balance are
             classified INTERNAL_VAULT_DELIVERY with is_spendable=0. An
             InternalOutcomeDecision (OutcomeDecisionLog, KoreID-chained) is
             recorded per row for BOTH the internal vault-delivery
             classification (accept_for_purpose) and the refused
             beneficiary-credit promotion (fail_closed). The script NEVER
             writes status='UNCONFIRMED_NOT_EVIDENCED' or is_spendable=1: vault balance is an
             internal observation, not authenticated beneficiary-credit
             evidence. Spendable settlement requires a recorded
             BENEFICIARY_CREDIT fact from counterparty-authenticated evidence.
  SUPERSEDE- FUNDING_INSTRUCTION_RECORDED shadow rows on vaults that already
             hold a settled spendable credit
             -> status='SUPERSEDED'
  VOID     - TREASURY_TRANSFER leg whose corridor vault balance is 0
             -> status='VOID-UNFUNDED-VAULT' (cannot settle an empty vault)

Idempotent: each UPDATE is predicate-guarded on the row's current status, so a
re-run affects 0 rows.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "services",
        "shared",
    ),
)
from korenet_mssql import connect  # noqa: E402

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402
import payment_truth as _pt  # noqa: E402
# W7-FAB: decisions must be DURABLE, not just in-process. record_script_decision
# records the same KoreID-chained InternalOutcomeDecision via payment_truth's
# OutcomeDecisionLog AND appends it to the durable JSONL decision log
# (KORENET_SCRIPT_DECISION_LOG_PATH, default data/script-payment-decisions.jsonl).
from payment_idempotency import record_script_decision  # noqa: E402

_DECIDER = "script:finalize_csrb_disbursements_20261020"


def record_decision(scope, decision, evidence_ref="", next_action=""):
    """Record a durable KoreID-chained InternalOutcomeDecision; returns dict.

    Falls back to an explicit ``durable: False`` marker when payment_truth is
    unavailable so the report never silently drops a decision.
    """
    rec = record_script_decision(
        scope=scope,
        decision=decision,
        rule_id="KORENET.VAULT_VS_BENEFICIARY_CREDIT",
        rule_version="1",
        decider=_DECIDER,
        next_authorised_action=next_action
        or "attach authenticated beneficiary-credit evidence then re-run",
        evidence_ref=evidence_ref,
        service="finalize_csrb_disbursements_20261020",
    )
    if rec is None:
        return {
            "decision": decision,
            "scope": scope,
            "rule_id": "KORENET.VAULT_VS_BENEFICIARY_CREDIT",
            "decider": _DECIDER,
            "durable": False,
            "note": "payment_truth unavailable — decision NOT recorded",
        }
    return rec

BATCH = "finalize-20261020"
NOTE_SETTLE = {
    "finalizeBatch": BATCH,
    "statusNote": "vault-to-vault credit delivered to receiving vault; classified "
    "INTERNAL_VAULT_DELIVERY, is_spendable=0 - internal vault credit is never "
    "beneficiary credit; spendable settlement requires authenticated "
    "BENEFICIARY_CREDIT evidence",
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


def _vault_delivered(cur, cid, md, report):
    """Honest internal disposition for a vault-held credit (fail-closed).

    Records two KoreID-chained decisions per row — accept_for_purpose for the
    INTERNAL_VAULT_DELIVERY classification, fail_closed for any
    beneficiary-credit/spendable promotion — then writes the non-spendable
    internal state. Never writes SETTLED or is_spendable=1.
    """
    report["decisions"].append(
        record_decision(
            f"internal_vault_delivery:{cid}",
            _pt.DECISION_ACCEPT_FOR_PURPOSE,
            evidence_ref=f"vault-balance-audit:{BATCH}:{cid}",
            next_action="none - internal vault-delivery classification only",
        )
    )
    report["decisions"].append(
        record_decision(
            f"beneficiary_credit_promotion:{cid}",
            _pt.DECISION_FAIL_CLOSED,
            next_action="attach authenticated BENEFICIARY_CREDIT evidence "
            "(counterparty statement) then re-run settlement",
        )
    )
    # Latch-bound per write: the caller's check does not cover this function
    # when it is invoked in a loop long after arming state could have changed.
    require_autonomy(cur, "csrb_finalize_vault_delivered", dialect="mssql")
    cur.execute(
        "UPDATE fabric.vault_forced_credits SET status='VAULT_DELIVERED', "
        "classification='INTERNAL_VAULT_DELIVERY', is_spendable=0, "
        "settled_at=NULL, updated_at=SYSUTCDATETIME(), metadata=? "
        "WHERE correlation_id=? AND status='PENDING'",
        merge_note(md, NOTE_SETTLE),
        cid,
    )
    return cur.rowcount


def main():
    conn = connect()
    cur = conn.cursor()
    require_autonomy(cur, "csrb_finalize_disbursements", dialect="mssql")
    report = {"batch": BATCH, "steps": [], "decisions": []}

    # ---- Step 1: vault-deliver the 8 IN_VAULT_ONLY/PENDING vault-credit rows.
    # BLOCKED from SETTLED/is_spendable: no authenticated beneficiary-credit
    # evidence exists — internal vault credit is classified, never promoted.
    placeholders = ",".join("?" for _ in SETTLE_IN_VAULT)
    cur.execute(
        f"SELECT correlation_id, metadata FROM fabric.vault_forced_credits "
        f"WHERE correlation_id IN ({placeholders}) AND status='PENDING'",
        SETTLE_IN_VAULT,
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        n += _vault_delivered(cur, cid, md, report)
    report["steps"].append(
        {
            "vault_delivered_internal_in_vault_only": n,
            "blockedSettlementPromotions": n,
        }
    )

    # ---- Step 2: vault-deliver the FUNDING_INSTRUCTION_RECORDED rows that ARE
    # the credit record (vault has no other settled spendable row). Same
    # fail-closed rule: internal delivery only, never spendable.
    cur.execute(
        "SELECT correlation_id, metadata FROM fabric.vault_forced_credits p "
        "WHERE p.classification='FUNDING_INSTRUCTION_RECORDED' AND p.status='PENDING' "
        "AND NOT EXISTS (SELECT 1 FROM fabric.vault_forced_credits s "
        "WHERE s.vault_id=p.vault_id AND s.status='SETTLED' AND s.is_spendable=1)"
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        n += _vault_delivered(cur, cid, md, report)
    report["steps"].append(
        {
            "vault_delivered_internal_instruction_as_credit": n,
            "blockedSettlementPromotions": n,
        }
    )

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

    # ---- Step 4: vault-deliver the funded treasury legs (same fail-closed
    # rule — internal delivery only, never SETTLED/is_spendable).
    placeholders = ",".join("?" for _ in SETTLE_TREASURY)
    cur.execute(
        f"SELECT correlation_id, metadata FROM fabric.vault_forced_credits "
        f"WHERE correlation_id IN ({placeholders}) AND status='PENDING'",
        SETTLE_TREASURY,
    )
    rows = cur.fetchall()
    n = 0
    for cid, md in rows:
        n += _vault_delivered(cur, cid, md, report)
    report["steps"].append(
        {
            "vault_delivered_internal_treasury": n,
            "blockedSettlementPromotions": n,
        }
    )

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
    blocked = sum(
        s.get("blockedSettlementPromotions", 0) for s in report["steps"]
    )
    report["beneficiaryCreditPromotion"] = (
        "BLOCKED_NO_AUTHENTICATED_EVIDENCE" if blocked else "NOT_ATTEMPTED"
    )
    report["status"] = (
        "BLOCKED" if blocked else "COMPLETED"
    )
    print(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    main()
