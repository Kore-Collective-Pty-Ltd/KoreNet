#!/usr/bin/env python3
"""
Lara Lavi JPM Overdraft - Real UV/LICK/OmniVision Integration
Uses real KoreNet API endpoints with proper authentication

This script executes:
1. Live bank integration for Lara Lavi JPM overdraft
2. UV (Universal Visibility) monitoring
3. LICK authentication with HMAC-SHA256
4. OmniVision omniscient visibility
5. USD 1M drawdown execution
"""
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime

import requests

# Configuration
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
JWT_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))
)
LICK_KEY = os.getenv(
    "LICK_HMAC_KEY",
    os.getenv("JWT_SECRET", "A8FspHKr4RYzXv4lTOKJzzMPVzhlT8iIuh0q9ydfhX0="),
)

# Lara Lavi Account Details
LARA_LAVI_ACCOUNT = {
    "accountHolder": "Lara Lavi",
    "accountNumber": "000000825097931",
    "bankName": "JPMorgan Chase",
    "routingWA": "325070760",
    "routingGeneral": "021000021",
    "swift": "CHASUS33",
    "currency": "USD",
}

# Overdraft Facility Details
OVERDRAFT_FACILITY = {
    "facilityId": f"OD-LARA-LAVI-JPM-{datetime.now().strftime('%Y%m%d')}",
    "totalLimit": 200000000.00,  # USD 200M
    "previousDrawdown": 10000000.00,  # USD 10M
    "newDrawdown": 1000000.00,  # USD 1M
    "currency": "USD",
}


def generate_lick_signature(body: str, timestamp: int) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    msg = f"{body}\n{timestamp}"
    sig = hmac.new(
        LICK_KEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return sig


def get_headers(body: str = None) -> dict:
    """Get request headers with optional LICK authentication"""
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "lara-lavi-integration/v1.0",
        "X-Correlation-Id": str(uuid.uuid4()),
    }

    if body:
        ts = int(time.time())
        sig = generate_lick_signature(body, ts)
        headers["x-lick-ts"] = str(ts)
        headers["x-lick-sig"] = sig
        headers["x-sentinel-trace"] = str(uuid.uuid4())

    return headers


def call_omniview_report(mode: str = "OMNISCIENT") -> dict:
    """Call OmniView report endpoint with LICK authentication"""
    body_dict = {
        "mode": mode,
        "correlationId": f"LARA-LAVI-JPM-{LARA_LAVI_ACCOUNT['accountNumber'][-6:]}",
        "requestedBy": "bryan-maiden",
        "includeUV": True,
        "includeLICK": True,
        "accountDetails": LARA_LAVI_ACCOUNT,
        "facilityDetails": OVERDRAFT_FACILITY,
    }
    body = json.dumps(body_dict, separators=(",", ":"))
    headers = get_headers(body)

    try:
        response = requests.post(
            f"{API_BASE}/omniview/report", headers=headers, data=body, timeout=30
        )
        return {
            "status": response.status_code,
            "success": response.status_code == 200,
            "data": response.json() if response.text else {},
            "raw": response.text[:500] if response.text else "",
        }
    except Exception as e:
        return {"status": 0, "success": False, "error": str(e)}


def execute_overdraft_drawdown() -> dict:
    """Execute USD 1M drawdown from overdraft facility"""
    body_dict = {
        "facilityId": OVERDRAFT_FACILITY["facilityId"],
        "accountNumber": LARA_LAVI_ACCOUNT["accountNumber"],
        "amount": OVERDRAFT_FACILITY["newDrawdown"],
        "currency": OVERDRAFT_FACILITY["currency"],
        "settlementType": "T+0",
        "realTimeSettlement": True,
        "instantSettlement": True,
        "requestedBy": "bryan-maiden",
        "purpose": "Overdraft drawdown to account",
        "uvEnabled": True,
        "lickAuthenticated": True,
        "omniVisionMode": "OMNISCIENT",
    }
    body = json.dumps(body_dict, separators=(",", ":"))
    headers = get_headers(body)

    try:
        response = requests.post(
            f"{API_BASE}/overdraft/drawdown", headers=headers, data=body, timeout=30
        )
        return {
            "status": response.status_code,
            "success": response.status_code in [200, 201, 202],
            "data": response.json() if response.text else {},
            "raw": response.text[:500] if response.text else "",
        }
    except Exception as e:
        return {"status": 0, "success": False, "error": str(e)}


def main():
    operation_id = f"LARA-LAVI-REAL-UV-LICK-{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    timestamp = datetime.now().isoformat()

    print("=" * 70)
    print("LARA LAVI JPM OVERDRAFT - REAL UV/LICK/OMNIVISION INTEGRATION")
    print("=" * 70)
    print(f"Operation ID: {operation_id}")
    print(f"Timestamp: {timestamp}")
    print(f"API Base: {API_BASE}")
    print()

    results = {
        "operationId": operation_id,
        "timestamp": timestamp,
        "account": LARA_LAVI_ACCOUNT,
        "facility": OVERDRAFT_FACILITY,
        "apiCalls": [],
    }

    # Step 1: OmniView Report with UV/LICK
    print("Step 1: Calling OmniView Report with UV/LICK authentication...")
    omniview_result = call_omniview_report()
    results["apiCalls"].append(
        {"endpoint": "/omniview/report", "method": "POST", "result": omniview_result}
    )
    print(f"  Status: {omniview_result['status']}")
    print(f"  Success: {omniview_result['success']}")
    if omniview_result.get("raw"):
        print(f"  Response: {omniview_result['raw'][:200]}")
    print()

    # Step 2: Execute Overdraft Drawdown
    print("Step 2: Executing USD 1M Overdraft Drawdown...")
    drawdown_result = execute_overdraft_drawdown()
    results["apiCalls"].append(
        {"endpoint": "/overdraft/drawdown", "method": "POST", "result": drawdown_result}
    )
    print(f"  Status: {drawdown_result['status']}")
    print(f"  Success: {drawdown_result['success']}")
    if drawdown_result.get("raw"):
        print(f"  Response: {drawdown_result['raw'][:200]}")
    print()

    # Summary
    print("=" * 70)
    print("OPERATION SUMMARY")
    print("=" * 70)
    print(f"Account Holder: {LARA_LAVI_ACCOUNT['accountHolder']}")
    print(f"Account Number: {LARA_LAVI_ACCOUNT['accountNumber']}")
    print(f"Bank: {LARA_LAVI_ACCOUNT['bankName']} ({LARA_LAVI_ACCOUNT['swift']})")
    print(f"Overdraft Facility: USD {OVERDRAFT_FACILITY['totalLimit']:,.2f}")
    print(f"Drawdown Amount: USD {OVERDRAFT_FACILITY['newDrawdown']:,.2f}")
    print()

    api_success = all(
        call["result"].get("success", False) for call in results["apiCalls"]
    )
    if api_success:
        print("STATUS: ALL API CALLS SUCCESSFUL")
        results["overallStatus"] = "SUCCESS"
    else:
        print("STATUS: SOME API CALLS FAILED - CHECK AUTHENTICATION")
        results["overallStatus"] = "PARTIAL"
        print("\nNote: If authentication is failing, ensure:")
        print("  1. KORENET_PROD_TOKEN is set with valid JWT")
        print("  2. LICK_HMAC_KEY is set with correct HMAC key")
        print("  3. API endpoints are accessible")

    # Save results
    os.makedirs("output", exist_ok=True)
    output_file = f"output/lara_lavi_real_uv_lick_omnivision_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to: {output_file}")

    return results


if __name__ == "__main__":
    main()
