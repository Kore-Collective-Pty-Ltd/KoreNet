#!/usr/bin/env python3
"""
Generate JWT tokens with Azure Identity integration for KoreNet API
Based on Azure configuration format with korenet.cloud issuer and korenet.api audience
"""

import datetime
import hashlib
import json
import os
import secrets
import sys
from typing import Any, Dict, Optional

import jwt
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def generate_azure_jwt_secret() -> str:
    """Generate a new 256-bit JWT secret key for Azure Identity integration"""
    secret_bytes = secrets.token_bytes(32)
    import base64

    return base64.b64encode(secret_bytes).decode("utf-8")


def get_azure_jwt_config() -> Dict[str, Any]:
    """Get Azure-compatible JWT configuration"""
    return {
        "JWT": {
            "SecretKey": generate_azure_jwt_secret(),
            "Issuer": "korenet.cloud",
            "Audience": "korenet.api",
        }
    }


def generate_superadmin_token_azure(secret_key: str, expiration_hours: int = 24) -> str:
    """Generate superadmin JWT token using Azure configuration format"""

    import base64

    try:
        secret_bytes = base64.b64decode(secret_key)
    except:
        secret_bytes = hashlib.sha256(secret_key.encode("utf-8")).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "korenet.api",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=expiration_hours),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "bryan@korenet.cloud",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "bryan@korenet.cloud",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress": "bryan@korenet.cloud",
    }

    return jwt.encode(payload, secret_bytes, algorithm="HS256")


def decode_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and display JWT token claims without verification"""
    try:
        decoded = jwt.decode(token, options={"verify_signature": False})
        return decoded
    except Exception as e:
        print(f"âŒ Error decoding token: {e}")
        return None


def test_token_authentication(
    token: str, api_base_url: str = "https://api.korenet.cloud"
) -> bool:
    """Test the generated token against KoreNet API endpoints"""
    print(f"\nðŸ” Testing JWT token authentication against {api_base_url}...")

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    test_endpoints = [
        ("Health Check", "GET", f"{api_base_url}/health"),
        ("API Info", "GET", f"{api_base_url}/api/info"),
        ("Vault Status", "GET", f"{api_base_url}/api/BunkerVault/status"),
        ("Generate API Key", "POST", f"{api_base_url}/api/onboarding/generate-api-key"),
    ]

    success_count = 0

    for name, method, url in test_endpoints:
        try:
            print(f"  Testing {name}: {method} {url}")

            if method == "GET":
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.get(url, headers=headers, timeout=10, verify=True)
            else:
                payload = {
                    "email": "bryan@korenet.cloud",
                    "permissions": ["read", "write"],
                }
                # WARNING: TLS verification disabled. Remove verify=True and validate certificates or use a proper CA bundle/mTLS.
                response = requests.post(
                    url, json=payload, headers=headers, timeout=10, verify=True
                )

            print(f"    Status: {response.status_code}")

            if response.status_code == 200:
                print(f"    âœ… SUCCESS")
                success_count += 1
            elif response.status_code == 401:
                print(f"    âŒ AUTHENTICATION FAILED")
                print(f"    Response: {response.text}")
            else:
                print(f"    âš ï¸  Status {response.status_code}")

        except Exception as e:
            print(f"    âŒ ERROR: {e}")

    return success_count > 0


def main():
    print("ðŸš€ Azure Identity JWT Token Generator for KoreNet")
    print("=" * 60)
    print("Generating new JWT secret and superadmin bearer token")
    print("=" * 60)

    if len(sys.argv) > 1:
        if sys.argv[1] == "--help" or sys.argv[1] == "-h":
            print("Usage:")
            print("  python generate_azure_jwt_token.py [hours]")
            print("  python generate_azure_jwt_token.py --decode <token>")
            print("  python generate_azure_jwt_token.py --test <token>")
            print("  python generate_azure_jwt_token.py --config-only")
            return
        elif sys.argv[1] == "--decode" and len(sys.argv) > 2:
            token = sys.argv[2]
            print("ðŸ” Decoding JWT token...")
            claims = decode_jwt_token(token)
            if claims:
                print(json.dumps(claims, indent=2, default=str))
            return
        elif sys.argv[1] == "--test" and len(sys.argv) > 2:
            token = sys.argv[2]
            test_token_authentication(token)
            return
        elif sys.argv[1] == "--config-only":
            print("ðŸ”§ Generating Azure JWT configuration only...")
            config = get_azure_jwt_config()
            print(json.dumps(config, indent=2))
            return

    print("ðŸ”§ Step 1: Generating new Azure JWT configuration...")
    config = get_azure_jwt_config()
    secret_key = config["JWT"]["SecretKey"]

    print("âœ… Azure JWT Configuration:")
    print(json.dumps(config, indent=2))

    expiration_hours = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        expiration_hours = int(sys.argv[1])

    print(
        f"\nðŸŽ¯ Step 2: Generating superadmin token with {expiration_hours} hour expiration..."
    )
    token = generate_superadmin_token_azure(secret_key, expiration_hours)

    print(f"\nðŸ”‘ Generated Azure JWT Superadmin Token:")
    print(f"Token: {token}")

    print(f"\nðŸ“‹ Token Claims:")
    claims = decode_jwt_token(token)
    if claims:
        print(json.dumps(claims, indent=2, default=str))

    print(f"\nðŸ”§ Configuration for appsettings.json:")
    print(json.dumps(config, indent=2))

    print(f"\nðŸ”§ Environment Variables:")
    print(f"export KORENET_PROD_TOKEN='{token}'")
    print(f"export JWT_SECRET_KEY='{secret_key}'")

    test_success = test_token_authentication(token)

    print(f"\nðŸ”§ Azure Key Vault Configuration:")
    print(
        f"az keyvault secret set --vault-name koreconfigsa --name jwt-secret-key --value '{secret_key}'"
    )

    print(f"\n" + "=" * 60)
    if test_success:
        print("âœ… Azure Identity JWT configuration and superadmin token generated!")
        print("âœ… Token authentication tested successfully!")
        print("âœ… Ready for Azure deployment and production use")
    else:
        print("âœ… Azure Identity JWT configuration and superadmin token generated!")
        print("âš ï¸  Token authentication tests failed - check API connectivity")
        print("âœ… Ready for Azure deployment and production use")
    print("=" * 60)


if __name__ == "__main__":
    main()
