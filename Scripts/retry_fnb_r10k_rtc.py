#!/usr/bin/env python3
"""Retry FNB domestic RTC for existing R10k BW Maiden treasury txn."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402
from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # noqa: E402

KORE_ID = "KORE-FNB-10K-A0EAD0FBFF"
UETR = "2e95ab24-459c-4914-b281-b3f828af3b89"
CORR = os.getenv("CORRELATION_ID", "SOV-FNB-BW-10K-RTC-RETRY-20260526")
SOURCE = "62792142095"
DEST = "63143136273"
AMOUNT = 10000.0
REFERENCE = "KC-FNB-BW-MAIDEN-10K-PASA-T0"
BENEFICIARY_NAME = "BW Maiden"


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
        "instructionId": UETR,
        "senderAccount": SOURCE,
        "beneficiaryAccount": DEST,
        "beneficiaryName": BENEFICIARY_NAME,
        "amount": AMOUNT,
        "currency": "ZAR",
        "reference": REFERENCE,
        "uetr": UETR,
        "koreId": KORE_ID,
        "correlationId": CORR,
    }
    token = _token()
    url = f"{api}/api/v1/fnb/payments/rtc"
    print(f"POST {url}", file=sys.stderr)
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=120,
    )
    print(resp.status_code, resp.text)
    out_dir = REPO / "deployments/sovereign_evidence/fnb_treasury_bw_maiden_10k_pasa"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{CORR}-rtc-retry.json"
    out_path.write_text(
        json.dumps(
            {
                "correlationId": CORR,
                "url": url,
                "status": resp.status_code,
                "body": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out_path}", file=sys.stderr)
    return 0 if resp.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
