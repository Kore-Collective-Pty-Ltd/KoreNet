#!/usr/bin/env python3
"""FNB Treasury ? Capitec PayShap R500 ZAR T+0 (fail-gated runbook).

Runbook: RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616

Beneficiary: ASINDILE SPUNGU
Proxy: 0810584920@CAPITEC
Amount: R500.00 ZAR
Rail: PayShap (BankservAfrica instant, limit R50,000)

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

RUNBOOK_ID = "RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
CORRELATION_ALIASES = ("SOV-FNB-CAPITEC-PAYSHAP-500ZAR-OMEGA777-20260616",)

AMOUNT_ZAR = 500.00
CURRENCY = "ZAR"
RAIL = "PayShap"
BENEFICIARY_NAME = "ASINDILE SPUNGU"
BENEFICIARY_HANDLE = "0810584920@CAPITEC"
BENEFICIARY_BANK = "Capitec"
SOURCE_BANK = "FNB"
SOURCE_BIC = "FIRNZAJJ"
BENEFICIARY_BIC = "CABLZAJJ"
PAYSHAP_MAX_ZAR = 50_000.00

# Durable idempotency identity — stable across runs (business identity of the
# PayShap payment), never keyed on per-run correlation/kore ids.
_PAYSHAP_PAYMENT_ID = "fnb-capitec-payshap-500-asindile-spungu"
_PAYSHAP_INSTRUCTION = {
    "amount": AMOUNT_ZAR,
    "currency": CURRENCY,
    "rail": RAIL,
    "beneficiaryName": BENEFICIARY_NAME,
    "beneficiaryHandle": BENEFICIARY_HANDLE,
    "beneficiaryBic": BENEFICIARY_BIC,
    "sourceBank": SOURCE_BANK,
}

EVIDENCE_DIR = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_capitec_payshap_500zar_t0"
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
    if method == "POST" and path == "/api/v1/payshap/submit":
        try:
            resp = payment_post(
                url,
                payment_id=_PAYSHAP_PAYMENT_ID,
                instruction=_PAYSHAP_INSTRUCTION,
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
    beneficiary_handle: str,
    reference: str,
) -> Dict[str, Any]:
    return {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": amount,
        "currency": CURRENCY,
        "senderBic": SOURCE_BIC,
        "beneficiaryBic": BENEFICIARY_BIC,
        "beneficiary": {
            "name": beneficiary_name,
            "swiftBic": BENEFICIARY_BIC,
            "proxy": beneficiary_handle,
            "proxyType": "MOBILE",
        },
        "rail": RAIL,
        "reference": reference,
        "proxyId": beneficiary_handle,
        "proxyType": "MOBILE",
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
    parser.add_argument("--execute", action="store_true", help="Live PayShap submission")
    args = parser.parse_args()

    params = parse_parameters(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    dry_run = not args.execute and params.get("execute") is not True
    if params.get("dryRun") is True:
        dry_run = True

    correlation_id = (
        args.correlation_id
        or params.get("correlationId")
        or f"SOV-FNB-CAPITEC-PAYSHAP-500-{uuid.uuid4().hex[:12].upper()}"
    )
    amount = float(params.get("amount", AMOUNT_ZAR))
    beneficiary_name = str(params.get("beneficiaryName", BENEFICIARY_NAME))
    beneficiary_handle = str(params.get("beneficiaryHandle", BENEFICIARY_HANDLE))
    kore_id = str(params.get("koreId") or f"KORE-PAYSHAP-500-{uuid.uuid4().hex[:10].upper()}")
    uetr = str(params.get("uetr") or str(uuid.uuid4()))
    reference = str(params.get("reference") or f"FNB-CAPITEC-PAYSHAP-500-{correlation_id}")

    print(f"RUNBOOK {RUNBOOK_ID}")
    print(f"correlationId={correlation_id}")
    print(f"mode={'DRY-RUN' if dry_run else 'EXECUTE'}")

    if not _confirmation_ok(args.confirmation_phrase):
        raise RunbookGateError(
            f"Confirmation phrase required: {CONFIRMATION_PHRASE}"
        )
    print("  OK confirmation phrase")

    gate_pnr_preflight()

    if amount <= 0 or amount > PAYSHAP_MAX_ZAR:
        raise RunbookGateError(
            f"PayShap amount must be > 0 and <= R{PAYSHAP_MAX_ZAR:,.0f}; got R{amount:,.2f}"
        )
    print(f"  OK amount R{amount:,.2f} within PayShap limit")

    submission = build_submission_payload(
        correlation_id=correlation_id,
        kore_id=kore_id,
        uetr=uetr,
        amount=amount,
        beneficiary_name=beneficiary_name,
        beneficiary_handle=beneficiary_handle,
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
        "beneficiaryName": beneficiary_name,
        "beneficiaryHandle": beneficiary_handle,
        "beneficiaryBank": BENEFICIARY_BANK,
        "submission": submission,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    plan_path = write_evidence("runbook_plan", plan)
    print(f"  plan: {plan_path}")

    if dry_run:
        print("DRY-RUN complete - no PayShap submission sent")
        return 0

    token = _jwt_token()
    if not token:
        raise RunbookGateError("No JWT/SENTINEL bearer available for api.korenet.cloud")

    result = _http_json("POST", "/api/v1/payshap/submit", submission, token)
    receipt = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "httpStatus": result["status_code"],
        "response": result["body"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    receipt_path = write_evidence("payshap_submission_receipt", receipt)
    print(f"  receipt: {receipt_path}")

    if not result["ok"]:
        raise RunbookGateError(
            f"PayShap submit failed HTTP {result['status_code']}: "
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
