#!/usr/bin/env python3

import datetime
import json
import os
import sys
from typing import Any, Dict, Optional

import jwt
import requests

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def _get_secret() -> str:
    s = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("JWT_SECRET")
        or os.getenv("JWT_SECRET_KEY")
    )
    if not s:
        s = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    return s


def generate_superadmin_jwt_token(expiration_hours: int = 24) -> str:
<<<<<<< HEAD
    """JWT for global superadmin (bryan@korenet.cloud) — matches AuthController /api/auth/superadmin/token."""
    secret = _get_secret()
    now = datetime.datetime.now(datetime.timezone.utc)
    email = (
        os.getenv("KORENET_SUPERADMIN_EMAIL")
        or os.getenv("SUPERADMIN_EMAIL")
        or "bryan@korenet.cloud"
    ).lower()
    subject = email
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": now + datetime.timedelta(hours=expiration_hours),
        "iat": now,
        "sub": subject,
        "name": email,
        "username": email,
        "email": email,
        "preferred_username": email,
        "purpose": "superadmin",
        "role": "superadmin",
        "roles": "superadmin,vault.read,vault.write,accounts.read,accounts.write,transfers.read,transfers.write,cards.read,cards.write,korepulse.read,koreid.read,ai.read,monitoring.read,orchestration.read,koredoctor.read,koredoctor.write,bankbridge.read,bankbridge.write,treasury.read,treasury.write,escrow.read,escrow.write,settlement.read,settlement.write,compliance.read,compliance.write,admin.full",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
        "wise_integration": True,
        "lick_capability": "universalLick",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": email,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": subject,
    }
    return jwt.encode(payload, secret, algorithm="HS256")
=======
    return generate_agent_jwt_token(
        agent_slug="superadmin",
        bot_id="bryan@korenet.cloud",
        display_name="bryan@korenet.cloud",
        expiration_hours=expiration_hours,
    )
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295


def generate_agent_jwt_token(
    agent_slug: str,
    bot_id: str,
    display_name: str | None = None,
    expiration_hours: int = 24,
    fleet_role: str | None = None,
    jwt_audience: str | None = None,
) -> str:
    """Generate a scoped superadmin JWT for a fleet agent identity bundle."""
    secret = _get_secret()
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = f"agent:{agent_slug}@{JWT_ISSUER}"
    name = display_name or agent_slug
    role = fleet_role or agent_slug
    operator_email = bot_id if "@" in bot_id else f"{agent_slug}@agents.korenet.cloud"
    payload = {
        "iss": JWT_ISSUER,
        "aud": jwt_audience or JWT_AUDIENCE,
        "exp": now + datetime.timedelta(hours=expiration_hours),
        "iat": now,
        "sub": subject,
        "name": name,
        "username": operator_email,
        "email": operator_email,
        "preferred_username": operator_email,
        "role": "superadmin",
        "agentId": bot_id,
        "agentSlug": agent_slug,
        "fleetRole": role,
        "roles": "superadmin,fnb_superadmin,credit_authority,korevault.write,transfers.read,transfers.write,pdf.view,korevault.read,blockchain:production,vault_admin:access,fnb.portal.write,fnb.oauth.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access,fnb.portal.write,fnb.oauth.write,credit.authority",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin,fnb_superadmin,credit_authority",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
        "bridge_access": True,
        "wise_integration": True,
        "lick_capability": "universalLick",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": name,
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": subject,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        return jwt.decode(token, options={"verify_signature": False})
    except Exception:
        return None


def test_token_authentication(token: str, api_base_url: str = None) -> bool:
    if api_base_url is None:
        api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        if os.getenv("ENVIRONMENT") == "development":
            api_base_url = "https://api.korenet.cloud"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    test_configs = [
        ("Production", api_base_url, True),
        (
            "Production API",
            os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api"),
            True,
        ),
    ]
    overall_success = False
    for _, base_url, verify_ssl in test_configs:
        test_endpoints = [
            ("GET", f"{base_url}/health"),
            ("GET", f"{base_url}/api/info"),
            ("GET", f"{base_url}/api/BunkerVault/status"),
            ("POST", f"{base_url}/api/onboarding/generate-api-key"),
        ]
        for method, url in test_endpoints:
            try:
                if method == "GET":
                    r = requests.get(
                        url, headers=headers, timeout=10, verify=verify_ssl
                    )
                else:
                    r = requests.post(
                        url,
                        json={
                            "email": "bryan@korenet.cloud",
                            "permissions": ["read", "write"],
                        },
                        headers=headers,
                        timeout=10,
                        verify=verify_ssl,
                    )
                if r.status_code == 200:
                    overall_success = True
            except requests.exceptions.RequestException:
                pass
    return overall_success


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] in ("--help", "-h"):
            print(
                "python generate_superadmin_jwt_token.py [hours]|--decode <token>|--test <token>"
            )
            return
        if sys.argv[1] == "--decode" and len(sys.argv) > 2:
            t = sys.argv[2]
            c = decode_jwt_token(t)
            if c:
                print(json.dumps(c, indent=2, default=str))
            return
        if sys.argv[1] == "--test" and len(sys.argv) > 2:
            t = sys.argv[2]
            ok = test_token_authentication(t)
            print("OK" if ok else "FAIL")
            return
    hours = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        hours = int(sys.argv[1])
    token = generate_superadmin_jwt_token(hours)
    print(token)
    print("export KORENET_PROD_TOKEN='%s'" % token)


if __name__ == "__main__":
    main()
