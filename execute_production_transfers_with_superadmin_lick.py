#!/usr/bin/env python3
"""
Execute production force credit operations using superadmin JWT + LICK authentication
"""

import requests
import json
import hmac
import hashlib
import time
import base64
from datetime import datetime, timezone
import os
import subprocess
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential


def authenticate_azure():
    """Authenticate with Azure using service principal"""
    client_id = "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288"
    client_secret = "w6T8Q~sslHWYof15drNEcOxKTzHgH5UkmwyDvaW6"
    tenant_id = "c44685be-fd01-4433-a3b6-c46d3e11b82c"

    os.environ["AZURE_CLIENT_ID"] = client_id
    os.environ["AZURE_CLIENT_SECRET"] = client_secret
    os.environ["AZURE_TENANT_ID"] = tenant_id

    return DefaultAzureCredential()


def get_azure_secrets():
    """Retrieve JWT and LICK secrets from Azure Key Vault"""
    try:
        credential = authenticate_azure()
        client = SecretClient(
            vault_url="https://koreconfigsa.vault.azure.net/", credential=credential
        )

        jwt_secret = client.get_secret("JWT-SECRET-KEY").value
        lick_key = client.get_secret("KORE-LICK-HMAC-KEY").value

        return jwt_secret, lick_key
    except Exception as e:
        print(f"âŒ Failed to retrieve Azure secrets: {e}")
        return None, None


def generate_superadmin_jwt_token(jwt_secret):
    """Generate superadmin JWT token with full permissions"""
    import jwt

    payload = {
        "sub": "superadmin",
        "name": "KoreNet Superadmin",
        "role": "SuperAdmin",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:update",
            "vault:delete",
            "transfer:execute",
            "transfer:approve",
            "transfer:read",
            "blockchain:production",
            "blockchain:mainnet",
            "force:credit",
            "force:debit",
            "force:override",
            "admin:all",
            "system:override",
        ],
        "superadminOverride": True,
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "iss": "KoreNet-Production",
        "aud": "api.korenet.cloud",
    }

    token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    return token


def generate_lick_signature(method, path, body, lick_key):
    """Generate LICK HMAC-SHA256 signature"""
    timestamp = str(int(time.time()))

    if body:
        body_str = json.dumps(body, separators=(",", ":"))
    else:
        body_str = ""

    signing_string = f"{method}\n{path}\n{timestamp}\n{body_str}"

    signature = hmac.new(
        base64.b64decode(lick_key), signing_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return timestamp, signature


def execute_force_credit_with_dual_auth(operation_data, jwt_token, lick_key):
    """Execute force credit with superadmin JWT + LICK authentication"""
    api_base = "https://vault.korenet.cloud/api/v1"
    endpoint = f"{api_base}/transfer/force-credit"

    timestamp, lick_signature = generate_lick_signature(
        "POST", "/api/v1/transfer/force-credit", operation_data, lick_key
    )

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-superadmin-override": "true",
        "x-production-mode": "true",
    }

    try:
        print(
            f"ðŸš€ Executing {operation_data['reference']} with dual authentication..."
        )
        # WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
        response = requests.post(
            endpoint, json=operation_data, headers=headers, timeout=30, verify=False
        )

        if response.status_code == 200:
            result = response.json()
            print(f"âœ… SUCCESS: {operation_data['reference']}")
            print(f"   Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return True, result
        else:
            print(f"âŒ FAILED: {operation_data['reference']}")
            print(f"   Status Code: {response.status_code}")
            print(f"   Response: {response.text}")
            return False, response.text

    except Exception as e:
        print(f"âŒ ERROR: {operation_data['reference']} - {e}")
        return False, str(e)


def main():
    """Main execution function"""
    print(
        "ðŸš€ KoreNet Production Force Credit with Superadmin JWT + LICK Authentication"
    )
    print("=" * 80)

    jwt_secret, lick_key = get_azure_secrets()
    if not jwt_secret or not lick_key:
        print("âŒ Failed to retrieve Azure Key Vault secrets")
        return False

    jwt_token = generate_superadmin_jwt_token(jwt_secret)
    print(f"âœ… Generated superadmin JWT token")

    operations = [
        {
            "reference": "PROD-BARC-200M-USD",
            "amount": 200000000.00,
            "currency": "USD",
            "beneficiaryBank": "Barclays Bank PLC",
            "beneficiaryAccount": "BARC-TRUST-VAULT-001",
            "orderingBank": "KoreNet Institutional Vault",
            "purpose": "Institutional Drawdown T+0 Settlement",
            "priority": "URGENT",
        },
        {
            "reference": "PROD-BOC-100M-USD",
            "amount": 100000000.00,
            "currency": "USD",
            "beneficiaryBank": "Bank of China Limited",
            "beneficiaryAccount": "BOC-INSTITUTIONAL-002",
            "orderingBank": "KoreNet Production Vault",
            "purpose": "Cross-Border Settlement",
            "priority": "HIGH",
        },
        {
            "reference": "PROD-KENYA-ABC-50M-USD",
            "amount": 50000000.00,
            "currency": "USD",
            "beneficiaryBank": "African Banking Corporation Kenya",
            "beneficiaryAccount": "ABC-KE-CORPORATE-003",
            "orderingBank": "Standard Chartered Hong Kong",
            "purpose": "Corporate Transfer Settlement",
            "priority": "HIGH",
        },
        {
            "reference": "PROD-ALPHA-100M-USD",
            "amount": 100000000.00,
            "currency": "USD",
            "beneficiaryBank": "Stanbic Bank Uganda",
            "beneficiaryAccount": "REAL-SUNNEX-004",
            "orderingBank": "KoreNet Alpha Vault",
            "purpose": "Real Sunnex Settlement",
            "priority": "HIGH",
        },
        {
            "reference": "PROD-SUNNEX-10M-USD",
            "amount": 10000000.00,
            "currency": "USD",
            "beneficiaryBank": "Sunnex Financial Services",
            "beneficiaryAccount": "SUNNEX-ESCROW-005",
            "orderingBank": "KoreNet Sunnex Vault",
            "purpose": "Escrow Release Settlement",
            "priority": "NORMAL",
        },
        {
            "reference": "PROD-EXIM-20K-USD",
            "amount": 20000.00,
            "currency": "USD",
            "beneficiaryBank": "EXIM Bank Uganda",
            "beneficiaryAccount": "EXIM-UG-CORPORATE-006",
            "orderingBank": "Sasfin Bank Limited",
            "purpose": "Uganda RTGS Settlement",
            "priority": "NORMAL",
        },
    ]

    results = []
    for operation in operations:
        success, result = execute_force_credit_with_dual_auth(
            operation, jwt_token, lick_key
        )
        results.append(
            {"operation": operation["reference"], "success": success, "result": result}
        )
        time.sleep(2)  # Brief delay between operations

    successful = sum(1 for r in results if r["success"])
    total = len(results)

    print(f"\nðŸ“Š EXECUTION SUMMARY")
    print(f"   Successful: {successful}/{total}")
    print(f"   Failed: {total - successful}/{total}")

    if successful == total:
        print(f"ðŸŽ‰ ALL PRODUCTION TRANSFERS COMPLETED SUCCESSFULLY!")
        return True
    else:
        print(f"âš ï¸  Some operations failed - review logs above")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
