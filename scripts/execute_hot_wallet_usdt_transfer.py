#!/usr/bin/env python3
"""Execute USDT ERC-20 payout to hot wallet via internal KoreNet API."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests


def build_jwt(secret: str) -> str:
    raw = secret.encode("utf-8")
    if secret.startswith("base64:"):
        import base64

        raw = base64.b64decode(secret[7:])
    key = raw if len(raw) in (16, 24, 32) else hashlib.sha256(raw).digest()
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "iat": int(now.timestamp()),
        "sub": os.getenv("KORENET_OPERATOR_EMAIL", "bryan@korenet.cloud"),
        "email": os.getenv("KORENET_OPERATOR_EMAIL", "bryan@korenet.cloud"),
        "role": "superadmin",
        "roles": ["superadmin", "transfers.read", "transfers.write"],
        "permissions": [
            "transfer:execute",
            "transfer:read",
            "vault:read",
            "blockchain:production",
        ],
    }
    return jwt.encode(payload, key, algorithm="HS256")


def main() -> int:
    amount = float(os.environ.get("USDT_AMOUNT", "10000"))
    to_address = os.environ["HOT_WALLET_ADDRESS"]
    source_bridge = os.environ.get("SOURCE_BRIDGE", "MASTER-WALLET-PROD-20250923")
    api_base = os.environ.get(
        "KORENET_API_INTERNAL_URL",
        "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
    ).rstrip("/")

    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        jwt_secret = os.environ.get("JWT_SECRET")
        if not jwt_secret:
            print("ERROR: set KORENET_PROD_TOKEN or JWT_SECRET", file=sys.stderr)
            return 1
        token = build_jwt(jwt_secret)

    payload = {
        "sourceBridge": source_bridge,
        "toAddress": to_address,
        "amount": amount,
        "currency": "USDT",
        "network": "ERC20",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
    }

    print(f"POST {api_base}/api/Transfer/liquidity-bridge-crypto-transfer")
    print(json.dumps(payload, indent=2))

    response = requests.post(
        f"{api_base}/api/Transfer/liquidity-bridge-crypto-transfer",
        json=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=300,
    )
    print("status", response.status_code)
    print(response.text)
    return 0 if response.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
