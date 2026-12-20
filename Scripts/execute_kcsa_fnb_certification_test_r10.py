#!/usr/bin/env python3
"""KCSA Master Vault -> Kore Collective (FNB) R10 rail certification tests.

Runbook: RB-KCSA-FNB-CERT-TEST-R10-20260926
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-KCSA-FNB-CERT-TEST-R10-20260926

Three legs, R10.00 ZAR each, sequenced AFTER disbursements
(RB-CSRB-DISBURSEMENT-001) and vault pairing init
(CSRB-CURRENCY-VAULT-PAIRING-001):
  1. PayShap instant proxy payment to 0607430003
  2. PASA credit to Kore Collective (Pty) Ltd, FNB
  3. SAMOS settlement to Kore Collective (Pty) Ltd, FNB

Default mode is dry-run. Use --execute with the exact confirmation phrase.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

RUNBOOK_ID = "RB-KCSA-FNB-CERT-TEST-R10-20260926"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

AMOUNT_ZAR = 10.00
CURRENCY = "ZAR"
SOURCE_VAULT = "KCSA-MASTER-VAULT"
BENEFICIARY_NAME = "Kore Collective (Pty) Ltd"
BENEFICIARY_BANK = "FNB"
BENEFICIARY_BIC = "FIRNZAJJ"
BENEFICIARY_ACCOUNT = "62792142095"
PAYSHAP_PROXY = "0607430003"
PAYSHAP_MAX_ZAR = 50_000.00

LEGS = [
    {"legId": "PAYSHAP-R10", "rail": "PayShap", "endpoint": "/api/v1/payshap/submit"},
    {"legId": "PASA-R10", "rail": "PASA", "endpoint": "/api/v1/pasa/submit"},
    {"legId": "SAMOS-R10", "rail": "SAMOS", "endpoint": "/api/v1/samos/submit"},
]

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "kcsa_fnb_cert_test_r10"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")

# W6-PY-EXEC: durable per-leg dispatch identity — stable across runs (the
# certification payment's business identity), never keyed on per-run UUIDs.
_LEG_INSTRUCTION_BASE = {
    "script": "execute_kcsa_fnb_certification_test_r10",
    "runbook": RUNBOOK_ID,
    "amount": AMOUNT_ZAR,
    "currency": CURRENCY,
    "sourceVault": SOURCE_VAULT,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryBank": BENEFICIARY_BANK,
    "beneficiaryAccount": BENEFICIARY_ACCOUNT,
    "payshapProxy": PAYSHAP_PROXY,
    "retryAttempt": os.environ.get("RETRY_ATTEMPT", "1"),
}

from payment_idempotency import DuplicateSubmission  # noqa: E402
from payment_idempotency import (
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
    record_script_decision,
)


class RunbookGateError(RuntimeError):
    pass


def _confirmation_ok(phrase: Optional[str]) -> bool:
    return bool(phrase and phrase.strip() == CONFIRMATION_PHRASE)


def gate_pnr_preflight() -> None:
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        print("  ! PNR preflight skipped (PNR_PREFLIGHT_DISABLED=true)")
        return
    if not PNR_PREFLIGHT_URL:
        raise RunbookGateError("PNR_PREFLIGHT_URL not configured - fail-CLOSED")
    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get(
        "SENTINEL_BEARER", ""
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = Request(
            f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status",
            headers=headers,
            method="GET",
        )
        with urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        if data.get("killSwitchArmed"):
            raise RunbookGateError("PNR killSwitch is ARMED - execution blocked")
        state = data.get("state")
        if not (state is True or state == 1 or str(state).lower() == "armed"):
            raise RunbookGateError(f"PNR state={state!r} - must be Armed")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc
    print("  OK PNR preflight: Armed, killSwitch=false")


def _jwt_token() -> Optional[str]:
    for name in (
        "SENTINEL_BEARER",
        "KORENET_PROD_TOKEN",
        "KORENET_JWT_TOKEN",
        "JWT_BEARER",
    ):
        raw = os.environ.get(name, "").strip()
        if raw:
            return raw.removeprefix("Bearer ").strip()
    if os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET"):
        try:
            from generate_superadmin_jwt_token import generate_superadmin_jwt_token

            return generate_superadmin_jwt_token()
        except Exception:
            return None
    return None


def _http_json(
    method: str,
    path: str,
    body: Dict[str, Any],
    token: str,
    idem: Optional[tuple] = None,
) -> Dict[str, Any]:
    import requests

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-Runbook-Id": RUNBOOK_ID,
    }
    url = f"{API_BASE}{path}"
    try:
        if method == "POST" and idem is not None:
            # Durable (payment_id, instruction) claim before dispatch.
            resp = payment_post(
                url,
                payment_id=idem[0],
                instruction=idem[1],
                json=body,
                headers=headers,
                timeout=60,
            )
        else:
            resp = requests.request(method, url, headers=headers, json=body, timeout=60)
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as exc:
        return {
            "status_code": None,
            "ok": False,
            "body": {"error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"},
        }
    try:
        payload = resp.json()
    except Exception:
        payload = {"raw": resp.text[:500]}
    return {"status_code": resp.status_code, "ok": resp.ok, "body": payload}


def build_leg_payload(
    *, leg: Dict[str, str], correlation_id: str, kore_id: str, uetr: str, reference: str
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": AMOUNT_ZAR,
        "currency": CURRENCY,
        "sourceVault": SOURCE_VAULT,
        "senderBic": BENEFICIARY_BIC,
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "swiftBic": BENEFICIARY_BIC,
            "bank": BENEFICIARY_BANK,
            "account": BENEFICIARY_ACCOUNT,
        },
        "rail": leg["rail"],
        "reference": reference,
        "certificationTest": True,
        "correlationId": correlation_id,
    }
    if leg["rail"] == "PayShap":
        payload["beneficiary"]["proxy"] = PAYSHAP_PROXY
        payload["beneficiary"]["proxyType"] = "MOBILE"
        payload["proxyId"] = PAYSHAP_PROXY
        payload["proxyType"] = "MOBILE"
    return payload


def write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = EVIDENCE_DIR / f"{name}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def parse_parameters(raw: str) -> Dict[str, Any]:
    if not raw.strip():
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise RunbookGateError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument(
        "--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID")
    )
    parser.add_argument(
        "--confirmation-phrase", default=os.environ.get("KORENET_CONFIRMATION_PHRASE")
    )
    parser.add_argument("--execute", action="store_true", help="Live rail submissions")
    args = parser.parse_args()

    params = parse_parameters(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    dry_run = not args.execute and params.get("execute") is not True
    if params.get("dryRun") is True:
        dry_run = True

    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"KCSA-FNB-CERT-{uuid.uuid4().hex[:12].upper()}"
    )
    kore_id = str(
        params.get("koreId") or f"KORE-CERT-R10-{uuid.uuid4().hex[:10].upper()}"
    )
    uetr = str(params.get("uetr") or str(uuid.uuid4()))
    reference = str(params.get("reference") or f"KCSA-FNB-CERT-R10-{correlation_id}")

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")
    print(
        "sequencing: runs AFTER RB-CSRB-DISBURSEMENT-001 + CSRB-CURRENCY-VAULT-PAIRING-001"
    )

    if not _confirmation_ok(args.confirmation_phrase):
        raise RunbookGateError(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")

    gate_pnr_preflight()

    if AMOUNT_ZAR > PAYSHAP_MAX_ZAR:
        raise RunbookGateError(f"R{AMOUNT_ZAR} exceeds PayShap limit")
    print(f"  OK amount R{AMOUNT_ZAR:,.2f} within PayShap limit")

    legs = [
        build_leg_payload(
            leg=leg,
            correlation_id=correlation_id,
            kore_id=f"{kore_id}-{leg['legId']}",
            uetr=uetr,
            reference=f"{reference}-{leg['legId']}",
        )
        for leg in LEGS
    ]
    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": dry_run,
        "sourceVault": SOURCE_VAULT,
        "beneficiary": BENEFICIARY_NAME,
        "legs": legs,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    plan_path = write_evidence("cert_test_plan", plan)
    print(f"  plan: {plan_path}")

    if dry_run:
        print("DRY-RUN complete - no rail submissions sent")
        return 0

    token = _jwt_token()
    if not token:
        raise RunbookGateError("No JWT/SENTINEL bearer available for api.korenet.cloud")

    failures = []
    idempotency_blocked = []
    for leg, payload in zip(LEGS, legs):
        result = _http_json(
            "POST",
            leg["endpoint"],
            payload,
            token,
            idem=(
                f"kcsa-fnb-cert-r10:{leg['legId']}:a{os.environ.get('RETRY_ATTEMPT', '1')}",
                {**_LEG_INSTRUCTION_BASE, "leg": leg["legId"], "rail": leg["rail"]},
            ),
        )
        if isinstance(result["body"], dict) and str(
            result["body"].get("error", "")
        ).startswith("IDEMPOTENCY_GUARD"):
            idempotency_blocked.append(leg["legId"])
        receipt = {
            "runbookId": RUNBOOK_ID,
            "legId": leg["legId"],
            "correlationId": correlation_id,
            "httpStatus": result["status_code"],
            "response": result["body"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        receipt_path = write_evidence(
            f"{leg['rail'].lower()}_submission_receipt", receipt
        )
        print(f"  {leg['legId']}: HTTP {result['status_code']} -> {receipt_path}")
        if not result["ok"]:
            failures.append((leg["legId"], result["status_code"], result["body"]))

    # W6-PY-EXEC: durable internal outcome decision — transport-level leg
    # submissions only; never settlement or beneficiary-credit evidence.
    record_script_decision(
        scope=f"{RUNBOOK_ID}:{correlation_id}",
        decision=(
            "fail_closed" if (failures or idempotency_blocked) else "accept_for_purpose"
        ),
        rule_id="kcsa_fnb_cert_test_r10.execute",
        evidence_ref=uetr if not (failures or idempotency_blocked) else "",
        next_authorised_action=(
            "rail submissions acknowledged at transport level only; verify "
            "settlement/credit evidence independently"
            if not (failures or idempotency_blocked)
            else "do not resubmit; reconcile original dispatches and "
            "remediate failed/blocked legs"
        ),
        service="execute_kcsa_fnb_cert_test_r10",
    )

    if failures or idempotency_blocked:
        raise RunbookGateError(
            "Certification test legs failed: "
            + json.dumps([{"leg": f[0], "http": f[1]} for f in failures])
            + (
                f" idempotency_blocked={idempotency_blocked}"
                if idempotency_blocked
                else ""
            )
        )
    print("EXECUTE complete - all 3 rails submitted")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookGateError as exc:
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
