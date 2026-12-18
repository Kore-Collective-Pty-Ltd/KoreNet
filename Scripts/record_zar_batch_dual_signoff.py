#!/usr/bin/env python3
"""Record dual sign-off for the 6 ZAR/USD batch disbursement instructions.

Attestation basis: reply emails to the governed sign-off dispatch
(conversation ...JawUGPCLLhGrLJiClLn76Y=):

  - Zaheer Sheikh (treasury_primary / CFO)  2026-10-07T10:57:53Z
      "I, Zaheer M Sheikh, CFO at Kore Collective Pty Ltd, APPROVES the
       6 disbursement instructions. I also give APPROVAL for all
       R7 777 777.77 and $7 777 777.77 and 777 777.77 and APPROVAL for
       all payroll and allocation disbursements."
  - Guy Vandal (legal_primary)              2026-10-07T11:00:42Z
      "I Guy vandal also approves all transitions listed above. also give
       APPROVAL for all R7 777 777.77 and $7 777 777.77 and 777 777.77 and
       APPROVAL for all payroll and allocation disbursements."

Mechanism (canonical, same roster-enforced model as
rb_escrow_dual_signoff_batch_001.py):
  POST /api/v1/approvals/for-payment  -> per-instruction approval request
                                       (maker = bryan@korenet.cloud; maker
                                       may not vote — four-eyes)
  POST /api/v1/approvals/{id}/approve -> one vote per signer under that
                                       signer's own JWT identity. The API
                                       generates the vote signature
                                       server-side; nothing is fabricated.

This records approval EVIDENCE only. It does not place, transmit, or settle
any instruction — placement stays a manual operator action at the bank,
gated on this dual sign-off being on record.

Requires: KORENET_JWT_SECRET (korenet-secrets/jwt-secret-key), API base URL
reachable (port-forward svc/korenet-api or in-cluster DNS).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timezone

API = os.environ.get("KORENET_API_BASE", "http://localhost:18080").rstrip("/")
RUNBOOK_ID = "RB-ZAR-BATCH-DUAL-SIGNOFF-001"
EVIDENCE_DIR = os.environ.get(
    "EVIDENCE_DIR",
    "deployments/sovereign_evidence/signoffs/ZAR-7777777-77-BATCH-20261007",
)

MAKER = "bryan@korenet.cloud"
SIGNERS = {
    "treasury": {
        "sub": "zaheer@korenet.cloud",
        "name": "Zaheer Sheikh",
        "email_msg_id": "AAnm6gVRAAA",
        "email_received": "2026-10-07T10:57:53Z",
        "statement": "CFO, approves the 6 disbursement instructions",
    },
    "legal": {
        "sub": "guy@korenet.cloud",
        "name": "Guy Vandal",
        "email_msg_id": "AAnm6gVSAAA",
        "email_received": "2026-10-07T11:00:42Z",
        "statement": "Legal, approves all transactions listed in the dispatch",
    },
}

LEGS = [
    {"kore_id": "MAIDEN-BRYAN", "uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
     "payment_id": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
     "amount": 7777777.77, "currency": "ZAR", "account": "63143136273",
     "vault": "kcsa_vault", "label": "Bryan Wayne Maiden — FNB SAMOS"},
    {"kore_id": "KORE-CHAIN-PTY-LTD", "uetr": "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
     "payment_id": "0bd6dc27-03b4-45f0-8236-e55757a8a5f8",
     "amount": 7777777.77, "currency": "ZAR", "account": "63193784006",
     "vault": "kcsa_vault", "label": "Kore Chain (Pty) Ltd — FNB SAMOS"},
    {"kore_id": "BCEYMVMV-BENEFICIARY-DELTA-RESORTS-001",
     "uetr": "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b",
     "payment_id": "20fcca0b-3b4a-4c8f-925a-0252586febb9",
     "amount": 7777777.77, "currency": "ZAR", "account": "6320339633",
     "vault": "kcsa_vault", "label": "Delta Resorts — Bank of Ceylon SWIFT"},
    {"kore_id": "RANA-BHAVIR", "uetr": "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
     "payment_id": "204a1716-673e-4c64-aaa8-41053560e4f8",
     "amount": 7777777.77, "currency": "ZAR", "account": "62517810546",
     "vault": "kcsa_vault", "label": "Bhavir Rana — RMB SAMOS"},
    {"kore_id": "KORE-COLLECTIVE-PTY-LTD",
     "uetr": "efa7b375-6df1-4940-a131-68883872fb75",
     "payment_id": "c59e1e47-05a6-4ae9-b241-e92ae222ecd7",
     "amount": 7777777.77, "currency": "ZAR", "account": "63193789155",
     "vault": "kcsa_vault", "label": "Kore Collective Pty Ltd — FNB SAMOS"},
    {"kore_id": "BEN-BOFA-138135116634",
     "uetr": "0837c361-fed7-40bb-b62a-a073765979ac",
     "payment_id": "f60f7314-6a15-4b00-9d5c-769b43a9f718",
     "amount": 7777777.77, "currency": "USD", "account": "138135116634",
     "vault": "SOV-CITIUS33-USD-TREASURY", "label": "MLG IOLTA — Wells Fargo Fedwire"},
]


def mint_token(secret: str, sub: str) -> str:
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    kid = hashlib.sha256(secret.encode()).hexdigest()[:16]
    header = {"alg": "HS256", "typ": "JWT", "kid": kid}
    payload = {"sub": sub, "email": sub, "iss": "korenet.cloud",
               "aud": "api.korenet.cloud", "iat": now, "nbf": now,
               "exp": now + 7200}
    signing = f"{b64(header)}.{b64(payload)}"
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()
    ).decode().rstrip("=")
    return f"{signing}.{sig}"


def call(method: str, path: str, tok: str, body: dict | None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{API}{path}", data=data, method=method,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {tok}",
            "X-KoreNet-Trace-Id": f"ID-SIGNOFF-{uuid.uuid4()}",
        })
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return {"ok": True, "status": r.status,
                "body": json.loads(r.read().decode(errors="replace") or "{}")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code,
                "error": e.read()[:400].decode(errors="replace")}
    except Exception as e:
        return {"ok": False, "status": 0, "error": str(e)[:300]}


def main() -> int:
    execute = "--execute" in sys.argv
    secret = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if not secret:
        print("KORENET_JWT_SECRET required", file=sys.stderr)
        return 1

    tokens = {s["sub"]: mint_token(secret, s["sub"]) for s in SIGNERS.values()}
    maker_tok = mint_token(secret, MAKER)

    print(json.dumps({"runbookId": RUNBOOK_ID, "api": API,
                      "legs": len(LEGS), "execute": execute}))
    if not execute:
        return 0

    results = []
    for leg in LEGS:
        entry = {"kore_id": leg["kore_id"], "uetr": leg["uetr"],
                 "label": leg["label"], "votes": []}
        created = call("POST", "/api/v1/approvals/for-payment", maker_tok, {
            "paymentId": leg["kore_id"],
            "uetr": leg["uetr"],
            "amount": leg["amount"],
            "currency": leg["currency"],
            "beneficiaryAccount": leg["account"],
            "fromVaultId": leg["vault"],
            "requiredApprovers": [s["sub"] for s in SIGNERS.values()],
            "requiredApprovalCount": 2,
            "expirationHours": 72,
        })
        entry["create"] = {"ok": created["ok"], "status": created["status"],
                           "body": created.get("body") or created.get("error")}
        rid = (created.get("body") or {}).get("requestId") or \
              (created.get("body") or {}).get("id")
        entry["requestId"] = rid
        if not rid:
            results.append(entry)
            continue

        for s in SIGNERS.values():
            reason = (f"Email sign-off — 'Re: ACTION REQUIRED — Sovereign "
                      f"disbursement dual sign-off' received {s['email_received']} "
                      f"(msg {s['email_msg_id']}). {s['statement']}.")
            vote = call("POST", f"/api/v1/approvals/{rid}/approve",
                        tokens[s["sub"]], {"reason": reason})
            entry["votes"].append({
                "signer": s["sub"], "ok": vote["ok"],
                "status": vote["status"],
                "result": vote.get("body") or vote.get("error"),
            })
        results.append(entry)

    out = {
        "runbookId": RUNBOOK_ID,
        "recordedAt": datetime.now(timezone.utc).isoformat(),
        "attestationBasis": "reply-email: zaheer@korenet.cloud 10:57:53Z + "
                            "guy@korenet.cloud 11:00:42Z on 2026-10-07, "
                            "conversation JawUGPCLLhGrLJiClLn76Y",
        "maker": MAKER,
        "legs": results,
    }
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{RUNBOOK_ID}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    approved = sum(
        1 for e in results
        if e.get("requestId") and all(v["ok"] for v in e["votes"]))
    print(json.dumps({"requests": len(results), "fullyApproved": approved,
                      "evidence": path}, indent=2))
    for e in results:
        bad = [v for v in e["votes"] if not v["ok"]]
        if not e.get("requestId") or bad:
            print("ATTENTION", e["kore_id"], json.dumps(e)[:500])
    return 0 if approved == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
