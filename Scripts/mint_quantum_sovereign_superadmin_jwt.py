#!/usr/bin/env python3
"""Mint a KoreNet **quantum-sovereign superadmin** JWT.

Doctrine (non-negotiable):
  * The signing key is NEVER hardcoded. It is resolved at runtime from an
    operator-controlled source (Key Vault, a file, or an environment variable)
    and the script FAILS CLOSED if no key is available — it never fabricates one.
  * The secret value is never printed or logged.
  * The token carries the uniform fleet identity contract from AGENTS.md:
    issuer ``https://auth.korenet.cloud``, audience ``korenet-fleet`` (plus the
    live API audience ``api.korenet.cloud`` so the same token validates against
    the running KoreNet API), ``roles:[superadmin]`` and
    ``sovereigntyTier: quantum-sovereign``. Authority is an identity claim only;
    it does NOT bypass the runbook state-change gate (confirmation phrase + PNR
    preflight remain mandatory, fail-closed).

Algorithms:
  * HS256 (default) — matches the live KoreNet API, which validates HS256 with
    ``JWT-SECRET-KEY``. Pure standard library (no third-party dependency).
  * RS256 — doctrine target. Requires an RSA private key PEM (``--rsa-private-key-file``)
    and the ``cryptography`` package.

Key resolution order (first hit wins), all operator-supplied, never fabricated:
  1. ``--secret-file <path>``            (HS256 raw secret)
  2. ``--from-keyvault <vault-name>``    (HS256 secret ``--kv-secret-name``, default JWT-SECRET-KEY, via ``az``)
  3. env ``KORENET_JWT_SECRET`` / ``JWT__SecretKey`` / ``JWT_SECRET_KEY``  (HS256)
  4. ``--rsa-private-key-file <path>``   (RS256)

Usage examples:
  # HS256 from Key Vault (operator has az login + KV get on koreconfigsa)
  python Scripts/mint_quantum_sovereign_superadmin_jwt.py --from-keyvault koreconfigsa

  # HS256 from an env var already exported in the operator's own shell
  python Scripts/mint_quantum_sovereign_superadmin_jwt.py

  # RS256 with an operator-held RSA private key
  python Scripts/mint_quantum_sovereign_superadmin_jwt.py --alg RS256 \
      --rsa-private-key-file C:\\secure\\korenet-jwt-signing.pem
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from typing import Optional

DEFAULT_ISSUER = "https://auth.korenet.cloud"
FLEET_AUDIENCE = "korenet-fleet"
API_AUDIENCE = "api.korenet.cloud"
DEFAULT_PRINCIPAL = "bryan@korenet.cloud"
DEFAULT_TTL_SECONDS = 15 * 60  # short-lived by default

_ENV_SECRET_VARS = ("KORENET_JWT_SECRET", "JWT__SecretKey", "JWT_SECRET_KEY")


class SigningKeyUnavailable(RuntimeError):
    """Raised when no signing key can be resolved (fail closed — never fabricate)."""


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def build_claims(
    *,
    principal: str = DEFAULT_PRINCIPAL,
    issuer: str = DEFAULT_ISSUER,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    now: Optional[int] = None,
) -> dict:
    """Build the quantum-sovereign superadmin claim set (AGENTS.md contract)."""
    if ttl_seconds < 1:
        raise ValueError("ttl_seconds must be >= 1")
    issued = int(now if now is not None else time.time())
    return {
        "iss": issuer,
        # Array audience: validates against both the fleet contract and the live API.
        "aud": [FLEET_AUDIENCE, API_AUDIENCE],
        "sub": principal,
        "email": principal,
        "iat": issued,
        "nbf": issued,
        "exp": issued + int(ttl_seconds),
        "jti": uuid.uuid4().hex,
        # Superadmin identity — matches AgentPostureController's role/purpose checks.
        "role": "superadmin",
        "roles": ["superadmin"],
        "purpose": "superadmin",
        "authority": "superadmin",
        "scope": "universal",
        # Uniform quantum-sovereign posture.
        "sovereigntyTier": "quantum-sovereign",
        "tier": "quantum-sovereign",
        "capabilityTier": "grandmaster-omega-ultra",
    }


def mint_hs256(claims: dict, secret: str, *, kid: Optional[str] = None) -> str:
    """Mint an HS256 JWT using the standard library only."""
    if not secret:
        raise SigningKeyUnavailable("empty HS256 secret")
    header = {"alg": "HS256", "typ": "JWT"}
    if kid:
        header["kid"] = kid
    signing_input = (
        _b64url(
            json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        + "."
        + _b64url(
            json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
    )
    signature = hmac.new(
        secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    return signing_input + "." + _b64url(signature)


def mint_rs256(
    claims: dict, private_key_pem: bytes, *, kid: Optional[str] = None
) -> str:
    """Mint an RS256 JWT. Requires the ``cryptography`` package."""
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
    except ImportError as exc:  # fail closed
        raise SigningKeyUnavailable(
            "RS256 requires the 'cryptography' package (pip install cryptography)"
        ) from exc
    key = serialization.load_pem_private_key(private_key_pem, password=None)
    header = {"alg": "RS256", "typ": "JWT"}
    if kid:
        header["kid"] = kid
    signing_input = (
        _b64url(
            json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
        + "."
        + _b64url(
            json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8")
        )
    )
    signature = key.sign(
        signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
    )
    return signing_input + "." + _b64url(signature)


def _resolve_hs256_secret(args: argparse.Namespace) -> Optional[str]:
    if args.secret_file:
        with open(args.secret_file, "r", encoding="utf-8") as fh:
            val = fh.read().strip()
        if val:
            return val
    if args.from_keyvault:
        # Operator-supplied KV secret; requires their `az login` + get permission.
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                args.from_keyvault,
                "--name",
                args.kv_secret_name,
                "--query",
                "value",
                "-o",
                "tsv",
                "--only-show-errors",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        raise SigningKeyUnavailable(
            f"Key Vault '{args.from_keyvault}' secret '{args.kv_secret_name}' unavailable "
            f"(are you az-logged-in with get permission?): {proc.stderr.strip()[:200]}"
        )
    for var in _ENV_SECRET_VARS:
        val = os.environ.get(var, "").strip()
        if val:
            return val
    return None


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mint a KoreNet quantum-sovereign superadmin JWT (key never hardcoded, fail-closed).",
    )
    parser.add_argument("--alg", choices=["HS256", "RS256"], default="HS256")
    parser.add_argument(
        "--principal", default=DEFAULT_PRINCIPAL, help="subject / email claim"
    )
    parser.add_argument("--issuer", default=DEFAULT_ISSUER)
    parser.add_argument("--ttl-seconds", type=int, default=DEFAULT_TTL_SECONDS)
    parser.add_argument("--kid", default=None, help="optional key id header")
    # HS256 key sources
    parser.add_argument(
        "--secret-file", default=None, help="path to a file holding the HS256 secret"
    )
    parser.add_argument(
        "--from-keyvault",
        default=None,
        help="Azure Key Vault name to read the HS256 secret from (via az)",
    )
    parser.add_argument(
        "--kv-secret-name",
        default="JWT-SECRET-KEY",
        help="Key Vault secret name (default JWT-SECRET-KEY)",
    )
    # RS256 key source
    parser.add_argument(
        "--rsa-private-key-file",
        default=None,
        help="path to an RSA private key PEM (RS256)",
    )
    parser.add_argument(
        "--show-claims",
        action="store_true",
        help="also print the decoded claim set to stderr",
    )
    args = parser.parse_args(argv)

    claims = build_claims(
        principal=args.principal, issuer=args.issuer, ttl_seconds=args.ttl_seconds
    )

    try:
        if args.alg == "RS256":
            if not args.rsa_private_key_file:
                raise SigningKeyUnavailable(
                    "--rsa-private-key-file is required for RS256"
                )
            with open(args.rsa_private_key_file, "rb") as fh:
                pem = fh.read()
            token = mint_rs256(claims, pem, kid=args.kid)
        else:
            secret = _resolve_hs256_secret(args)
            if not secret:
                raise SigningKeyUnavailable(
                    "no HS256 signing key found. Provide one of --secret-file, "
                    "--from-keyvault <vault>, or export "
                    + "/".join(_ENV_SECRET_VARS)
                    + ". The key is NEVER hardcoded."
                )
            token = mint_hs256(claims, secret, kid=args.kid)
    except SigningKeyUnavailable as exc:
        print(f"[mint] FAIL-CLOSED: {exc}", file=sys.stderr)
        return 2

    if args.show_claims:
        redacted = dict(claims)
        print("[mint] claims: " + json.dumps(redacted, indent=2), file=sys.stderr)
    print(
        f"[mint] alg={args.alg} sub={claims['sub']} exp_in={args.ttl_seconds}s "
        f"tier=quantum-sovereign role=superadmin",
        file=sys.stderr,
    )
    # The token itself is the only thing on stdout (pipe-friendly).
    print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
