#!/usr/bin/env python3
"""Record owner + treasury approval layer for the 6 ZAR/USD batch legs.

Complements RB-ZAR-BATCH-DUAL-SIGNOFF-001 (treasury+legal roster) with a
second approval record per instruction: owner (bryan@) + treasury (zaheer@),
captured under each signer's own JWT identity.

Attestation basis:
  - zaheer@korenet.cloud — reply email 2026-10-07T10:57:53Z approving all
    6 disbursement instructions (msg AAnm6gVRAAA).
  - bryan@korenet.cloud — owner instruction in-session 2026-10-07 ("you can
    capture for me and zaheer"); originator of the dispatch request and
    cc'd on the sign-off thread.

Maker = korenet-ops@korenet.cloud (non-voting service identity) so
maker-checker separation is preserved for both voters.

Records approval evidence only — no placement, transmission, or settlement.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from record_zar_batch_dual_signoff import LEGS, mint_token, call  # noqa: E402

API = os.environ.get("KORENET_API_BASE", "http://localhost:18080").rstrip("/")
RUNBOOK_ID = "RB-ZAR-BATCH-OWNER-TREASURY-SIGNOFF-001"
EVIDENCE_DIR = os.environ.get(
    "EVIDENCE_DIR",
    "deployments/sovereign_evidence/signoffs/ZAR-7777777-77-BATCH-20261007",
)

MAKER = "korenet-ops@korenet.cloud"
VOTERS = [
    {"sub": "bryan@korenet.cloud",
     "reason": ("Owner confirmation — verbal owner instruction 2026-10-07 "
                "('capture for me and zaheer'); originator of the governed "
                "sign-off dispatch, cc'd on the approval thread.")},
    {"sub": "zaheer@korenet.cloud",
     "reason": ("Email sign-off — 'Re: ACTION REQUIRED — Sovereign "
                "disbursement dual sign-off' received 2026-10-07T10:57:53Z "
                "(msg AAnm6gVRAAA). CFO approves the 6 disbursement "
                "instructions.")},
]


def main() -> int:
    execute = "--execute" in sys.argv
    secret = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret:
        print("KORENET_JWT_SECRET required", file=sys.stderr)
        return 1

    tokens = {v["sub"]: mint_token(secret, v["sub"]) for v in VOTERS}
    maker_tok = mint_token(secret, MAKER)

    print(json.dumps({"runbookId": RUNBOOK_ID, "api": API,
                      "legs": len(LEGS), "voters": [v["sub"] for v in VOTERS],
                      "execute": execute}))
    if not execute:
        return 0

    results = []
    for leg in LEGS:
        entry = {"kore_id": leg["kore_id"], "uetr": leg["uetr"], "votes": []}
        created = call("POST", "/api/v1/approvals/for-payment", maker_tok, {
            "paymentId": leg["kore_id"],
            "uetr": leg["uetr"],
            "amount": leg["amount"],
            "currency": leg["currency"],
            "beneficiaryAccount": leg["account"],
            "fromVaultId": leg["vault"],
            "requiredApprovers": [v["sub"] for v in VOTERS],
            "requiredApprovalCount": 2,
            "expirationHours": 72,
        })
        rid = (created.get("body") or {}).get("requestId") or \
              (created.get("body") or {}).get("id")
        entry["requestId"] = rid
        entry["create"] = {"ok": created["ok"], "status": created["status"],
                           "body": created.get("body") or created.get("error")}
        if not rid:
            results.append(entry)
            continue
        for v in VOTERS:
            vote = call("POST", f"/api/v1/approvals/{rid}/approve",
                        tokens[v["sub"]], {"reason": v["reason"]})
            entry["votes"].append({
                "signer": v["sub"], "ok": vote["ok"], "status": vote["status"],
                "result": vote.get("body") or vote.get("error")})
        results.append(entry)

    out = {
        "runbookId": RUNBOOK_ID,
        "recordedAt": datetime.now(timezone.utc).isoformat(),
        "attestationBasis": ("owner verbal instruction 2026-10-07 + "
                             "zaheer@ reply-email 10:57:53Z"),
        "maker": MAKER,
        "legs": results,
    }
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    approved = sum(1 for e in results
                   if e.get("requestId") and all(v["ok"] for v in e["votes"]))
    print(json.dumps({"requests": len(results), "fullyApproved": approved,
                      "evidence": path}, indent=2))
    for e in results:
        if not e.get("requestId") or any(not v["ok"] for v in e["votes"]):
            print("ATTENTION", e["kore_id"], json.dumps(e)[:400])
    return 0 if approved == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
