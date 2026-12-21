#!/usr/bin/env python3
"""
KoreNet Authentication Module
Centralized authentication for Azure Key Vault, JWT tokens, and LICK HMAC signatures
"""

import os
import sys
import hmac
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

try:
    import jwt
    from azure.identity import ClientSecretCredential, DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient
except ImportError:
    print(
        "❌ Required packages not installed. Please run: pip install pyjwt azure-identity azure-keyvault-secrets"
    )
    sys.exit(1)


class KoreNetAuth:
    """Centralized authentication for KoreNet operations"""

    def __init__(self, key_vault_name: str = "koreconfigsa"):
        self.key_vault_name = key_vault_name
        self.key_vault_url = f"https://{key_vault_name}.vault.azure.net"
        self.jwt_token: Optional[str] = None
        self.lick_hmac_key: Optional[str] = None
        self.cert_thumbprint: Optional[str] = None

        self.credential = self._get_azure_credential()

    def _get_azure_credential(self):
        """Get Azure credential from service principal or default"""
        client_id = os.getenv("AZURE_CLIENT_ID")
        client_secret = os.getenv("AZURE_CLIENT_SECRET")
        tenant_id = os.getenv("AZURE_TENANT_ID")

        if client_id and client_secret and tenant_id:
            print(f"✅ Using service principal authentication")
            return ClientSecretCredential(
                tenant_id=tenant_id, client_id=client_id, client_secret=client_secret
            )
        else:
            print(f"⚠️  Service principal not configured, using DefaultAzureCredential")
            return DefaultAzureCredential()

    def get_jwt_token(self, force_refresh: bool = False) -> str:
        """Get JWT token from environment, Azure Key Vault, or generate new one"""
        if self.jwt_token and not force_refresh:
            return self.jwt_token

        env_token = os.getenv("KORENET_PROD_TOKEN")
        if env_token:
            print("✅ Using JWT token from KORENET_PROD_TOKEN environment variable")
            self.jwt_token = env_token
            return self.jwt_token

        try:
            secret_client = SecretClient(
                vault_url=self.key_vault_url, credential=self.credential
            )

            secret_names = [
                "JWT-API-KEY",
                "JWT-SECRET-KEY",
                "jwt-secret",
                "JWT__SecretKey",
            ]
            jwt_secret = None

            for secret_name in secret_names:
                try:
                    secret = secret_client.get_secret(secret_name)
                    jwt_secret = secret.value
                    print(f"✅ Retrieved JWT secret from Azure Key Vault")
                    break
                except Exception:
                    continue

            if jwt_secret:
                payload = {
                    "sub": "korenet-orchestrator",
                    "name": "KoreNet Global Vault Orchestrator",
                    "email": "orchestrator@korenet.cloud",
                    "role": "superadmin",
                    "scopes": [
                        "korevault.write",
                        "transfers.read",
                        "transfers.write",
                        "blockchain:production",
                        "vault_admin:access",
                        "institutional:write",
                        "compliance:read",
                        "ull:broadcast",
                    ],
                    "iss": "korenet.cloud",
                    "aud": "api.korenet.cloud",
                    "iat": datetime.now(timezone.utc),
                    "exp": datetime.now(timezone.utc) + timedelta(hours=24),
                }

                self.jwt_token = jwt.encode(payload, jwt_secret, algorithm="HS256")
                print("✅ Generated superadmin JWT token with enhanced permissions")
                return self.jwt_token
            else:
                raise Exception("Could not retrieve JWT secret from Azure Key Vault")

        except Exception as e:
            print(f"⚠️  Could not retrieve JWT from Azure Key Vault: {e}")
            raise Exception(
                "JWT token required - please set KORENET_PROD_TOKEN environment variable or configure Azure Key Vault access"
            )

    def get_lick_hmac_key(self) -> str:
        """Get LICK HMAC key from Azure Key Vault"""
        if self.lick_hmac_key:
            return self.lick_hmac_key

        try:
            secret_client = SecretClient(
                vault_url=self.key_vault_url, credential=self.credential
            )
            secret = secret_client.get_secret("KORE-LICK-HMAC-KEY")
            self.lick_hmac_key = secret.value
            print("✅ Retrieved LICK HMAC key from Azure Key Vault")
            return self.lick_hmac_key
        except Exception as e:
            print(f"⚠️  Could not retrieve LICK HMAC key: {e}")
            return None

    def generate_lick_signature(self, payload: Dict[str, Any]) -> str:
        """Generate LICK HMAC signature for high-value operations"""
        if not self.lick_hmac_key:
            self.get_lick_hmac_key()

        if not self.lick_hmac_key:
            return None

        payload_str = json.dumps(payload, sort_keys=True)
        signature = hmac.new(
            self.lick_hmac_key.encode(), payload_str.encode(), hashlib.sha256
        ).hexdigest()

        return signature

    def get_auth_headers(
        self, payload: Optional[Dict[str, Any]] = None, use_lick: bool = False
    ) -> Dict[str, str]:
        """Get authentication headers for API requests"""
        headers = {
            "Authorization": f"Bearer {self.get_jwt_token()}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "global-vault-orchestrator/v1.0",
        }

        if use_lick and payload:
            lick_signature = self.generate_lick_signature(payload)
            if lick_signature:
                headers["X-LICK-Signature"] = lick_signature

        if self.cert_thumbprint:
            headers["X-Cert-Thumbprint"] = self.cert_thumbprint

        return headers

    def test_authentication(
        self, api_base_url: str = "https://api.korenet.cloud"
    ) -> bool:
        """Test authentication with a simple API call"""
        import requests

        try:
            headers = self.get_auth_headers()
            response = requests.get(
                f"{api_base_url}/api/vault/all", headers=headers, timeout=10
            )

            if response.status_code == 200:
                print(f"✅ Authentication successful - API accessible")
                return True
            elif response.status_code == 401 or response.status_code == 403:
                print(f"❌ Authentication failed - Status {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return False
            else:
                print(f"⚠️  Unexpected response - Status {response.status_code}")
                return False

        except Exception as e:
            print(f"❌ Authentication test failed: {e}")
            return False


# ---------------------------------------------------------------------------
# Service-key auth helpers + register_auth
# Shimmed from services/shared/korenet_auth.py so tests that import from the
# repo-root korenet_auth (via sys.path) get the full implementation.
# ---------------------------------------------------------------------------
import os as _os


def _configured_service_keys(primary: str = "") -> list:
    """All valid service/API keys (env + optional primary)."""
    keys: list = []
    for var in (
        "KORENET_SERVICE_SECRET",
        "CRM_API_KEY",
        "CRM_SERVICE_SECRET",
        "PAYROLL_CRM_API_KEY",
    ):
        v = _os.environ.get(var, "").strip()
        if v:
            keys.append(v)
    for raw in (_os.environ.get("CRM_SERVICE_API_KEYS", ""),):
        keys.extend(k.strip() for k in raw.split(",") if k.strip())
    if primary:
        keys.append(primary)
    return keys


def _validate_service_key(provided: str, expected: str = "") -> bool:
    """Return True if *provided* matches any configured service key."""
    import hmac as _hmac

    provided = (provided or "").strip()
    if not provided:
        return False
    for key in _configured_service_keys(expected):
        try:
            if _hmac.compare_digest(provided.encode(), key.encode()):
                return True
        except Exception:
            pass
    return False


def register_auth(app, service_name: str = "KoreNet") -> None:
    """
    Register service-key authentication on a Flask app.

    Adds a before_request guard that enforces ``X-API-Key`` header validation
    for routes under ``/api/``.  A missing or invalid key returns 401.
    Exempt: ``/api/v1/health``, ``/health``, ``/ready``, static, auth endpoints.
    """
    EXEMPT_PREFIXES = ("/health", "/ready", "/static", "/auth", "/favicon")
    API_PREFIX = "/api/"

    @app.before_request
    def _enforce_service_key():
        from flask import request, jsonify  # type: ignore

        path = request.path
        if not path.startswith(API_PREFIX):
            return None
        for pfx in EXEMPT_PREFIXES:
            if path.startswith(pfx):
                return None

        provided = (
            request.headers.get("X-API-Key")
            or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        )
        if not _validate_service_key(provided):
            return jsonify({"error": "unauthorized", "service": service_name}), 401
        return None


def require_role(*roles: str):
    """Decorator: require the authenticated user to have one of the given roles.

    Mirrors ``services/shared/korenet_auth.require_role`` so imports from the
    repo-root shim resolve identically (the shim previously exported
    ``register_auth`` but not ``require_role``, breaking any consumer that
    imported both). Fail-closed: no authenticated user in the request
    context/session => 401; an authenticated user lacking every required role
    => 403.
    """
    from functools import wraps

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            from flask import g, session, jsonify  # type: ignore

            user = getattr(g, "_auth_user", None) or session.get("user")
            if not user:
                return jsonify({"error": "unauthorized"}), 401
            user_roles = set(user.get("roles", []))
            if not user_roles.intersection(set(roles)):
                return (
                    jsonify({"error": "forbidden", "required_roles": list(roles)}),
                    403,
                )
            return f(*args, **kwargs)

        return wrapper

    return decorator


def main():
    """Test authentication module"""
    print("=" * 80)
    print("🔐 KORENET AUTHENTICATION MODULE TEST")
    print("=" * 80)

    auth = KoreNetAuth()

    print("\n📋 Testing JWT token retrieval...")
    try:
        token = auth.get_jwt_token()
        print(f"✅ JWT Token: {token[:50]}...")
    except Exception as e:
        print(f"❌ Failed: {e}")
        return 1

    print("\n📋 Testing LICK HMAC key retrieval...")
    try:
        lick_key = auth.get_lick_hmac_key()
        if lick_key:
            print(f"✅ LICK Key: {lick_key[:20]}...")
        else:
            print("⚠️  LICK key not available (optional)")
    except Exception as e:
        print(f"⚠️  LICK key retrieval failed: {e}")

    print("\n📋 Testing API authentication...")
    if auth.test_authentication():
        print("\n✅ Authentication module working correctly!")
        return 0
    else:
        print("\n❌ Authentication test failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
