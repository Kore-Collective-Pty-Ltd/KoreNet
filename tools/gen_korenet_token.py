import base64
import hashlib
import hmac
import json
import os
import sys
import time


def try_b64(s: str) -> bytes | None:
    try:
        return base64.b64decode(s, validate=True)
    except Exception:
        return None


def derive_key_from_config(raw_secret: str) -> bytes:
    """Match server-side Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes():
    - If the secret starts with "base64:", decode the remainder.
    - Otherwise use raw UTF-8 bytes.
    Do NOT SHA256-hash or double-base64 decode — that creates a signing/validation
    mismatch with the server."""
    base64_prefix = "base64:"
    if raw_secret.startswith(base64_prefix):
        return base64.b64decode(raw_secret[len(base64_prefix) :])
    return raw_secret.encode("utf-8")


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign_hs256(header: dict, payload: dict, key: bytes) -> str:
    header_b64 = b64url(
        json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    payload_b64 = b64url(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    sig_b64 = b64url(sig)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def main():
    if len(sys.argv) < 2:
        print("usage: gen_korenet_token.py <raw_secret> [email]", file=sys.stderr)
        sys.exit(1)
    raw_secret = sys.argv[1]
    email = sys.argv[2] if len(sys.argv) > 2 else "bryan@korenet.cloud"
    key = derive_key_from_config(raw_secret)
    now = int(time.time())
    exp = now + 60 * 60
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "nbf": now,
        "exp": exp,
        "sub": email,
        "name": email,
        "email": email,
        "role": "superadmin",
        "roles": [
            "transfers.write",
            "transfers.read",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": [
            "transfer:execute",
            "transfer:approve",
            "vault:read",
            "vault:update",
            "blockchain:mainnet",
        ],
    }
    token = sign_hs256(header, payload, key)
    print(token)


if __name__ == "__main__":
    main()
