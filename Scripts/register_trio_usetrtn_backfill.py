#!/usr/bin/env python3
"""Resync/backfill for the 3-leg disbursement pack into the settlement
pipeline: universal-settlement (fabric.TreasuryTransfers) correlation rows
for LEDGER_SYNC -> USETTLE -> RTN -> QGM_ANCHOR evidence flow.

Legs (2026-10-09 owner directive — leg 1 Standard Bank treasury, legs 2+3
Investec nostro):

  leg 1  RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001
         STANDBANK_ZAR_CORRIDOR / 421058796 -> SBSA 10277185279 (SBZAZAJJ)
  leg 2  RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001
         kcsa_vault / 50023258486 -> Capitec 1560706447 (CABLZAJJ)
  leg 3  RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001
         kcsa_vault / 50023258486 -> FNB 63143136273 (FIRNZAJJ)

Leg 3 is already registered by the ZAR batch run
(RB-ZAR-BATCH-DUAL-SIGNOFF-001, TransferId 6f382472-...) — this script treats
it as a resync check: reports the existing row, does not duplicate it.

Legs 1+2 do not have signoff-minted UETRs. Their UETR is the approval
envelope correlationId, which only exists once the sealed-register handler
has run. This script therefore reads the handlers' sealed evidence JSONs
(deployments/sovereign_evidence/{RUNBOOK}-{uetr12}.json) and backfills a
TreasuryTransfers row per recorded instruction. No evidence file -> no row:
fail closed, nothing is invented.

Safety:
  * MovementStatus = PENDING_APPROVAL — orchestrator never claims it; only
    an explicit VectorZulu authorization + runbook gate can release it.
  * Status = PENDING — nothing here marks any leg dispatched or settled.
  * Idempotent: skips legs whose TransferId already exists.
  * ackStage PRE_ACK until a bank-issued ack lands on
    rail_sync_ledger.last_ack_at; ack is never assumed or minted locally.

Mode:
  (default)   report the evidence-backed registration plan

Direct execution is intentionally unavailable. Apply the plan only through a
registered, approval-gated runbook with PNR preflight.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = REPO / "deployments" / "sovereign_evidence"

LEGS = [
    {
        "runbook": "RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001",
        "kore_id": "MAIDEN-BRYAN",
        "from_vault": "STANDBANK_ZAR_CORRIDOR",
        "to_recipient": "BEN-SBZA-10277185279",
        "method": "SAMOS_RTGS",
        "destination": "SBSA acct 10277185279 (SBZAZAJJ) via SAMOS RTGS",
        "rtn_node": "bank-standard-bank-southafricanorth",
        "mesh_relay": "korenet.bank-rail.standardbank.production.southafricanorth",
        "registered_uetr": None,
    },
    {
        "runbook": "RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001",
        "kore_id": "KORE-ENT-058F062B-0E5A",
        "from_vault": "kcsa_vault",
        "to_recipient": "SOV-CABLZAJJ-1560706447",
        "method": "SAMOS_RTGS",
        "destination": "Capitec acct 1560706447 (CABLZAJJ) via SAMOS RTGS",
        "rtn_node": "bank-capitec-southafricanorth",
        "mesh_relay": "korenet.bank-rail.capitec.production.southafricanorth",
        "registered_uetr": None,
    },
    {
        # Already registered by RB-ZAR-BATCH-DUAL-SIGNOFF-001 — resync check only.
        "runbook": "RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001",
        "kore_id": "MAIDEN-BRYAN",
        "from_vault": "kcsa_vault",
        "to_recipient": "BEN-FNB-63143136273",
        "method": "SAMOS_RTGS",
        "destination": "FNB acct 63143136273 (FIRNZAJJ) via SAMOS RTGS at SARB",
        "rtn_node": "bank-fnb-southafricanorth",
        "mesh_relay": "korenet.bank-rail.fnb.production.southafricanorth",
        "registered_uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
        "registered_payment_id": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
    },
]


def find_evidence(runbook: str) -> dict | None:
    """Locate the sealed evidence JSON for a runbook's recorded instruction."""
    for f in sorted(EVIDENCE_DIR.glob(f"{runbook}-*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if doc.get("runbookId") == runbook and doc.get("uetr"):
            return doc
    return None


def main() -> int:
    execute = "--execute" in sys.argv
    corr = str(uuid.uuid4())

    plan = []
    for leg in LEGS:
        uetr = leg["registered_uetr"]
        payment_id = leg.get("registered_payment_id")
        ev = None
        if not uetr:
            ev = find_evidence(leg["runbook"])
            if ev:
                uetr = ev["uetr"]
                payment_id = ev.get("canonicalPaymentId")
        plan.append(
            {**leg, "uetr": uetr, "payment_id": payment_id, "evidence": bool(ev)}
        )

    print(
        json.dumps(
            {
                "dryRun": True,
                "correlationId": corr,
                "legs": [
                    {
                        "runbook": p["runbook"],
                        "uetr": p["uetr"],
                        "evidenceSealed": p["evidence"],
                    }
                    for p in plan
                ],
            },
            indent=2,
        )
    )
    if execute:
        print(
            json.dumps(
                {
                    "error": "direct execution disabled",
                    "requiredPath": "registered runbook with approval and PNR preflight",
                    "correlationId": corr,
                }
            ),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
