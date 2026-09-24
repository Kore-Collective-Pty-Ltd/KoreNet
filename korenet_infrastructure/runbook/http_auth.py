"""Bearer token resolution for sovereign runbook HTTP calls."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
from typing import Optional


def _jwt_key_bytes(secret: str) -> bytes:
    if secret.startswith("base64:"):
        return base64.b64decode(secret[len("base64:") :])
    return secret.encode("utf-8")


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _derive_key_id(secret: str) -> str:
    return _b64url(hashlib.sha256(_jwt_key_bytes(secret)).digest()[:8])


def mint_service_jwt() -> str:
    secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("JWT__SecretKey")
        or os.getenv("JwtValidation__SecretKey")
        or os.getenv("JWT_SECRET")
    )
    if not secret:
        raise RuntimeError(
            "No JWT secret in environment. Set JWT__SecretKey or KORENET_API_BEARER_TOKEN."
        )
    issuer = os.getenv("JwtValidation__Issuer") or os.getenv("JWT__Issuer") or "korenet.cloud"
    audience = os.getenv("JwtValidation__Audience") or os.getenv("JWT__Audience") or "api.korenet.cloud"
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT", "kid": _derive_key_id(secret)}
    payload = {
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "runbook-service",
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "runbook-service",
        "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
        "service": "runbook-executor",
        "auth_time": str(now),
        "iat": now,
        "nbf": now,
        "exp": now + 3600,
        "iss": issuer,
        "aud": audience,
    }
    signing_input = (
        f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64url(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    signature = hmac.new(
        _jwt_key_bytes(secret), signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{signing_input}.{_b64url(signature)}"


def resolve_bearer_token(explicit: Optional[str] = None) -> str | None:
    if explicit and explicit.strip():
        return explicit.strip()
    for env_name in (
        "PNR_BEARER_TOKEN",
        "SENTINEL_BEARER",
        "PNR_PREFLIGHT_TOKEN",
        "JWT_BEARER",
        "KORENET_API_BEARER_TOKEN",
        "KORENET_BEARER_TOKEN",
        "ARMING_BEARER_TOKEN",
    ):
        bearer = os.getenv(env_name)
        if bearer and bearer.strip():
            return bearer.strip()
    try:
        return mint_service_jwt()
    except RuntimeError:
        return None


def _decode_k8s_secret_value(raw_b64: str) -> str:
    return base64.b64decode(raw_b64.strip()).decode("utf-8")


def load_crm_service_secret_from_k8s(
    *,
    secret_name: str = "korenet-secrets",
    namespace: str | None = None,
) -> str | None:
    """Load live CRM service key from cluster (Key Vault CRM-API-KEY may be stale)."""
    ns = (namespace or os.getenv("KORENET_K8S_NAMESPACE") or "default").strip()
    for key in ("KORENET_SERVICE_SECRET", "CRM_API_KEY"):
        try:
            proc = subprocess.run(
                [
                    "kubectl",
                    "get",
                    "secret",
                    secret_name,
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return _decode_k8s_secret_value(proc.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
    return None


def resolve_crm_service_secret() -> str | None:
    for env_name in (
        "KORENET_SERVICE_SECRET",
        "CRM_API_KEY",
        "KORENET_SERVICE_KEY",
        "CRM_SERVICE_SECRET",
    ):
        raw = (os.getenv(env_name) or "").strip()
        if raw:
            return raw
    return load_crm_service_secret_from_k8s()


def crm_service_headers() -> dict[str, str]:
    """CRM portal auth — service key only (no Bearer; SENTINEL JWT is rejected)."""
    secret = resolve_crm_service_secret()
    if not secret:
        return {}
    return {
        "X-KoreNet-Service-Key": secret,
        "X-API-Key": secret,
    }


def auth_headers(explicit: Optional[str] = None) -> dict[str, str]:
    """Authorization headers for PNR / KoreNet ops endpoints.

    KoreOps.PNR.Module PnrSentinelAuthAttribute accepts:
    - Authorization: Bearer <SENTINEL_BEARER>
    - X-API-Key: <CRM_API_KEY>
    - JWT with permission claim sentinel.admin
    """
    headers: dict[str, str] = {}
    token = resolve_bearer_token(explicit)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    api_key = (os.getenv("CRM_API_KEY") or "").strip()
    if api_key and "Authorization" not in headers:
        headers["X-API-Key"] = api_key
    return headers
