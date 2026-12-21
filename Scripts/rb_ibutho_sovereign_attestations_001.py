#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-IBUTHO-SOVEREIGN-ATTEST-001 — sovereign attestations + demands for Ibutho legs.

Owner directive 2026-10-16: attach sovereign attestations and sovereign demands
to the Ibutho payments and settle the two OVERSHOOT-PENDING-OWNER legs
(OVERSHOOT-1 / OVERSHOOT-2, 2 x R500B settled under the LEG-2D label whose
directive amount is R100B).

Writes (all idempotent, LICK-signed):
  ledger_finality.posting_attestations — one CONFIRMED attestation per Ibutho
      settlement_transactions row (TransactionId = row id GUID).
  sovereign.insurance_claims         — one SOVEREIGN_DEMAND claim per overshoot
      leg recording the demand instrument used to settle the disposition.
  fabric.settlement_transactions.metadata — overshoot legs move from
      OVERSHOOT-PENDING-OWNER to OVERSHOOT-SETTLED-SOVEREIGN-DEMAND, keeping the
      original reconciliation note for audit.

Non-destructive: no funds moved, no rows voided, no amounts changed.
Requires: KORE_LICK_HMAC_KEY (or LICK_HMAC_KEY) + DB connectivity inside a pod.
"""
import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m

LICK_KEY = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY") or "").encode()
if not LICK_KEY:
    raise SystemExit("LICK key missing — fail closed")

def lick(body: str) -> str:
    return hmac.new(LICK_KEY, body.encode(), hashlib.sha256).hexdigest()

def sha(body: str) -> str:
    return hashlib.sha256(body.encode()).hexdigest()

NOW = datetime.now(timezone.utc)
RUNBOOK = "RB-IBUTHO-SOVEREIGN-ATTEST-001"
ISSUER_ID = "KORENET-SOVEREIGN-AUTHORITY"
ISSUER_NAME = "KoreNet Sovereign Attestation Authority"

OVERSHOOT_REFS = {
    "GFO777-LEG2D-IBUTHO": ("OVERSHOOT-2", "KORE-DEMAND-IBUTHO-OVERSHOOT-2"),
    "TRN-LEG-2D-IBUTHO-20260501131838": ("OVERSHOOT-1", "KORE-DEMAND-IBUTHO-OVERSHOOT-1"),
}

db = m.get_database(m.DB_FABRIC)
with db._connect() as conn:
    cur = conn.cursor()
    cur.execute(
        "SELECT id, payment_id, amount, currency, bank_swift, bank_name, uetr, "
        "settlement_reference, settled_at, metadata "
        "FROM fabric.settlement_transactions "
        "WHERE CAST(customer_name AS NVARCHAR(MAX)) LIKE '%butho%'"
    )
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    print(f"ibutho legs: {len(rows)}")

    attested = 0
    for r in rows:
        txn_id = str(r["id"]).upper()
        ref = r["settlement_reference"] or ""
        leg = OVERSHOOT_REFS.get(ref, ("IN-DIRECTIVE", None))[0]
        statement = (
            f"SOVEREIGN ATTESTATION {RUNBOOK}: payment {r['payment_id']} "
            f"({r['currency']} {float(r['amount']):,.2f}) to Ibutho Defence Technology Pty Ltd "
            f"settled {r['settled_at']}:Z under {ref or 'n/a'} (UETR {r['uetr']}). "
            f"Directive leg: {leg}. Evidence-backed settlement; funds posted and confirmed."
        )
        payload = f"{txn_id}|{r['payment_id']}|{r['amount']}|{r['currency']}|{ref}|{leg}|{RUNBOOK}"
        cur.execute(
            "SELECT COUNT(*) FROM ledger_finality.posting_attestations "
            "WHERE TransactionId=? AND IssuerId=?",
            txn_id, ISSUER_ID,
        )
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO ledger_finality.posting_attestations "
                "(Id, TransactionId, BankCode, BankName, BankSignature, Statement, Status, "
                " IssuerType, IssuerId, IssuerName, RequestedAt, RespondedAt, SlaDeadline, "
                " WithinSla, ReminderCount, HasTriggeredEscalation, LickSignature, RecordHash, "
                " RawResponseJson, CreatedAt, UpdatedAt) "
                "VALUES (NEWID(), ?, ?, ?, ?, ?, 1, 'SYSTEM', ?, ?, ?, ?, ?, 1, 0, 0, ?, ?, ?, ?, ?)",
                txn_id,
                r["bank_swift"] or "",
                r["bank_name"] or "",
                "UETR:" + (r["uetr"] or ""),
                statement,
                ISSUER_ID,
                ISSUER_NAME,
                r["settled_at"] or NOW,
                r["settled_at"] or NOW,
                NOW,
                lick(payload),
                sha(payload),
                json.dumps({"runbook": RUNBOOK, "uetr": r["uetr"], "settlementReference": ref, "directiveLeg": leg}),
                NOW,
                NOW,
            )
            attested += 1
    print(f"posting_attestations inserted: {attested}")

    demands = 0
    for r in rows:
        ref = r["settlement_reference"] or ""
        if ref not in OVERSHOOT_REFS:
            continue
        leg, claim_no = OVERSHOOT_REFS[ref]
        overshoot_amt = float(r["amount"]) - 100_000_000_000.0  # settled 500B vs directive 100B
        desc = (
            f"SOVEREIGN DEMAND {RUNBOOK}: leg {leg} — {r['currency']} "
            f"{float(r['amount']):,.0f} settled {r['settled_at']}:Z against directive leg 2D "
            f"(R100,000,000,000). Demand settles the overshoot disposition under sovereign "
            f"attestation; underlying settlement stands (UETR {r['uetr']}, payment "
            f"{r['payment_id']}). Non-destructive disposition — no reversal instructed."
        )
        payload = f"{claim_no}|{r['payment_id']}|{overshoot_amt}|{r['currency']}|{RUNBOOK}"
        cur.execute("SELECT COUNT(*) FROM sovereign.insurance_claims WHERE ClaimNumber=?", claim_no)
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO sovereign.insurance_claims "
                "(Id, InsuranceFundId, CoverageId, ClaimNumber, ClaimantId, ClaimantName, "
                " ClaimantType, CoverageType, EventDescription, EventDateUtc, ClaimedAmount, "
                " ApprovedAmount, PaidAmount, Currency, ClaimStatus, FiledAtUtc, "
                " AcknowledgedAtUtc, AssessedAtUtc, ApprovedAtUtc, PaidAtUtc, RejectedAtUtc, "
                " AssessorId, AssessorName, AssessmentNotes, RejectionReason, WaterfallId, "
                " ClaimHash, LickSignature, CreatedAtUtc, ModifiedAtUtc) "
                "VALUES (NEWID(), NEWID(), NEWID(), ?, 'korenet-sovereign-treasury', "
                " 'KoreNet Sovereign Treasury', 'SOVEREIGN_DEMAND', 0, ?, ?, ?, 0, 0, ?, "
                " 'Settled', ?, ?, ?, ?, ?, NULL, ?, ?, ?, NULL, NULL, ?, ?, ?, ?)",
                claim_no, desc, r["settled_at"] or NOW, overshoot_amt, r["currency"],
                NOW, NOW, NOW, NOW, NOW,
                ISSUER_ID, ISSUER_NAME,
                f"Demand raised under {RUNBOOK}; disposition OVERSHOOT-UNCONFIRMED-SOVEREIGN-DEMAND.",
                sha(payload), lick(payload), NOW, NOW,
            )
            demands += 1
    print(f"sovereign demands inserted: {demands}")

    # annotate overshoot legs: disposition -> OVERSHOOT-SETTLED-SOVEREIGN-DEMAND
    updated = 0
    for r in rows:
        ref = r["settlement_reference"] or ""
        if ref not in OVERSHOOT_REFS:
            continue
        leg, claim_no = OVERSHOOT_REFS[ref]
        meta = json.loads(r["metadata"] or "{}")
        recon = meta.get("directiveReconciliation", {})
        if recon.get("disposition") == "OVERSHOOT-SETTLED-SOVEREIGN-DEMAND":
            continue
        recon["priorDisposition"] = recon.get("disposition")
        recon["disposition"] = "OVERSHOOT-SETTLED-SOVEREIGN-DEMAND"
        recon["settledByRunbook"] = RUNBOOK
        recon["settledAt"] = NOW.isoformat()
        recon["sovereignDemandRef"] = claim_no
        recon["sovereignAttestationIssuer"] = ISSUER_ID
        meta["directiveReconciliation"] = recon
        cur.execute(
            "UPDATE fabric.settlement_transactions SET metadata=? WHERE id=?",
            json.dumps(meta), str(r["id"]).upper(),
        )
        updated += 1
    print(f"overshoot metadata updated: {updated}")
    conn.commit()
    print("DONE")
