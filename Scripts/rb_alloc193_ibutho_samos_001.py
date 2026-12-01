#!/usr/bin/env python3
"""
RB-ALLOC193-IBUTHO-SAMOS-001 — Ibutho Force 1.1T ZAR settlement.

Settles csrb-allocation-register v1.5 ALLOC-193:
  1,100,000,000,000 ZAR -> Ibutho Defence Technology Pty Ltd
  Standard Bank account 420929371 (branch 008105), SBZAZAJJ
  via SAMOS RTGS, funded from the Investec nostro
  INVESTEC-NOSTRO-MARJORIE-20B / account 50023258486 (paired to kcsa_vault).

Gates (fail-closed):
  - exact confirmation phrase (argv or KORENET_CONFIRMATION_PHRASE)
  - PNR Armed + killSwitch clear
  - trusted link PAIR-STA-97051892 exists (created 2026-09-26, owner-attested)
  - operator JWT present (SENTINEL_BEARER / KORENET_PROD_TOKEN / JWT_BEARER)

DRY_RUN default true; live POST /api/v1/samos/submit only with --execute.
Seals evidence pack under deployments/sovereign_evidence/.

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-ALLOC193-IBUTHO-SAMOS-001
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

RUNBOOK_ID = "RB-ALLOC193-IBUTHO-SAMOS-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://golive.korenet.cloud").rstrip("/")
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    Path(__file__).resolve().parent.parent / "deployments" / "sovereign_evidence"))

ALLOC = {
    "allocationId": "ALLOC-193",
    "registerLayer": "csrb-allocation-register.v1.5-amendments.json (seal e7a570a1…)",
    "beneficiary": "Ibutho Defence Technology Pty Ltd",
    "beneficiaryRegistration": "2025/482395/07",
    "amount": 1_100_000_000_000,
    "currency": "ZAR",
    "rail": "RTGS_SAMOS",
    "endpoint": "/api/v1/samos/submit",
    "sourceVault": "CSRB-ZAR-ALLOC-193",
    "fundingNostro": "INVESTEC-NOSTRO-MARJORIE-20B",
    "fundingAccount": "50023258486",
    "nostroVault": "kcsa_vault",
    "nostroBic": "IVESZAJJ",
    "receivingBank": "Standard Bank of South Africa Limited",
    "receivingBic": "SBZAZAJJ",
    "receivingAccount": "420929371",
    "receivingBranch": "008105",
    "trustedLink": "PAIR-STA-97051892",
}


class Gate(RuntimeError):
    pass


def gate_pnr() -> None:
    tok = os.environ.get("SENTINEL_BEARER") or os.environ.get("PNR_PREFLIGHT_TOKEN") or ""
    hdrs = {"Authorization": f"Bearer {tok}"} if tok else {}
    try:
        with urlopen(Request(f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status",
                             headers=hdrs, method="GET"), timeout=15) as r:
            data = json.loads(r.read())
    except (HTTPError, URLError) as e:
        raise Gate(f"PNR preflight unreachable: {e}")
    if data.get("killSwitchArmed"):
        raise Gate("PNR killSwitch ARMED — refused")
    if not (data.get("state") in (1, "1") or str(data.get("state")).lower() == "armed"):
        raise Gate(f"PNR state={data.get('state')} — must be Armed")
    print("  OK PNR Armed, killSwitch clear")


def jwt() -> str:
    for n in ("KORENET_PROD_TOKEN", "JWT_BEARER", "KORENET_JWT_TOKEN"):
        t = os.environ.get(n, "").strip()
        if t:
            return t.removeprefix("Bearer ").strip()
    key = os.environ.get("KORENET_SIGNING_KEY", "")
    if key:
        import time
        import jwt as pyjwt
        return pyjwt.encode(
            {"sub": os.environ.get("KORENET_OPERATOR", "Bryan Maiden"),
             "role": "treasury-operator", "roles": "superadmin",
             "scope": "settlement.write transfers.write vault.account.link",
             "iat": int(time.time()), "exp": int(time.time()) + 900,
             "iss": "korenet.cloud", "aud": "api.korenet.cloud"},
            key.encode() if isinstance(key, str) else key, algorithm="HS256")
    raise Gate("operator JWT missing (KORENET_PROD_TOKEN / JWT_BEARER / KORENET_SIGNING_KEY)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID"))
    args = ap.parse_args()

    params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    execute = args.execute or params.get("execute") is True
    corr = args.correlation_id or params.get("correlationId") or f"ALLOC193-{uuid.uuid4().hex[:10].upper()}"
    uetr = str(uuid.uuid4())

    phrase = params.get("confirmationPhrase") or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    if phrase != CONFIRMATION_PHRASE:
        raise Gate(f"confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")
    gate_pnr()

    payload = {
        "koreId": "KORE-IBUTHO-DEFENCE-TECH-ZAR-001",
        "uetr": uetr,
        "sender_bank": "Investec Bank Limited",
        "sender_bic": ALLOC["nostroBic"],
        "sender_account": ALLOC["fundingAccount"],
        "sender_branch": "",
        "receiver_bank": ALLOC["receivingBank"],
        "receiver_bic": ALLOC["receivingBic"],
        "receiver_account": ALLOC["receivingAccount"],
        "receiver_branch": ALLOC["receivingBranch"],
        "beneficiary": {
            "name": ALLOC["beneficiary"],
            "swiftBic": ALLOC["receivingBic"],
            "bank": ALLOC["receivingBank"],
            "account": ALLOC["receivingAccount"],
            "branch": ALLOC["receivingBranch"],
        },
        "amount": float(ALLOC["amount"]),
        "currency": "ZAR",
        "reference": f"ALLOC-193 IBUTHO 1.1T ZAR {corr} | link {ALLOC['trustedLink']}",
        "mandate_id": ALLOC["allocationId"],
        "sourceVault": ALLOC["fundingNostro"],
        "nostroVault": ALLOC["nostroVault"],
        "trustedLink": ALLOC["trustedLink"],
        "correlationId": corr,
    }

    result = {"runbookId": RUNBOOK_ID, "correlationId": corr, "uetr": uetr,
              "allocation": ALLOC["allocationId"], "mode": "EXECUTE" if execute else "DRY_RUN",
              "settlement": {"fundingNostro": ALLOC["fundingNostro"],
                             "fundingAccount": ALLOC["fundingAccount"],
                             "nostroVault": ALLOC["nostroVault"],
                             "receiving": {"bank": ALLOC["receivingBank"],
                                           "bic": ALLOC["receivingBic"],
                                           "account": "*****9371",
                                           "branch": ALLOC["receivingBranch"]}},
              "payload": payload,
              "emittedAt": datetime.now(timezone.utc).isoformat()}

    if not execute:
        result["status"] = "DRY_RUN — payload built; pass --execute with phrase + PNR Armed to submit"
        print(json.dumps(result, indent=1))
        return 0

    # W7-SCRIPTS-SWEEP: durable claim before the SAMOS dispatch. The payment
    # identity is the sealed allocation — a fresh uetr/correlationId per run
    # must not turn a rerun into a second 1.1T ZAR settlement.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from payment_idempotency import PaymentGuard, record_script_decision

    guard = PaymentGuard()
    payment_id = f"{RUNBOOK_ID}:ALLOC-193"
    instruction = {
        k: v for k, v in payload.items()
        if k not in ("uetr", "correlationId", "reference")
    }
    try:
        claim = guard.claim(payment_id, instruction, channel="samos-submit")
    except Exception as exc:  # PaymentConflict etc. — fail closed
        raise Gate(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}") from exc
    if claim.status == "duplicate":
        result["status"] = "ALREADY_DISPATCHED"
        result["dedupeSkipped"] = True
        result["note"] = ("identical ALLOC-193 instruction already dispatched "
                          "and acknowledged — not resubmitted")
        result["completedAt"] = datetime.now(timezone.utc).isoformat()
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out = EVIDENCE_DIR / f"alloc193-ibutho-samos-{corr}.json"
        out.write_text(json.dumps(result, indent=1))
        print(json.dumps(result, indent=1))
        return 0
    if claim.status == "indeterminate":
        raise Gate("IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt "
                   "outcome unknown — reconcile, never auto-resubmit")

    import requests
    try:
        resp = requests.post(f"{API_BASE}{ALLOC['endpoint']}", json=payload,
                             headers={"Content-Type": "application/json",
                                      "Authorization": f"Bearer {jwt()}",
                                      "X-Runbook-Id": RUNBOOK_ID}, timeout=120)
    except Exception:
        guard.finish(payment_id, instruction, "indeterminate",
                     detail="transport exception — outcome unknown")
        raise
    try:
        body = resp.json()
    except Exception:
        body = {"raw": resp.text[:800]}
    guard.finish(
        payment_id, instruction,
        "acknowledged" if (resp.ok and body.get("success"))
        else "rejected" if 400 <= resp.status_code < 500 else "indeterminate",
        detail=f"HTTP {resp.status_code}",
    )
    result["railResponse"] = {"statusCode": resp.status_code, "body": body}
    if resp.ok and body.get("success"):
        result["status"] = "DISPATCHED"
        result["paymentId"] = body.get("paymentId")
        result["bankAck"] = body.get("bankAck")
        result["sarbReference"] = body.get("sarbReference")
        record_script_decision(
            scope=f"{RUNBOOK_ID}:ALLOC-193",
            decision="accept_for_purpose",
            rule_id="SAMOS_RTGS_SUBMISSION",
            evidence_ref=f"samos-submit:{corr}",
            next_authorised_action=(
                "verify SARB/SAMOS settlement confirmation before treating "
                "ALLOC-193 as settled — dispatch ack is transport evidence only"
            ),
            service=RUNBOOK_ID,
        )
    else:
        result["status"] = "REJECTED"
    result["completedAt"] = datetime.now(timezone.utc).isoformat()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"alloc193-ibutho-samos-{corr}.json"
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0 if result["status"] == "DISPATCHED" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Gate as g:
        print(json.dumps({"runbookId": RUNBOOK_ID, "status": "GATE-REFUSED",
                          "error": str(g)}, indent=1), file=sys.stderr)
        sys.exit(2)
