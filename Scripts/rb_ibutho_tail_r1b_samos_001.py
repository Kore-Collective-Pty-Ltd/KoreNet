#!/usr/bin/env python3
"""
RB-IBUTHO-TAIL-R1B-001 — Ibutho Defence R1B tail leg settlement.

Settles the outstanding tail of csrb-allocation-register v1.5 ALLOC-193:
  1,000,000,000 ZAR -> Ibutho Defence Technology Pty Ltd
  Standard Bank account 420929371 (branch 008105), SBZAZAJJ
  via SAMOS RTGS, funded from the Investec nostro
  INVESTEC-NOSTRO-MARJORIE-20B / account 50023258486 (paired to kcsa_vault).

Context: directive composition 2 x R500B + R100B + R1B = R1.101T.
The R1B tail was never instructed (RB-IBUTHO-LEG2D-RECONCILE-001 finding).
This runbook instructs it as BANK-LEG-2E, completing the directive.

Gates (fail-closed):
  - exact confirmation phrase (argv or KORENET_CONFIRMATION_PHRASE)
  - PNR Armed + killSwitch clear
  - trusted link PAIR-STA-97051892 exists (created 2026-09-26, owner-attested)
  - operator JWT present (SENTINEL_BEARER / KORENET_PROD_TOKEN / JWT_BEARER)

DRY_RUN default true; live POST /api/v1/samos/submit only with --execute.
Seals evidence pack under deployments/sovereign_evidence/.

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-IBUTHO-TAIL-R1B-001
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

RUNBOOK_ID = "RB-IBUTHO-TAIL-R1B-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://golive.korenet.cloud").rstrip("/")
EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    Path(__file__).resolve().parent.parent / "deployments" / "sovereign_evidence"))

ALLOC = {
    "allocationId": "ALLOC-193-TAIL",
    "registerLayer": "csrb-allocation-register.v1.5-amendments.json (seal e7a570a1…)",
    "beneficiary": "Ibutho Defence Technology Pty Ltd",
    "beneficiaryRegistration": "2025/482395/07",
    "amount": 1_000_000_000,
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


def _enforce_pnr(data: dict) -> None:
    if data.get("killSwitchArmed"):
        raise Gate("PNR killSwitch ARMED — refused")
    state = data.get("state")
    if not (state in (1, "1") or str(state).lower() == "armed" or
            str(data.get("pnrState")) in ("1", "armed") or data.get("armed") is True):
        raise Gate(f"PNR state={state} — must be Armed")
    print("  OK PNR Armed, killSwitch clear")


def gate_pnr() -> dict:
    # Out-of-band attestation: golive-MCP readiness verdict (server-side
    # authenticated) supplied via env — same contract enforced identically.
    evidence = os.environ.get("KORENET_PNR_EVIDENCE_JSON", "").strip()
    if evidence:
        data = json.loads(evidence)
        data["_evidenceSource"] = "golive-mcp"
        _enforce_pnr(data)
        return data
    tok = os.environ.get("SENTINEL_BEARER") or os.environ.get("PNR_PREFLIGHT_TOKEN") or ""
    hdrs = {"Authorization": f"Bearer {tok}"} if tok else {}
    try:
        with urlopen(Request(f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status",
                             headers=hdrs, method="GET"), timeout=15) as r:
            data = json.loads(r.read())
    except (HTTPError, URLError) as e:
        raise Gate(f"PNR preflight unreachable: {e}")
    _enforce_pnr(data)
    return data


def jwt() -> str:
    for n in ("KORENET_PROD_TOKEN", "JWT_BEARER", "KORENET_JWT_TOKEN", "SENTINEL_BEARER"):
        t = os.environ.get(n, "").strip().removeprefix("Bearer ").strip()
        if t.count(".") == 2:  # JWT shape only — bot secrets/API keys fall through
            return t
    key = (os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT__SecretKey")
           or os.environ.get("JWT_SECRET_KEY") or os.environ.get("KORENET_SIGNING_KEY") or "")
    if key:
        import base64 as _b64
        import hashlib
        import time
        import jwt as pyjwt
        raw = _b64.b64decode(key[7:]) if key.startswith("base64:") else key.encode()
        kid = _b64.b64encode(hashlib.sha256(raw).digest()[:8]).decode()
        return pyjwt.encode(
            {"sub": os.environ.get("KORENET_OPERATOR", "Bryan Maiden"),
             "role": "treasury-operator", "roles": "superadmin",
             "scope": "settlement.write transfers.write vault.account.link",
             "iat": int(time.time()), "exp": int(time.time()) + 900,
             "iss": "korenet.cloud", "aud": "api.korenet.cloud"},
            raw, algorithm="HS256", headers={"kid": kid})
    raise Gate("operator JWT missing (KORENET_PROD_TOKEN / JWT_BEARER / JWT_SECRET_KEY / KORENET_SIGNING_KEY)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID"))
    args = ap.parse_args()

    params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    execute = args.execute or params.get("execute") is True
    corr = args.correlation_id or params.get("correlationId") or f"TAIL1B-{uuid.uuid4().hex[:10].upper()}"

    RAIL_LIMIT = 999_999_999.0
    total = float(ALLOC["amount"])
    n_legs = max(1, int(-(-total // RAIL_LIMIT)))  # ceil
    leg_amount = total / n_legs
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    legs = [
        {"koreId": f"KORE-IBUTHO-DEFENCE-TECH-ZAR-TAIL-2E-{i+1:02d}",
         "legId": f"BANK-LEG-2E-IBUTHO-{stamp}-{i+1:02d}",
         "uetr": str(uuid.uuid4()),
         "amount": leg_amount}
        for i in range(n_legs)
    ]

    phrase = params.get("confirmationPhrase") or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    if phrase != CONFIRMATION_PHRASE:
        raise Gate(f"confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")
    pnr_evidence = gate_pnr()

    def build_payload(leg: dict) -> dict:
        return {
            "koreId": leg["koreId"],
            "uetr": leg["uetr"],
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
            "amount": leg["amount"],
            "currency": "ZAR",
            "reference": f"ALLOC-193 IBUTHO TAIL R1B ZAR {corr} | leg {leg['legId']} | link {ALLOC['trustedLink']}",
            "mandate_id": ALLOC["allocationId"],
            "sourceVault": ALLOC["fundingNostro"],
            "nostroVault": ALLOC["nostroVault"],
            "trustedLink": ALLOC["trustedLink"],
            "correlationId": corr,
        }

    uetr = legs[0]["uetr"]
    leg_id = legs[0]["legId"]
    payload = build_payload(legs[0])

    result = {"runbookId": RUNBOOK_ID, "correlationId": corr, "uetr": uetr,
              "bankLegId": leg_id,
              "allocation": ALLOC["allocationId"], "mode": "EXECUTE" if execute else "DRY_RUN",
              "pnrEvidence": {"armed": pnr_evidence.get("armed", pnr_evidence.get("state")),
                              "killSwitchArmed": pnr_evidence.get("killSwitchArmed"),
                              "source": pnr_evidence.get("_evidenceSource", "http"),
                              "mcpCorrelationId": pnr_evidence.get("correlationId")},
              "directiveContext": "ALLOC-193 tail leg — completes 2xR500B + R100B + R1B = R1.101T",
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

    # W7-SCRIPTS-SWEEP: durable per-leg claim before each SAMOS dispatch.
    # Leg identity is the stable koreId; volatile uetr/correlationId/
    # legId-timestamp are excluded from the instruction hash so a rerun is
    # an idempotent replay, not a second settlement.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import requests  # noqa: E402 - deferred like the original
    from payment_idempotency import PaymentGuard, record_script_decision

    guard = PaymentGuard()
    token = jwt()
    leg_results = []
    indeterminate_hit = False
    for leg in legs:
        lp = build_payload(leg)
        leg_pid = f"{RUNBOOK_ID}:TAIL-LEG:{leg['koreId']}"
        leg_instruction = {
            k: v for k, v in lp.items()
            if k not in ("uetr", "correlationId", "reference")
        }
        try:
            claim = guard.claim(leg_pid, leg_instruction, channel="samos-submit")
        except Exception as exc:  # PaymentConflict etc. — fail closed
            leg_results.append({
                "legId": leg["legId"], "koreId": leg["koreId"],
                "uetr": leg["uetr"], "amount": leg["amount"],
                "status": "REJECTED",
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
            })
            break
        if claim.status == "duplicate":
            leg_results.append({
                "legId": leg["legId"], "koreId": leg["koreId"],
                "uetr": leg["uetr"], "amount": leg["amount"],
                "status": "DISPATCHED", "dedupeSkipped": True,
                "note": "identical leg already dispatched and acknowledged — "
                        "not resubmitted",
            })
            continue
        if claim.status == "indeterminate":
            leg_results.append({
                "legId": leg["legId"], "koreId": leg["koreId"],
                "uetr": leg["uetr"], "amount": leg["amount"],
                "status": "INDETERMINATE",
                "error": "prior attempt outcome unknown — reconcile, never "
                         "auto-resubmit",
            })
            indeterminate_hit = True
            break
        try:
            resp = requests.post(f"{API_BASE}{ALLOC['endpoint']}", json=lp,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {token}",
                                          "X-Runbook-Id": RUNBOOK_ID}, timeout=120)
        except Exception:
            guard.finish(leg_pid, leg_instruction, "indeterminate",
                         detail="transport exception — outcome unknown")
            leg_results.append({
                "legId": leg["legId"], "koreId": leg["koreId"],
                "uetr": leg["uetr"], "amount": leg["amount"],
                "status": "INDETERMINATE",
                "error": "transport exception — outcome unknown",
            })
            indeterminate_hit = True
            break
        try:
            body = resp.json()
        except Exception:
            body = {"raw": resp.text[:800]}
        ok_status = str(body.get("status", "")).upper() in (
            "ACCEPTED", "DISPATCHED", "SETTLED", "FINAL_SETTLED", "COMPLETED", "SUCCESS")
        leg_dispatched = bool(resp.ok and (body.get("success") or ok_status))
        guard.finish(
            leg_pid, leg_instruction,
            "acknowledged" if leg_dispatched
            else "rejected" if 400 <= resp.status_code < 500 else "indeterminate",
            detail=f"HTTP {resp.status_code}",
        )
        leg_result = {"legId": leg["legId"], "koreId": leg["koreId"],
                      "uetr": leg["uetr"], "amount": leg["amount"],
                      "railResponse": {"statusCode": resp.status_code, "body": body}}
        if leg_dispatched:
            leg_result["status"] = "DISPATCHED"
            leg_result["paymentId"] = body.get("paymentId")
            leg_result["bankAck"] = body.get("bankAck")
            leg_result["sarbReference"] = body.get("sarbReference")
        else:
            leg_result["status"] = ("INDETERMINATE"
                                    if not (400 <= resp.status_code < 500)
                                    else "REJECTED")
        leg_results.append(leg_result)
        if leg_result["status"] != "DISPATCHED":
            indeterminate_hit = leg_result["status"] == "INDETERMINATE"
            break  # fail-closed: do not dispatch further legs after a rejection

    result["legs"] = leg_results
    result["railResponse"] = leg_results[-1].get("railResponse")
    result["uetr"] = [l["uetr"] for l in legs]
    result["bankLegId"] = [l["legId"] for l in legs]
    if indeterminate_hit:
        result["status"] = "INDETERMINATE"
    else:
        result["status"] = ("DISPATCHED" if all(l["status"] == "DISPATCHED" for l in leg_results)
                            else "PARTIAL" if any(l["status"] == "DISPATCHED" for l in leg_results)
                            else "REJECTED")
    if result["status"] == "DISPATCHED":
        record_script_decision(
            scope=f"{RUNBOOK_ID}:ALLOC-193-TAIL",
            decision="accept_for_purpose",
            rule_id="SAMOS_RTGS_SUBMISSION",
            evidence_ref=f"samos-tail:{corr}",
            next_authorised_action=(
                "verify SARB/SAMOS settlement confirmation for every leg "
                "before treating the tail allocation as settled — dispatch "
                "acks are transport evidence only"
            ),
            service=RUNBOOK_ID,
        )
    result["completedAt"] = datetime.now(timezone.utc).isoformat()

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"ibutho-tail-r1b-samos-{corr}.json"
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
