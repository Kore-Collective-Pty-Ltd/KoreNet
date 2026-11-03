#!/usr/bin/env python3
"""
korenet_cluster_keys.py — shared credential + signing helpers for KoreNet runbooks.

Solves the zero-trust problem properly: instead of guessing keys from the outside,
the runbook resolves the SAME secret material the deployed services use, either
from the process env (when running in-cluster) or from the cluster secret store
via kubectl (when running from an authorized operator workstation).

Never prints secret values. All secrets resolved lazily and held in memory only.

LICK signature contract (matches korenet_infrastructure/api/app.py):
  HMAC_SHA256(key, f"{ts}.{nonce}.{canonical_json_body}")
  headers: X-KoreNet-LICK-Signature / X-KoreNet-Timestamp / X-KoreNet-Nonce

JWT contract (.NET services, Common.Fabric/Auth/JwtValidationOptions.cs):
  iss=korenet.cloud, aud=api.korenet.cloud, exp required, HS256, kid bypassed.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from typing import Any, Dict, Optional

DEFAULT_CONTEXT = os.environ.get("KORENET_K8S_CONTEXT", "akskoreneet")
DEFAULT_NAMESPACE = os.environ.get("KORENET_K8S_NAMESPACE", "korenet")
DEFAULT_SECRET = os.environ.get("KORENET_SECRET_NAME", "korenet-secrets")

# key names tried in order when resolving from the cluster secret
LICK_KEY_NAMES = (
    "KORE_LICK_HMAC_KEY",
    "KORE-LICK-HMAC-KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "UNIVERSAL-LICK-HMAC-KEY",
    "LICK_HMAC_KEY",
    "LICK-HMAC-KEY",
    "LICK_HMAC_SECRET",
    "LICK__HmacKey",
)
JWT_KEY_NAMES = (
    "JWT__SecretKey",
    "jwt-secret",
    "JWT_SECRET_KEY",
    "KORENET_JWT_SECRET",
    "KORENET-PROD-TOKEN",  # raw bearer, not a key — handled separately
    "JWT-BEARER",
)


def _env_or_secret(name: str) -> Optional[str]:
    """Env first (in-cluster), then the k8s secret store."""
    v = os.environ.get(name)
    if v:
        return v
    store = cluster_secrets()
    return store.get(name)


_secret_cache: Optional[Dict[str, str]] = None


def cluster_secrets(context: str = DEFAULT_CONTEXT,
                    namespace: str = DEFAULT_NAMESPACE,
                    secret: str = DEFAULT_SECRET) -> Dict[str, str]:
    """Fetch the korenet-secrets secret data decoded. Cached per process."""
    global _secret_cache
    if _secret_cache is not None:
        return _secret_cache
    try:
        raw = subprocess.run(
            ["kubectl", "--context", context, "-n", namespace,
             "get", "secret", secret, "-o", "json"],
            capture_output=True, text=True, timeout=30,
        ).stdout
        data = json.loads(raw).get("data", {})
        _secret_cache = {
            k: base64.b64decode(v).decode("utf-8", "replace") for k, v in data.items()
        }
    except Exception:
        _secret_cache = {}
    return _secret_cache


def kv_secret(name: str, vault: str = "koreconfigsa") -> Optional[str]:
    """Resolve a secret from Azure Key Vault via the operator's az session.
    Never prints the value; returns None on any failure."""
    az = os.environ.get("AZ_CMD", "az")
    for exe in (az, "az.cmd",
                r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"):
        try:
            r = subprocess.run(
                [exe, "keyvault", "secret", "show", "--vault-name", vault,
                 "--name", name, "--query", "value", "-o", "tsv"],
                capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        except FileNotFoundError:
            continue
        except Exception:
            return None
    return None


def resolve_lick_key() -> Optional[str]:
    for name in LICK_KEY_NAMES:
        v = _env_or_secret(name)
        if v:
            return v
    return None


def resolve_jwt_key() -> Optional[str]:
    for name in ("JWT__SecretKey", "jwt-secret", "JWT_SECRET_KEY",
                 "KORENET_JWT_SECRET", "JWT_SECRET"):
        v = _env_or_secret(name)
        if v:
            return v
    return None


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def mint_jwt(sub: str = "runbook-executor",
             scope: str = "settlement:execute transfers:write vaults:write rails:execute",
             ttl_seconds: int = 3600,
             key: Optional[str] = None) -> str:
    """Mint an HS256 JWT accepted by .NET services (iss/aud/exp enforced)."""
    key = key or resolve_jwt_key()
    if not key:
        raise RuntimeError("no JWT signing key resolvable from env or cluster secret")
    h = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    p = _b64url(json.dumps({
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "sub": sub,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl_seconds,
        "scope": scope,
        "roles": ["superadmin"],
    }).encode())
    sig = _b64url(hmac.new(key.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{sig}"


def lick_headers(body: Dict[str, Any] | bytes | str,
                 key: Optional[str] = None) -> Dict[str, str]:
    """Produce LICK signature headers for a JSON body.

    Canonical form: compact JSON (separators) — the same form the verifier
    recomputes from the raw body bytes.
    """
    key = key or resolve_lick_key()
    if not key:
        raise RuntimeError("no LICK key resolvable from env or cluster secret")
    if isinstance(body, dict):
        body_str = json.dumps(body, separators=(",", ":"), default=str)
    elif isinstance(body, bytes):
        body_str = body.decode()
    else:
        body_str = body
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    sig = hmac.new(
        key.encode("utf-8"),
        f"{ts}.{nonce}.{body_str}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "X-KoreNet-LICK-Signature": sig,
        "X-KoreNet-Timestamp": ts,
        "X-KoreNet-Nonce": nonce,
        "Content-Type": "application/json",
    }


def auth_headers(body: Optional[Dict[str, Any]] = None,
                 sub: str = "runbook-executor",
                 scope: str = "settlement:execute transfers:write vaults:write") -> Dict[str, str]:
    """JWT bearer + LICK signature + correlation id — full zero-trust envelope."""
    hdrs = {"Authorization": f"Bearer {mint_jwt(sub=sub, scope=scope)}"}
    if body is not None:
        hdrs.update(lick_headers(body))
    return hdrs
