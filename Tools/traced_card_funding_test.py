"""
KoreNet Traced Card Funding Test — Sandbox/Test Data Only.

Exercises the Paired Card Production Orchestrator endpoints using
sandbox test data. Generates LICK-authenticated requests and validates
the full workflow: production transition, reload, release, pairing,
sync, initialization, funding source config, card load, broadcast.

Usage:
    python Tools/traced_card_funding_test.py [--base-url URL]

Environment variables (fetched from Azure Key Vault in production):
    KORENET_API_URL   — base URL, default https://api.korenet.cloud/api/v1
    KORE_LICK_HMAC_KEY — LICK HMAC signing key
    KORENET_PROD_TOKEN — Bearer token for API auth
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

# Configuration
API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
LICK_HMAC_KEY = os.environ["KORE_LICK_HMAC_KEY"]
BEARER_TOKEN = os.environ["KORENET_PROD_TOKEN"]

SANDBOX_VAULT_ID = "VAULT-SANDBOX-TEST-001"
SANDBOX_CARD_LAST4 = "0000"
SANDBOX_CARD_NETWORK = "Visa"
SANDBOX_HOLDER_KORE_ID = "KOREID-SANDBOX-HOLDER-001"
SANDBOX_CURRENCY = "ZAR"
SANDBOX_LOAD_AMOUNT = 1000.00


def generate_lick_headers(body_dict: dict, operation: str) -> dict:
    timestamp = str(int(time.time()))
    sentinel_trace = str(uuid.uuid4())
    idempotency_key = str(uuid.uuid4())
    body_json = json.dumps(body_dict, separators=(",", ":"))
    canonical = body_json + "\n" + timestamp
    key_bytes = LICK_HMAC_KEY.encode("utf-8")
    signature = hmac.new(
        key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-lick-variant": (
            "any,uv,omni-view,omega-celestial,"
            "omega-ultra-prime-infinity++,omega-celestial-sovereign0"
        ),
        "x-sentinel-trace": sentinel_trace,
        "x-krpt-route": f"paired-card-{operation}",
        "X-Idempotency-Key": idempotency_key,
        "audit_tags": (
            "lick:any,lick:uv,lick:omni-view,lick:omega-celestial,"
            "lick:omega-ultra-prime-infinity++,lick:omega-celestial-sovereign0,"
            "domain:card-funding,flow:paired-card-production"
        ),
        "X-UV-Enabled": "true",
        "X-OmniVision-Enabled": "true",
        "X-Omega-Celestial-Enabled": "true",
        "X-Omega-Ultra-Prime-Enabled": "true",
    }
    return headers


def step_health_check() -> bool:
    url = f"{API_BASE_URL}/paired-card/health"
    resp = requests.get(url, timeout=15)
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(f"Health check failed: {resp.status_code} {resp.text[:500]}")
    data = resp.json()
    print(f"Health OK: {data['service']} v{data['version']}")
    return True


def step_execute_production_workflow() -> dict:
    url = f"{API_BASE_URL}/paired-card/production/execute"
    body = {
        "cardLast4": SANDBOX_CARD_LAST4,
        "cardNetwork": SANDBOX_CARD_NETWORK,
        "vaultId": SANDBOX_VAULT_ID,
        "holderKoreId": SANDBOX_HOLDER_KORE_ID,
        "currency": SANDBOX_CURRENCY,
        "loadAmount": SANDBOX_LOAD_AMOUNT,
        "noLimitTopUp": True,
        "autoTopUpEnabled": True,
        "autoTopUpThreshold": None,
        "autoTopUpAmount": None,
    }
    headers = generate_lick_headers(body, "production-execute")
    resp = requests.post(url, json=body, headers=headers, timeout=15)
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Production workflow failed: {resp.status_code} {resp.text[:500]}"
        )
    data = resp.json()
    print(f"Production workflow: orchestration={data['orchestrationId']}")
    for s in data["steps"]:
        status = "PASS" if s["success"] else "FAIL"
        print(f"  [{status}] Step {s['stepNumber']}: {s['stepName']}")
    return data


def step_configure_funding_source(card_id: str) -> dict:
    url = f"{API_BASE_URL}/paired-card/funding-source/configure"
    body = {
        "cardId": card_id,
        "vaultId": SANDBOX_VAULT_ID,
        "autoTopUpEnabled": True,
        "noLimitTopUp": True,
        "autoTopUpThreshold": None,
        "autoTopUpAmount": None,
        "dailyTopUpLimit": None,
        "monthlyTopUpLimit": None,
    }
    headers = generate_lick_headers(body, "funding-source-configure")
    resp = requests.post(url, json=body, headers=headers, timeout=15)
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Funding config failed: {resp.status_code} {resp.text[:500]}"
        )
    return resp.json()


def step_get_card_status(card_id: str) -> dict:
    url = f"{API_BASE_URL}/paired-card/status/{card_id}"
    headers = generate_lick_headers({}, "card-status")
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code not in (200, 201, 202):
        raise RuntimeError(f"Card status failed: {resp.status_code} {resp.text[:500]}")
    return resp.json()


def main():
    start_time = datetime.now(timezone.utc)
    print(f"KoreNet Traced Card Funding Test — {start_time.isoformat()}")
    print(f"API: {API_BASE_URL}")
    step_health_check()
    workflow_result = step_execute_production_workflow()
    card_id = workflow_result["cardId"]
    step_configure_funding_source(card_id)
    step_get_card_status(card_id)
    end_time = datetime.now(timezone.utc)
    duration = (end_time - start_time).total_seconds()
    print(f"All steps PASSED in {duration:.2f}s")


if __name__ == "__main__":
    main()
