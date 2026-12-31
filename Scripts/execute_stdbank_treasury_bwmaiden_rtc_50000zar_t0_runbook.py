#!/usr/bin/env python3
"""Standard Bank Treasury -> BW Maiden RTC R50,000 ZAR T+0 (fail-gated runbook).

Runbook: RB-STDBANK-TREASURY-BWMAIDEN-RTC-ZAR50000-001
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-STDBANK-TREASURY-BWMAIDEN-RTC-ZAR50000-001

Source: Kore Collective Treasury Account - Standard Bank ZAR (TREASURY-STB-ZAR-001)
Beneficiary: BRYAN WAYNE MAIDEN
Account: 10277185279 @ Standard Bank (branch 051001)
Amount: R50,000.00 ZAR
Rail: RTC (Real-Time Clearing, PASA instant, limit R5,000,000)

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

RUNBOOK_ID = "RB-STDBANK-TREASURY-BWMAIDEN-RTC-ZAR50000-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CORRELATION_ALIASES = ("SOV-STDBANK-TREASURY-BWMAIDEN-RTC-50000-OMEGA777",)

AMOUNT_ZAR = 50_000.00
CURRENCY = "ZAR"
RAIL = "RTC"
BENEFICIARY_NAME = "BRYAN WAYNE MAIDEN"
BENEFICIARY_ACCOUNT = "10277185279"
BENEFICIARY_BANK = "Standard Bank"
BENEFICIARY_BRANCH = "051001"
SOURCE_BANK = "Standard Bank"
SOURCE_BIC = "SBZAZAJJ"
SOURCE_ACCOUNT = "TREASURY-STB-ZAR-001"
SOURCE_NAME = "Kore Collective Treasury Account - Standard Bank ZAR"
BENEFICIARY_BIC = "SBZAZAJJ"
RTC_MAX_ZAR = 5_000_000.00

# Durable idempotency identity — stable across runs (business identity of the
# RTC payment), never keyed on per-run correlation/kore ids.
_RTC_PAYMENT_ID = "stdbank-treasury-bwmaiden-rtc-50000-bryan-wayne-maiden"
_RTC_INSTRUCTION = {
    "amount": AMOUNT_ZAR,
    "currency": CURRENCY,
    "rail": RAIL,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryAccount": BENEFICIARY_ACCOUNT,
    "beneficiaryBic": BENEFICIARY_BIC,
    "sourceBank": SOURCE_BANK,
    "sourceAccount": SOURCE_ACCOUNT,
}

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "stdbank_treasury_bwmaiden_rtc_50000zar_t0"
)

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
API_BASE = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")

from payment_idempotency import (  # noqa: E402
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
)


class RunbookGateError(RuntimeError):
    pass


def _accepted_confirmations() -> tuple[str, ...]:
    phrases = [CONFIRMATION_PHRASE]
    phrases.extend(f"CONFIRM RUNBOOK EXECUTION: {alias}" for alias in CORRELATION_ALIASES)
    return tuple(phrases)


def _confirmation_ok(phrase: Optional[str]) -> bool:
    return bool(phrase and phrase.strip() in _accepted_confirmations())


def gate_pnr_preflight() -> None:
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        print("  ! PNR preflight skipped (PNR_PREFLIGHT_DISABLED=true)")
        return
    if not PNR_PREFLIGHT_URL:
        raise RunbookGateError("PNR_PREFLIGHT_URL not configured - fail-CLOSED")

    headers: Dict[str, str] = {}
    token = os.environ.get("PNR_PREFLIGHT_TOKEN", "") or os.environ.get("SENTINEL_BEARER", "")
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
        armed = state is True or state == 1 or str(state).lower() == "armed"
        if not armed:
            raise RunbookGateError(f"PNR state={state!r} - must be Armed")
    except HTTPError as exc:
        raise RunbookGateError(f"PNR preflight HTTP {exc.code}") from exc
    except URLError as exc:
        raise RunbookGateError(f"PNR preflight unreachable: {exc}") from exc

    print("  OK PNR preflight: Armed, killSwitch=false")


def _jwt_token() -> Optional[str]:
    for name in ("SENTINEL_BEARER", "KORENET_PROD_TOKEN", "KORENET_JWT_TOKEN", "JWT_BEARER"):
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


def _http_json(method: str, path: str, body: Optional[Dict[str, Any]], token: str) -> Dict[str, Any]:
    import requests

    url = f"{API_BASE}{path}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-Runbook-Id": RUNBOOK_ID,
    }
    if method == "POST" and path == "/api/v1/rtc/submit":
        try:
            resp = payment_post(
                url,
                payment_id=_RTC_PAYMENT_ID,
                instruction=_RTC_INSTRUCTION,
                json=body,
                headers=headers,
                timeout=60,
            )
        except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as exc:
            raise RunbookGateError(
                f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
            ) from exc
    else:
        resp = requests.request(method, url, headers=headers, json=body, timeout=60)
    try:
        payload = resp.json()
    except Exception:
        payload = {"raw": resp.text[:500]}
    return {"status_code": resp.status_code, "ok": resp.ok, "body": payload}


def build_submission_payload(
    *,
    correlation_id: str,
    kore_id: str,
    uetr: str,
    amount: float,
    beneficiary_name: str,
    beneficiary_account: str,
    reference: str,
) -> Dict[str, Any]:
    return {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": amount,
        "currency": CURRENCY,
        "senderBic": SOURCE_BIC,
        "senderAccount": SOURCE_ACCOUNT,
        "senderName": SOURCE_NAME,
        "beneficiaryBic": BENEFICIARY_BIC,
        "beneficiary": {
            "name": beneficiary_name,
            "accountNumber": beneficiary_account,
            "swiftBic": BENEFICIARY_BIC,
            "branchCode": BENEFICIARY_BRANCH,
            "bankName": BENEFICIARY_BANK,
        },
        "rail": RAIL,
        "reference": reference,
        "correlationId": correlation_id,
    }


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
    parser.add_argument("--correlation-id", default=os.environ.get("KORENET_CORRELATION_ID"))
    parser.add_argument(
        "--confirmation-phrase",
        default=os.environ.get("KORENET_CONFIRMATION_PHRASE"),
    )
    parser.add_argument("--execute", action="store_true", help="Live RTC submission")
    args = parser.parse_args()

    params = parse_parameters(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    dry_run = not args.execute and params.get("execute") is not True
    if params.get("dryRun") is True:
        dry_run = True

    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"SOV-STDBANK-BWMAIDEN-RTC-50000-{uuid.uuid4().hex[:12].upper()}"
    )
    amount = float(params.get("amount", AMOUNT_ZAR))
    beneficiary_name = str(params.get("beneficiaryName", BENEFICIARY_NAME))
    beneficiary_account = str(params.get("beneficiaryAccount", BENEFICIARY_ACCOUNT))
    kore_id = str(params.get("koreId") or f"KORE-RTC-50000-{uuid.uuid4().hex[:10].upper()}")
    uetr = str(params.get("uetr") or str(uuid.uuid4()))
    reference = str(params.get("reference") or f"STDBANK-TREASURY-RTC-50000-{correlation_id}")

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")

    if not _confirmation_ok(args.confirmation_phrase):
        raise RunbookGateError(
            f"Confirmation phrase required: {CONFIRMATION_PHRASE}"
        )
    print("  OK confirmation phrase")

    gate_pnr_preflight()

    if amount <= 0 or amount > RTC_MAX_ZAR:
        raise RunbookGateError(
            f"RTC amount must be > 0 and <= R{RTC_MAX_ZAR:,.0f}; got R{amount:,.2f}"
        )
    print(f"  OK amount R{amount:,.2f} within RTC limit")

    submission = build_submission_payload(
        correlation_id=correlation_id,
        kore_id=kore_id,
        uetr=uetr,
        amount=amount,
        beneficiary_name=beneficiary_name,
        beneficiary_account=beneficiary_account,
        reference=reference,
    )

    plan = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dryRun": dry_run,
        "rail": RAIL,
        "amount": amount,
        "currency": CURRENCY,
        "sourceBank": SOURCE_BANK,
        "sourceAccount": SOURCE_ACCOUNT,
        "beneficiaryName": beneficiary_name,
        "beneficiaryAccount": beneficiary_account,
        "beneficiaryBank": BENEFICIARY_BANK,
        "submission": submission,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    plan_path = write_evidence("runbook_plan", plan)
    print(f"  plan: {plan_path}")

    if dry_run:
        print("DRY-RUN complete - no RTC submission sent")
        return 0

    token = _jwt_token()
    if not token:
        raise RunbookGateError("No JWT/SENTINEL bearer available for api.korenet.cloud")

    result = _http_json("POST", "/api/v1/rtc/submit", submission, token)
    receipt = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "httpStatus": result["status_code"],
        "response": result["body"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    receipt_path = write_evidence("rtc_submission_receipt", receipt)
    print(f"  receipt: {receipt_path}")

    if not result["ok"]:
        raise RunbookGateError(
            f"RTC submit failed HTTP {result['status_code']}: "
            f"{json.dumps(result['body'])[:400]}"
        )

    print("EXECUTE complete")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookGateError as exc:
        print(f"FAIL-GATE: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
