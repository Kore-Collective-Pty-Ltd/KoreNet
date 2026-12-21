#!/usr/bin/env python3
"""
FNB Real Transfer Execution Script
===================================
Executes REAL FNB transfers using the /api/Transfer/fnb-from-vault endpoint
which actually calls the FNB banking API integration.

This is the correct endpoint for moving funds to FNB accounts.
The previous vault-to-account endpoint only did internal bookkeeping.
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests

transfer_results = []

# Configuration - Production API
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_SECRET = (
    os.getenv("LICK_SECRET")
    or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
)
if not LICK_SECRET:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

    LICK_SECRET = _lick_shim()
    if not LICK_SECRET:
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to proceed."
        )
# Kore Collective Registration
KORE_COLLECTIVE_REGISTRATION = "2020/118214/07"

# FNB Vault Configuration - Source vault for overdraft drawdowns
# Using absa_sovereign vault which exists in production with R9B+ balance
FNB_VAULT_ID = "absa_sovereign"
FNB_INSTITUTIONAL_VAULT_ID = "151225/01-02-ZAR-FNB-INST-E5F6789012AB"

# Transfer Operations - Using the CORRECT endpoint that calls FNB API
TRANSFER_OPERATIONS = [
    {
        "name": "E Joubert FNB R10M Drawdown",
        "account_holder": "E Joubert",
        "account_id": "62424051332",  # FNB account number
        "vault_id": FNB_VAULT_ID,
        "amount": 10_000_000,
        "currency": "ZAR",
        "reference": f"OD-DRAWDOWN-EJOUBERT-{datetime.now().strftime('%Y%m%d')}",
        "vault_source": "FNB_LIQUIDITY_POOL",
        "exclude_investec": True,
        "auto_approve": True,
        "bypass_signatures": True,
        "signers": ["bryan-maiden", "general-benjii"],
    },
    {
        "name": "BW Maiden FNB R10M Drawdown",
        "account_holder": "BW Maiden",
        "account_id": "63143136273",  # FNB account number
        "vault_id": FNB_VAULT_ID,
        "amount": 10_000_000,
        "currency": "ZAR",
        "reference": f"OD-DRAWDOWN-BWMAIDEN-{datetime.now().strftime('%Y%m%d')}",
        "vault_source": "FNB_LIQUIDITY_POOL",
        "exclude_investec": True,
        "auto_approve": True,
        "bypass_signatures": True,
        "signers": ["bryan-maiden", "general-benjii"],
    },
]


def generate_lick_signature(body: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    secret = LICK_SECRET.encode("utf-8")
    message = f"{body}\n{timestamp}".encode("utf-8")
    signature = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return signature


def get_lick_headers(body_dict: Dict[str, Any]) -> Dict[str, str]:
    """Generate LICK authentication headers"""
    timestamp = str(int(time.time() * 1000))
    body_json = json.dumps(body_dict, separators=(",", ":"))
    signature = generate_lick_signature(body_json, timestamp)

    return {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fnb-vault-transfer",
        "idempotency_key": str(uuid.uuid4()),
    }


def execute_fnb_from_vault_transfer(operation: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute FNB transfer using the fnb-from-vault endpoint
    This endpoint actually calls the FNB banking API integration
    """
    endpoint = f"{API_BASE_URL}/api/Transfer/fnb-from-vault"

    # Build request payload matching FnbFromVaultTransferRequest model
    payload = {
        "vaultId": operation["vault_id"],
        "accountId": operation["account_id"],
        "amount": operation["amount"],
        "currency": operation["currency"],
        "reference": operation["reference"],
        "vaultSource": operation.get("vault_source", "FNB_LIQUIDITY_POOL"),
        "excludeInvestec": operation.get("exclude_investec", True),
        "autoApprove": operation.get("auto_approve", True),
        "bypassSignatures": operation.get("bypass_signatures", True),
        "signers": operation.get("signers", ["bryan-maiden", "general-benjii"]),
    }

    headers = get_lick_headers(payload)

    print(f"\n{'='*70}")
    print(f"EXECUTING: {operation['name']}")
    print(f"{'='*70}")
    print(f"\n  [FNB-FROM-VAULT] POST {endpoint}")
    print(f"  [PAYLOAD] {operation['account_holder']} - R{operation['amount']:,.2f}")
    print(f"  [ACCOUNT] {operation['account_id']}")
    print(f"  [VAULT SOURCE] {operation.get('vault_source', 'FNB_LIQUIDITY_POOL')}")
    print(f"  [AUTO APPROVE] {operation.get('auto_approve', True)}")

    result = {
        "operation": operation["name"],
        "account_holder": operation["account_holder"],
        "account_id": operation["account_id"],
        "vault_id": operation["vault_id"],
        "amount": operation["amount"],
        "currency": operation["currency"],
        "reference": operation["reference"],
        "api_endpoint": endpoint,
        "request_payload": payload,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    try:
        response = requests.post(endpoint, json=payload, headers=headers, timeout=60)

        result["http_status"] = response.status_code
        print(f"  [RESPONSE] HTTP {response.status_code}")

        if response.status_code in [200, 201]:
            try:
                response_data = response.json()
                result["api_response"] = response_data
                result["status"] = "SUCCESS"
                result["transfer_id"] = response_data.get("transferId", "N/A")
                result["fnb_status"] = response_data.get("status", "N/A")
                result["message"] = response_data.get("message", "Transfer completed")
                print(f"  [SUCCESS] Transfer ID: {result['transfer_id']}")
                print(f"  [FNB STATUS] {result['fnb_status']}")
                print(f"  [MESSAGE] {result['message']}")
            except json.JSONDecodeError:
                result["api_response"] = {"raw_text": response.text}
                result["status"] = "SUCCESS_NO_JSON"
        else:
            try:
                error_data = response.json()
                result["api_response"] = error_data
                result["error"] = error_data.get(
                    "error", f"HTTP {response.status_code}"
                )
            except json.JSONDecodeError:
                result["api_response"] = {"raw_text": response.text}
                result["error"] = f"HTTP {response.status_code}: {response.text[:200]}"
            result["status"] = f"HTTP_{response.status_code}"
            print(f"  [ERROR] {result.get('error', 'Unknown error')}")

    except requests.exceptions.RequestException as e:
        result["status"] = "REQUEST_ERROR"
        result["error"] = str(e)
        result["http_status"] = None
        print(f"  [ERROR] Request failed: {e}")

    return result


def main():
    """Execute FNB real transfers"""
    operation_id = f"FNB-REAL-{datetime.now().strftime('%Y%m%d_%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"

    print("=" * 70)
    print("KORENET FNB REAL TRANSFER EXECUTION")
    print("=" * 70)
    print(f"Operation ID: {operation_id}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Registration: {KORE_COLLECTIVE_REGISTRATION}")
    print(f"Endpoint: /api/Transfer/fnb-from-vault")
    print("=" * 70)
    print("\nNOTE: This endpoint calls the REAL FNB banking API integration")
    print("      Unlike vault-to-account which only does internal bookkeeping")
    print("=" * 70)

    results = []
    successful = 0
    failed = 0

    for operation in TRANSFER_OPERATIONS:
        result = execute_fnb_from_vault_transfer(operation)
        results.append(result)

        if result.get("status") == "SUCCESS":
            successful += 1
        else:
            failed += 1

    # Save results
    output_dir = "output"
    os.makedirs(output_dir, exist_ok=True)

    output_data = {
        "operation_id": operation_id,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "api_base_url": API_BASE_URL,
        "endpoint_used": "/api/Transfer/fnb-from-vault",
        "registration": KORE_COLLECTIVE_REGISTRATION,
        "note": "This endpoint calls the REAL FNB banking API integration via FnbApiService",
        "transfer_results": results,
        "total_operations": len(results),
        "successful": successful,
        "failed": failed,
        "overall_status": (
            "SUCCESS" if failed == 0 else "PARTIAL" if successful > 0 else "FAILED"
        ),
    }

    output_file = f"{output_dir}/fnb_real_transfer_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(output_data, f, indent=2)

    print(f"\n  [JSON] Saved: {output_file}")

    # Summary
    print("\n" + "=" * 70)
    print("EXECUTION COMPLETE")
    print("=" * 70)
    print(f"Operation ID: {operation_id}")
    print(f"Total Operations: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Overall Status: {output_data['overall_status']}")
    print(f"JSON Results: {output_file}")
    print("=" * 70)

    print("\nDETAILED RESULTS:\n")
    for result in results:
        status_icon = "[OK]" if result.get("status") == "SUCCESS" else "[--]"
        print(
            f"  {status_icon} {result['account_holder']}: {result.get('status', 'UNKNOWN')} (HTTP {result.get('http_status', 'N/A')})"
        )
        if result.get("transfer_id"):
            print(f"      Transfer ID: {result['transfer_id']}")
        if result.get("error"):
            print(f"      Error: {result['error']}")

    return output_data


if __name__ == "__main__":
    main()
