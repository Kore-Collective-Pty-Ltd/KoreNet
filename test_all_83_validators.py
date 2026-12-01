#!/usr/bin/env python3
"""
Test All 83 KoreChain Validators
Verifies that all validator services are properly registered and functional
"""

import requests
import json
import time
from datetime import datetime, timezone

BASE_URL = "http://korenet-fabric-data:5001"


def get_auth_token():
    # W26 credential scrub: embedded (expired) superadmin JWT removed —
    # supply via env. Fail closed when unset.
    import os
    token = os.environ.get("KORENET_SUPERADMIN_JWT")
    if not token:
        raise RuntimeError(
            "KORENET_SUPERADMIN_JWT env var is required — no embedded bearer "
            "token fallback permitted (W26)."
        )
    return token


def test_validator_health():
    """Test health of all 83 validators"""
    print("🔍 Testing All 83 Validator Health Status")
    headers = {"Authorization": f"Bearer {get_auth_token()}"}

    try:
        response = requests.get(
            f"{BASE_URL}/api/validator/health", headers=headers, timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            validators = result.get("validators", {})

            print(f"✅ Validator Health Check: {len(validators)} validators found")

            healthy_count = 0
            total_count = 0

            for validator_name, is_healthy in validators.items():
                total_count += 1
                if is_healthy:
                    healthy_count += 1
                    print(f"  ✅ {validator_name}: HEALTHY")
                else:
                    print(f"  ❌ {validator_name}: UNHEALTHY")

            print(f"\n📊 Summary: {healthy_count}/{total_count} validators healthy")
            return healthy_count == 83
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check exception: {e}")
        return False


def test_sample_transactions():
    """Test sample transactions on different validator types"""
    test_cases = [
        {"network": "ethereum", "currency": "ETH", "amount": 0.001},
        {"network": "fantom", "currency": "FTM", "amount": 1.0},
        {"network": "solana", "currency": "SOL", "amount": 0.1},
        {"network": "cardano", "currency": "ADA", "amount": 10.0},
        {"network": "optimism", "currency": "ETH", "amount": 0.001},
        {"network": "arbitrum", "currency": "ETH", "amount": 0.001},
        {"network": "polygon", "currency": "MATIC", "amount": 1.0},
        {"network": "bsc", "currency": "BNB", "amount": 0.01},
    ]

    headers = {
        "Authorization": f"Bearer {get_auth_token()}",
        "Content-Type": "application/json",
    }
    test_address = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6"

    for test_case in test_cases:
        print(f"\n🧪 Testing {test_case['network']} validator...")

        payload = {
            "network": test_case["network"],
            "currency": test_case["currency"],
            "amount": test_case["amount"],
            "toAddress": test_address,
        }

        try:
            response = requests.post(
                f"{BASE_URL}/api/validator/test-transaction",
                json=payload,
                headers=headers,
                timeout=60,
            )

            if response.status_code == 200:
                result = response.json()
                print(f"  ✅ {test_case['network']}: Transaction successful")
                print(f"     Hash: {result.get('transactionHash', 'N/A')}")
            else:
                print(
                    f"  ❌ {test_case['network']}: Transaction failed ({response.status_code})"
                )
        except Exception as e:
            print(f"  ❌ {test_case['network']}: Exception - {e}")


def main():
    print("🚀 TESTING ALL 83 KORECHAIN VALIDATORS")
    print("=" * 60)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")

    health_success = test_validator_health()

    test_sample_transactions()

    print("\n" + "=" * 60)
    if health_success:
        print("✅ ALL 83 VALIDATORS SUCCESSFULLY INSTALLED AND HEALTHY!")
    else:
        print("❌ Some validators are not healthy - check configuration")

    return health_success


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
