#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Production JWT resolution for KoreNet API (AKS secret + kid header)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import time
from typing import Optional, Tuple

try:
    import jwt as pyjwt
except ImportError:
    pyjwt = None  # type: ignore

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"


def jwt_secret_key_bytes(secret: str) -> bytes:
    """Match Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes."""
    if secret.startswith("base64:"):
        return base64.b64decode(secret[7:])
    return secret.encode("utf-8")


def _derive_key_id(secret: str) -> str:
    key_bytes = jwt_secret_key_bytes(secret)
    sha = hashlib.sha256(key_bytes).digest()
    kid = base64.b64encode(sha[:8]).decode()
    return kid.replace("+", "-").replace("/", "_").rstrip("=")


def _kubectl_jwt_secret(namespaces: tuple[str, ...] = ("korenet", "default")) -> str:
    key_candidates = ("JWT__SecretKey", "jwt-secret-key", "JWT_SECRET_KEY", "jwt-secret")
    for ns in namespaces:
        try:
            proc = subprocess.run(
                ["kubectl", "get", "secret", "korenet-secrets", "-n", ns, "-o", "json"],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if proc.returncode != 0:
                continue
            data = json.loads(proc.stdout).get("data") or {}
            for key in key_candidates:
                raw_b64 = data.get(key)
                if not raw_b64:
                    continue
                val = base64.b64decode(raw_b64).decode("utf-8").strip()
                if val:
                    return val
        except Exception:
            continue
    return ""


def _kv_secret(name: str) -> str:
    az = os.environ.get("AZURE_CLI_PATH", r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd")
    if not os.path.isfile(az):
        az = "az"
    try:
        proc = subprocess.run(
            [az, "keyvault", "secret", "show", "--vault-name", "koreconfigsa", "--name", name, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if proc.returncode == 0:
            return (json.loads(proc.stdout).get("value") or "").strip()
    except Exception:
        pass
    return ""


def resolve_production_jwt_secret() -> Tuple[str, str]:
    """Return (secret, source_label). Never logs secret."""
    for env_name in ("KORENET_JWT_SECRET", "JWT__SecretKey", "JWT_SECRET_KEY", "JWT_SECRET"):
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val, env_name

    k8s = _kubectl_jwt_secret()
    if k8s:
        return k8s, "kubectl:korenet-secrets/JWT__SecretKey"

    for kv_name in ("KORENET-JWT-SECRET", "JWT--SecretKey", "JWT-SECRET-KEY", "jwt-secret"):
        val = _kv_secret(kv_name)
        if val:
            return val, f"kv:{kv_name}"

    raise RuntimeError(
        "KORENET_JWT_SECRET unavailable from env, kubectl korenet-secrets, or Key Vault "
        "koreconfigsa. Refusing default fallback — prior literal retired 2026-10-24 "
        "(see RB-KRN-JWT-SECRET-ROTATION-001)."
    )


def generate_production_jwt(
    secret: Optional[str] = None,
    *,
    hours_valid: int = 24,
    email: str = "bryan@korenet.cloud",
) -> str:
    if pyjwt is None:
        raise RuntimeError("PyJWT required for production JWT generation")
    sec = (secret or resolve_production_jwt_secret()[0]).strip()
    kid = _derive_key_id(sec)
    now = int(time.time())
    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": now + hours_valid * 3600,
        "iat": now,
        "sub": email,
        "email": email,
        "name": "Bryan Maiden",
        "username": email,
        "role": "superadmin",
        "roles": (
            "superadmin,korevault.write,transfers.read,transfers.write,"
            "pdf.view,korevault.read,ledger.sync,blockchain:production"
        ),
        "permissions": "vault:create,vault:read,vault:update,transfer:execute,admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }
    return pyjwt.encode(payload, jwt_secret_key_bytes(sec), algorithm="HS256", headers={"kid": kid})


def fetch_superadmin_token_from_api(
    *,
    api_base: str = "https://api.korenet.cloud",
    email: str = "bryan@korenet.cloud",
    password: Optional[str] = None,
) -> Tuple[str, str]:
    """Obtain a C#-signed superadmin JWT via POST /api/auth/superadmin/token."""
    import urllib.error
    import urllib.request

    pwd = (password or os.environ.get("KORENET_ADMIN_PASSWORD") or "").strip()
    if not pwd:
        return "", "api-login:no-password"
    body = json.dumps({"email": email, "password": pwd}).encode("utf-8")
    req = urllib.request.Request(
        f"{api_base.rstrip('/')}/api/auth/superadmin/token",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return "", f"api-login:http-{exc.code}"
    except Exception:
        return "", "api-login:error"
    token = (
        data.get("token")
        or data.get("access_token")
        or data.get("jwt")
        or (data.get("data") or {}).get("token")
    )
    if isinstance(token, str) and token.count(".") == 2:
        return token, "api:/api/auth/superadmin/token"
    return "", "api-login:no-token"


def resolve_production_bearer() -> Tuple[str, str]:
    """Return (bearer_token, source_label). Prefers fresh JWT from AKS secret."""
    for env_name in ("KORENET_PROD_TOKEN", "JWT_BEARER"):
        raw = (os.environ.get(env_name) or "").strip()
        if raw.count(".") == 2:
            return raw, env_name

    secret, src = resolve_production_jwt_secret()
    os.environ["KORENET_JWT_SECRET"] = secret
    generated = generate_production_jwt(secret)
    return generated, f"generated:{src}"
