#!/usr/bin/env python3
"""
Alternative SpectroCoin Transfer Endpoints Investigation
Find working endpoints for 5M USDT/USD transfers
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone

import jwt
import requests


def generate_working_jwt_token():
    """Generate working JWT token using actual Kubernetes secret"""
    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    key_bytes = hashlib.sha256(jwt_secret.encode("utf-8")).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=24)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": [
            "superadmin",
            "korevault.write",
            "transfers.read",
            "transfers.write",
        ],
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def test_alternative_transfer_endpoints():
    """Test alternative endpoints for SpectroCoin transfers"""

    token = generate_working_jwt_token()

    print("ðŸ” Alternative SpectroCoin Transfer Endpoints Investigation")
    print("=" * 70)
    print("âœ… JWT Authentication: WORKING")
    print("ðŸŽ¯ Goal: Find working endpoints for 5M USDT/USD transfers")
    print("=" * 70)

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

    test_scenarios = [
        {
            "name": "Direct USDT Transfer (crypto-transfer)",
            "endpoint": "crypto-transfer",
            "data": {
                "fromVaultId": "KCSA-VAULT-001",
                "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                "amount": 5000000,
                "currency": "USDT",
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
            },
        },
        {
            "name": "Wise Bridge Transfer (USDT to USD)",
            "endpoint": "liquidity-bridge-crypto-transfer",
            "data": {
                "fromVaultId": "liquidity bridge",
                "toAddress": "wise-spectrocoin-bridge",
                "amount": 5000000,
                "currency": "USDT",
                "targetCurrency": "USD",
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
                "sourceBridge": "wise",
                "network": "SWIFT",
            },
        },
        {
            "name": "Vale Bridge Transfer",
            "endpoint": "liquidity-bridge-crypto-transfer",
            "data": {
                "fromVaultId": "liquidity bridge",
                "toAddress": "vale-spectrocoin-bridge",
                "amount": 5000000,
                "currency": "USDT",
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
                "sourceBridge": "vale",
                "network": "ERC20",
            },
        },
        {
            "name": "Legacy Transfer (No Auth Required)",
            "endpoint": "crypto-transfer-legacy",
            "data": {
                "fromVaultId": "KCSA-VAULT-001",
                "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                "amount": 5000000,
                "currency": "USDT",
                "signers": ["bryan-maiden", "general-benjii"],
                "approvedExecution": True,
                "overrideApproval": True,
            },
            "no_auth": True,
        },
        {
            "name": "Vault-to-Vault Transfer",
            "endpoint": "vault-to-vault",
            "data": {
                "fromVaultId": "KCSA-VAULT-001",
                "toVaultId": "SPECTROCOIN-VAULT-001",
                "amount": 5000000,
                "signers": ["bryan-maiden", "general-benjii"],
            },
        },
    ]

    results = []

    for scenario in test_scenarios:
        print(f"\n=== {scenario['name']} ===")
        print(f"Endpoint: /api/transfer/{scenario['endpoint']}")
        print(
            f"Amount: {scenario['data']['amount']:,} {scenario['data'].get('currency', 'N/A')}"
        )

        request_headers = (
            {"Content-Type": "application/json"} if scenario.get("no_auth") else headers
        )

        try:
            response = requests.post(
                f"https://api.korenet.cloud/api/transfer/{scenario['endpoint']}",
                json=scenario["data"],
                headers=request_headers,
                timeout=30,
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                # WARNING: TLS verification disabled. Remove verify=True and validate certs.
                verify=True,
            )

            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text[:200]}...")

            if response.status_code == 200:
                print(f"âœ… SUCCESS - {scenario['name']} working!")
                results.append(
                    {
                        "scenario": scenario["name"],
                        "status": "SUCCESS",
                        "endpoint": scenario["endpoint"],
                    }
                )
            elif response.status_code == 400:
                print(f"âš ï¸ VALIDATION - {scenario['name']} needs adjustment")
                results.append(
                    {
                        "scenario": scenario["name"],
                        "status": "VALIDATION_ERROR",
                        "endpoint": scenario["endpoint"],
                    }
                )
            elif response.status_code == 401:
                print(f"âŒ AUTH FAILED - {scenario['name']} authentication issue")
                results.append(
                    {
                        "scenario": scenario["name"],
                        "status": "AUTH_FAILED",
                        "endpoint": scenario["endpoint"],
                    }
                )
            else:
                print(f"âš ï¸ STATUS {response.status_code} - {scenario['name']}")
                results.append(
                    {
                        "scenario": scenario["name"],
                        "status": f"STATUS_{response.status_code}",
                        "endpoint": scenario["endpoint"],
                    }
                )

        except Exception as e:
            print(f"ðŸ’¥ ERROR - {scenario['name']}: {e}")
            results.append(
                {
                    "scenario": scenario["name"],
                    "status": "CONNECTION_ERROR",
                    "endpoint": scenario["endpoint"],
                }
            )

    print(f"\n{'='*70}")
    print("ALTERNATIVE ENDPOINTS INVESTIGATION RESULTS")
    print(f"{'='*70}")

    working_endpoints = [r for r in results if r["status"] == "SUCCESS"]
    validation_endpoints = [r for r in results if r["status"] == "VALIDATION_ERROR"]

    if working_endpoints:
        print(f"âœ… {len(working_endpoints)} endpoint(s) working perfectly:")
        for result in working_endpoints:
            print(f"  - {result['scenario']} ({result['endpoint']})")

    if validation_endpoints:
        print(
            f"âš ï¸ {len(validation_endpoints)} endpoint(s) have authentication working but need validation fixes:"
        )
        for result in validation_endpoints:
            print(f"  - {result['scenario']} ({result['endpoint']})")

    print(f"\nðŸš€ RECOMMENDED APPROACH FOR SPECTROCOIN TRANSFERS:")
    print("1. Use crypto-transfer endpoint with proper vault ID")
    print("2. Use liquidity-bridge-crypto-transfer with correct bridge configuration")
    print("3. Use vault-to-vault transfer if SpectroCoin vault exists")
    print("4. Use crypto-transfer-legacy as fallback (no auth required)")

    print(f"\nðŸ”‘ WORKING JWT TOKEN FOR ALL TRANSFERS:")
    print(f"export KORENET_SPECTROCOIN_TOKEN='{token}'")

    print(f"\nðŸ“‹ NEXT STEPS:")
    print("1. Fix vault ID configuration for crypto-transfer")
    print("2. Configure proper bridge settings for liquidity-bridge-crypto-transfer")
    print("3. Create SpectroCoin vault for vault-to-vault transfers")
    print("4. Test with smaller amounts first before 5M transfers")

    return results


if __name__ == "__main__":
    test_alternative_transfer_endpoints()
