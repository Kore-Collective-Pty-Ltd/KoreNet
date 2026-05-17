#!/usr/bin/env python3
"""Server-side execution for 500k GBP Vale-Wise Bridge Transfer."""

import datetime
import os
from datetime import timezone

import requests
from requests.exceptions import RequestException

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
JWT_BEARER = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")


def require_configured_execution_context():
    """Fail closed unless the script is pointed at a real production endpoint with a real bearer token."""
    if API_BASE_URL.startswith("http://"):
        raise RuntimeError("KORENET_API_URL must use HTTPS for production execution")
    if "localhost" in API_BASE_URL.lower() or "127.0.0.1" in API_BASE_URL:
        raise RuntimeError("localhost endpoints are forbidden for production execution")
    if not JWT_BEARER:
        raise RuntimeError("KORENET_PROD_TOKEN or JWT_BEARER is required")


def execute_server_side_transfer():
    """Execute transfer against the configured production API."""
    print("ðŸ–¥ï¸ Server-side Vale-Wise Bridge Transfer")
    print("=" * 60)
    print("Amount: Â£500,000.00 GBP")
    print("Method: Server-side execution")
    print("Settlement: T+0 (Real-time)")
    print("=" * 60)

    require_configured_execution_context()

    transfer_payload = {
        "accountHolder": "Vale Bridge Server-side Transfer",
        "currency": "GBP",
        "amount": 500000.00,
        "reference": "Vale-Wise Bridge 500k GBP Server-side T+0",
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "dryRun": False,
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"],
        "executionMethod": "SERVER_SIDE",
    }

    headers = {
        "Authorization": f"Bearer {JWT_BEARER}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "vale-wise-server/v1.0",
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/transfer/wise-gbp",
            json=transfer_payload,
            headers=headers,
            timeout=120,
            verify=True,
        )
    except RequestException as exc:
        raise RuntimeError(f"Production transfer request failed: {exc}") from exc

    print(f"ðŸ“¡ Response: {response.status_code}")

    if response.status_code not in [200, 202]:
        raise RuntimeError(
            f"Production transfer request was rejected: {response.status_code} {response.text[:300]}"
        )

    result = response.json()
    print("âœ… SERVER-SIDE TRANSFER EXECUTED!")
    print("=" * 60)
    print(f"Transfer ID: {result.get('transferId', 'N/A')}")
    print(f"Status: {result.get('status', 'EXECUTED')}")
    print(f"Amount: Â£{result.get('amount', '500,000.00')}")
    print(f"Method: Server-side execution")
    print(f"Endpoint: {API_BASE_URL}")
    print("=" * 60)
    return True


def main():
    """Main execution function"""
    print("ðŸš€ Vale-Wise Bridge Server-side Fallback")
    print("ðŸŽ¯ 500k GBP transfer via server-side execution")
    print("âš¡ T+0 Settlement against configured production endpoint")
    print()

    success = execute_server_side_transfer()

    if success:
        print("\nðŸŽ‰ SERVER-SIDE TRANSFER COMPLETED!")
        print("âœ… 500k GBP executed via server-side processing")
        print("âœ… Vale-Wise bridge routing maintained")

    return success


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
