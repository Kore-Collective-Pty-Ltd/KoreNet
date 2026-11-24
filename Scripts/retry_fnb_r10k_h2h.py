#!/usr/bin/env python3
"""Retry FNB H2H (ISO20022 initiate) for existing R10k BW Maiden treasury txn."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    load_dotenv,
    post_json_headers_and_data,
    try_load_production_lick_key,
)
from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # noqa: E402

KORE_ID = "KORE-FNB-10K-A0EAD0FBFF"
UETR = "2e95ab24-459c-4914-b281-b3f828af3b89"
CORR = os.getenv("CORRELATION_ID", "SOV-FNB-BW-10K-H2H-RETRY-20260526")
SOURCE = "62792142095"
DEST = "63143136273"
AMOUNT = 10000.0


def _cluster_jwt_secret() -> str | None:
    import base64
    import subprocess

    try:
        raw = subprocess.check_output(
            [
                "kubectl",
                "get",
                "secret",
                "korenet-secrets",
                "-n",
                "korenet",
                "-o",
                "jsonpath={.data.JWT__SecretKey}",
            ],
            text=True,
            timeout=30,
        ).strip()
        if raw:
            return base64.b64decode(raw).decode("utf-8")
    except Exception:
        pass
    return None


def _token() -> str:
    cluster_secret = _cluster_jwt_secret()
    if cluster_secret:
        os.environ["KORENET_JWT_SECRET"] = cluster_secret
        os.environ["JWT_SECRET"] = cluster_secret
        return generate_superadmin_jwt_token()
    return (
        os.getenv("KORENET_PROD_TOKEN")
        or os.getenv("KORENET_JWT_TOKEN")
        or os.getenv("JWT_BEARER")
        or generate_superadmin_jwt_token()
    )


def main() -> int:
    load_dotenv(REPO)
    try_load_production_lick_key(REPO)
    api = (os.getenv("KORENET_API_BASE") or "http://127.0.0.1:28083").rstrip("/")
    payload = {
        "uetr": UETR,
        "koreId": KORE_ID,
        "runbookId": "RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0",
        "transactionId": KORE_ID,
        "correlationId": CORR,
        "idempotencyKey": f"{KORE_ID}-{UETR}",
        "orderingAccountId": f"SOV-FIRNZAJJ-{SOURCE}",
        "senderAccount": SOURCE,
        "beneficiaryAccount": DEST,
        "beneficiaryName": "BW Maiden",
        "beneficiaryBic": "FIRNZAJJ",
        "amount": AMOUNT,
        "currency": "ZAR",
    }
    base_headers = {
        "Authorization": f"Bearer {_token()}",
        "X-Correlation-Id": CORR,
        "X-Runbook-Id": "RB-FNB-BW-TREASURY-10K-ZAR-PASA-T0",
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
    }
    headers, raw = post_json_headers_and_data(base_headers, payload)
    verify = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() not in ("0", "false", "no")

    # W7-SCRIPTS-SWEEP: durable claim before dispatch — a rerun of this retry
    # must not double-submit the H2H/ISO20022 initiation.
    from payment_idempotency import PaymentGuard, record_script_decision

    guard = PaymentGuard()
    payment_id = f"FNB-R10K-H2H-RETRY:{KORE_ID}:{UETR}"
    instruction = {
        "url": f"{api}/api/v1/fnb/iso20022/initiate",
        "payload": {k: v for k, v in payload.items()
                    if k not in ("correlationId", "timestamp")},
    }
    claim = guard.claim(payment_id, instruction, channel="fnb-iso20022-initiate")
    if claim.status == "duplicate":
        print("dedupe skip: identical H2H instruction already acknowledged", file=sys.stderr)
        return 0
    if claim.status == "indeterminate":
        print("IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt outcome "
              "unknown — reconcile, never auto-resubmit", file=sys.stderr)
        return 2
    try:
        r = requests.post(
            f"{api}/api/v1/fnb/iso20022/initiate",
            headers=headers,
            data=raw,
            timeout=120,
            verify=verify,
        )
    except Exception:
        guard.finish(payment_id, instruction, "indeterminate",
                     detail="transport exception — outcome unknown")
        raise
    guard.finish(
        payment_id, instruction,
        "acknowledged" if r.ok
        else "rejected" if 400 <= r.status_code < 500 else "indeterminate",
        detail=f"HTTP {r.status_code}",
    )
    if r.ok:
        record_script_decision(
            scope=f"fnb-h2h-retry:{KORE_ID}",
            decision="accept_for_purpose",
            rule_id="FNB_H2H_RETRY_SUBMISSION",
            evidence_ref=f"h2h-retry:{CORR}",
            next_authorised_action=(
                "verify bank-side ISO20022 initiation acknowledgement/"
                "settlement evidence before treating the payment as dispatched"
            ),
            service="retry_fnb_r10k_h2h",
        )
    try:
        body: object = r.json()
    except Exception:
        body = r.text[:2000]
    out = {
        "correlationId": CORR,
        "koreId": KORE_ID,
        "uetr": UETR,
        "httpStatus": r.status_code,
        "ok": r.ok,
        "body": body,
    }
    evidence = REPO / "deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa"
    evidence.mkdir(parents=True, exist_ok=True)
    path = evidence / f"{CORR}-h2h-retry.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    print(f"evidence: {path}")
    return 0 if r.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
