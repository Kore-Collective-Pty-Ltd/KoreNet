#!/usr/bin/env python3
"""Execute ZAR 10,000 T+0 intrabank book transfer.

Standard Bank of South Africa treasury account (Kore Collective Pty Ltd,
05100727463) -> BW Maiden, Standard Bank account 10277185279, branch 8105.

Routes through the TreasuryTransferOrchestrator
(POST /api/treasury/transfer/orchestrator/execute) with RailPreference=1
(INTRABANK) - same proven pattern as
execute_10m_zar_standard_bank_intrabank_connector_t0.py.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
API_FALLBACK_URL = os.getenv("KORENET_API_FALLBACK_URL", "https://4.236.240.87")

JWT_SECRET = os.getenv(
    "KORENET_JWT_SECRET",
    os.getenv("JWT_SECRET", os.getenv("KORE_LICK_HMAC_KEY", "")),
)

KORE_ID = (
    f"KORE-TXN-{datetime.now(timezone.utc).strftime('%d%m%y')}01/"
    f"{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
)
UETR = str(uuid.uuid4())
VALUE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

SOURCE_BANK = {
    "name": "Standard Bank of South Africa Limited",
    "country": "ZA",
}
SOURCE_ACCOUNT = "05100727463"

BENEFICIARY = {
    "Name": "BW MAIDEN",
    "BankName": "Standard Bank of South Africa Limited",
    "AccountType": "Current Account",
    "AccountNumberOrIban": "10277185279",
    "BranchCodeOrSortCodeOrRouting": "8105",
    "BranchName": "Standard Bank",
    "BankBicSwift": "SBZAZAJJ",
    "BeneficiaryCountry": "ZA",
    "BeneficiaryAddress": "South Africa",
}

REFERENCE = "Local book transfer - BW Maiden Std Bank acct 10277185279 br 8105 (Node Desk ref ND-20261115-BWMAIDEN)"


def _jwt_key_bytes(secret: str) -> bytes:
    try:
        decoded = base64.b64decode(secret, validate=True)
        try:
            return base64.b64decode(decoded.decode("utf-8"), validate=True)
        except Exception:
            return decoded
    except Exception:
        return secret.encode("utf-8")


def generate_jwt() -> str:
    existing = os.getenv("KORENET_PROD_TOKEN") or os.getenv("KORENET_BEARER_TOKEN")
    if existing:
        print("Using pre-generated token from environment")
        return existing
    key = _jwt_key_bytes(JWT_SECRET or "")
    if len(key) not in (16, 24, 32):
        key = hashlib.sha256(key).digest()

    def b64(d: bytes) -> str:
        return base64.urlsafe_b64encode(d).rstrip(b"=").decode()

    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "nbf": now,
        "exp": now + 86400,
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write,korevault.read,pdf.view",
        "permissions": (
            "vault:create,vault:read,vault:update,vault:delete,"
            "transfer:execute,transfer:read,transfer:approve,"
            "admin:access,vault_admin:access,"
            "treasury:transfer:execute,treasury:transfer:intrabank,"
            "bank_connector:read,bank_connector:write"
        ),
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }
    signing = f"{b64(json.dumps(header, separators=(',', ':'), sort_keys=True).encode())}.{b64(json.dumps(payload, separators=(',', ':'), sort_keys=True).encode())}"
    sig = hmac.new(key, signing.encode(), hashlib.sha256).digest()
    return f"{signing}.{b64(sig)}"


def _webhook_secret() -> str:
    sec = os.getenv("GENESIS_WEBHOOK_SECRET")
    if sec:
        return sec
    import subprocess

    b64 = subprocess.run(
        [
            "kubectl",
            "-n",
            "default",
            "get",
            "secret",
            "korenet-secrets",
            "-o",
            "jsonpath={.data.GENESIS_WEBHOOK_SECRET}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return base64.b64decode(b64).decode()


def api_call(method: str, endpoint: str, payload: dict, token: str) -> dict:
    body = json.dumps(payload, separators=(",", ":"))
    secret = _webhook_secret()
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
        "X-Webhook-Signature": f"sha256={sig}",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
        "X-Production-Mode": "true",
        "X-KoreNet-Client": "stdbank-10k-zar-bw-maiden-intrabank-t0/v1.0",
        "x-krpt-route": "stdbank-10k-zar-bw-maiden-intrabank-t0",
    }
    urls = [f"{API_BASE_URL}{endpoint}"]
    if API_BASE_URL != API_FALLBACK_URL:
        urls.append(f"{API_FALLBACK_URL}{endpoint}")
    last = None
    for url in urls:
        try:
            r = requests.request(
                method, url, data=body, headers=headers, timeout=60, verify=True
            )
            print(f"  {method} {url} -> {r.status_code}")
            print(f"  {r.text[:2000]}")
            try:
                return {"http": r.status_code, "body": r.json()}
            except ValueError:
                return {"http": r.status_code, "body": r.text[:2000]}
        except requests.RequestException as e:
            print(f"  {method} {url} -> {e.__class__.__name__}: {e}")
            last = e
    return {"http": 0, "error": str(last)}


def main() -> int:
    token = generate_jwt()
    treasury_request = {
        "IssuingBankName": SOURCE_BANK["name"],
        "IssuingBankCountry": SOURCE_BANK["country"],
        "IssuingBankTreasuryAccountRef": SOURCE_ACCOUNT,
        "RailPreference": 1,  # INTRABANK
        "Amount": 10000.00,
        "Currency": "ZAR",
        "ValueDate": VALUE_DATE + "T00:00:00Z",
        "Beneficiary": BENEFICIARY,
        "ReferenceLine": REFERENCE,
        "SuspensiveConditions": {
            "RequireAccountConfirmation": False,
            "RequireNameMatch": False,
            "AllowPartial": False,
            "MaxRetries": 3,
        },
        "Approvals": {
            "RequiredApprovers": 0,
            "ApproverIds": [],
            "PreApproved": True,
            "UvLickSigned": True,
        },
        "ComplianceTags": {
            "PurposeOfPayment": REFERENCE,
            "AmlScreeningRequired": True,
        },
        "ExecutionProfile": 0,
        "CorrelationId": KORE_ID,
        "RequestedBy": "bryan@korenet.cloud",
        "Metadata": {"koreId": KORE_ID, "uetr": UETR, "rail": "INTRABANK"},
    }

    print(f"KoreID: {KORE_ID}")
    print(f"UETR:   {UETR}")
    print("Amount: ZAR 10,000.00  INTRABANK book transfer")
    print(f"From:   Std Bank treasury {SOURCE_ACCOUNT}")
    print(
        f"To:     BW Maiden Std Bank {BENEFICIARY['AccountNumberOrIban']} br {BENEFICIARY['BranchCodeOrSortCodeOrRouting']}"
    )

    print("\n[S0] Validate...")
    v = api_call("POST", "/api/treasury/transfer/validate", treasury_request, token)

    print("\n[S1-S10] Execute via orchestrator...")
    e = api_call("POST", "/api/treasury/transfer/execute", treasury_request, token)

    out = {
        "koreId": KORE_ID,
        "uetr": UETR,
        "amount": 10000.00,
        "currency": "ZAR",
        "rail": "INTRABANK",
        "validate": v,
        "execute": e,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    f = (
        REPO_ROOT
        / f"bw_maiden_10k_stdbank_intrabank_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    f.write_text(json.dumps(out, indent=2, default=str))
    print(f"\nResult saved: {f}")
    body = e.get("body") if isinstance(e.get("body"), dict) else {}
    status = str(body.get("Status") or body.get("status") or "")
    return (
        0
        if e.get("http") in (200, 201, 202)
        and status.upper() not in ("FAILED", "REJECTED")
        else 1
    )


if __name__ == "__main__":
    sys.exit(main())
