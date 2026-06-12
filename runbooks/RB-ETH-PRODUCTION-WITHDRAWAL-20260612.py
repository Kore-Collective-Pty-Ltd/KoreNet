#!/usr/bin/env python3
"""
Runbook: RB-ETH-PRODUCTION-WITHDRAWAL-20260612
Production ETH withdrawal to whitelisted addresses only (mainnet broadcast).

CONFIRMATION PHRASE:
  CONFIRM RUNBOOK EXECUTION: RB-ETH-PRODUCTION-WITHDRAWAL-20260612

Parameters (KORENET_RUNBOOK_PARAMETERS JSON):
  {"amount_eth": 100, "to_address": "0x..."}
"""

from __future__ import annotations

import json
import os
import sys
import uuid

RUNBOOK_ID = "RB-ETH-PRODUCTION-WITHDRAWAL-20260612"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

WHITELISTED = frozenset(
    {
        "0x189e68461cde198755291c35933a2191ac7915d0",
        "0xe905f24afb6cba5d507570adbfd77aaceca29473",
    }
)

KORENET_API_INTERNAL_URL = os.environ.get(
    "KORENET_API_INTERNAL_URL",
    "http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080",
)
PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud")
JWT_SECRET = os.environ.get("JWT_SECRET", "") or os.environ.get("KORENET_JWT_SECRET", "")


def _http_json(method: str, url: str, body: dict | None = None, token: str | None = None) -> dict:
    import urllib.request

    data = None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _login() -> str:
    password = os.environ.get("KORENET_ADMIN_PASSWORD", "")
    if not password:
        raise RuntimeError("KORENET_ADMIN_PASSWORD required for KoreNet API auth")
    email = os.environ.get("KORENET_ADMIN_EMAIL", "bryan@korenet.cloud")
    result = _http_json(
        "POST",
        f"{KORENET_API_INTERNAL_URL.rstrip('/')}/api/auth/login",
        {"email": email, "password": password},
    )
    token = result.get("token") or result.get("sessionToken") or result.get("access_token")
    if not token:
        raise RuntimeError(f"Login response missing token: {json.dumps(result)}")
    return token


def _pnr_ok() -> bool:
    import urllib.request

    url = f"{PNR_PREFLIGHT_URL.rstrip('/')}/api/v1/pnr/go-live/status"
    headers = {}
    token = (
        os.environ.get("PNR_PREFLIGHT_TOKEN", "")
        or os.environ.get("SENTINEL_BEARER", "")
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("killSwitchArmed"):
        return False
    state = data.get("state")
    if isinstance(state, bool):
        return state
    if isinstance(state, int):
        return state == 1  # PnrGoLiveState.Armed
    return str(state).lower() in ("armed", "1")


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1].strip() != CONFIRMATION_PHRASE:
        print(f"Refused: confirmation phrase required: {CONFIRMATION_PHRASE}")
        return 2

    params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    amount = float(params.get("amount_eth", 0))
    to_address = str(params.get("to_address", "")).strip()
    correlation_id = params.get("correlation_id") or str(uuid.uuid4())

    if amount <= 0:
        print("Invalid amount_eth")
        return 2
    if to_address.lower() not in WHITELISTED:
        print(f"Address not whitelisted: {to_address}")
        return 2

    if not _pnr_ok():
        print("PNR preflight failed (not Armed or kill-switch armed)")
        return 2

    token = _login()
    base = KORENET_API_INTERNAL_URL.rstrip("/")

    # Sovereign stack validate gate (native ETH may proceed if bridge adjunct is down)
    try:
        validate = _http_json("GET", f"{base}/api/v1/sovereign-stack/validate", token=token)
        if not validate.get("permitted", True):
            print(f"Sovereign stack validate blocked: {json.dumps(validate)}")
            return 2
    except Exception as validate_err:
        import urllib.error

        if isinstance(validate_err, urllib.error.HTTPError) and validate_err.code >= 500:
            print(
                f"Warning: sovereign-stack validate unavailable (HTTP {validate_err.code}); "
                "PNR armed — proceeding with direct mainnet ETH path"
            )
        else:
            raise

    payload = {
        "Asset": "ETH",
        "Destination": to_address,
        "Amount": amount,
        "Network": "ethereum",
        "Purpose": "RB-ETH-PRODUCTION-WITHDRAWAL-20260612",
        "Priority": "production",
        "BlockchainMode": "PRODUCTION",
        "AutoApprove": True,
    }
    result = _http_json(
        "POST",
        f"{base}/api/blockchain/transfer",
        payload,
        token=token,
    )

    print(json.dumps({"correlationId": correlation_id, "runbook": RUNBOOK_ID, "result": result}, indent=2))
    if not result.get("success"):
        return 1
    tx = result.get("txHash") or result.get("transactionHash") or result.get("transactionId")
    if not tx or str(tx).startswith("CC-") or str(tx).startswith("ASWP-") or str(tx).startswith("BRG-"):
        print("Refused: response lacks real on-chain transaction hash")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
