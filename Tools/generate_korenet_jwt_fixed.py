#!/usr/bin/env python3
"""
KoreNet JWT Token Generator with Correct Secret Transformation
Matches the exact logic in Program.cs lines 592-620
"""
import os
import jwt
import hashlib
import base64
import sys
from datetime import datetime, timedelta, timezone


def transform_secret(raw_secret: str) -> bytes:
    """
    Transform secret exactly as Program.cs does:
    1. Try double Base64 decode
    2. If that fails, try single Base64 decode
    3. If that fails, use UTF-8 bytes
    4. If result is not 16/24/32 bytes, SHA256 hash it
    """
    keyBytes = None

    # Step 1: Try double Base64 decode (lines 600-603)
    try:
        decoded_once = base64.b64decode(raw_secret)
        secret_string = decoded_once.decode("utf-8")
        keyBytes = base64.b64decode(secret_string)
        print(f"[+] Double Base64 decode successful")
    except Exception as e1:
        print(f"[~] Double Base64 failed: {e1}")

        # Step 2: Try single Base64 decode (lines 606-608)
        try:
            keyBytes = base64.b64decode(raw_secret)
            print(f"[+] Single Base64 decode successful")
        except Exception as e2:
            print(f"[~] Single Base64 failed: {e2}")

            # Step 3: Use UTF-8 bytes (line 612)
            keyBytes = raw_secret.encode("utf-8")
            print(f"[+] Using UTF-8 bytes")

    # Step 4: Check length and SHA256 if needed (lines 616-620)
    if len(keyBytes) not in [16, 24, 32]:
        print(f"[~] Key length {len(keyBytes)} not in [16,24,32], applying SHA256")
        keyBytes = hashlib.sha256(keyBytes).digest()
        print(f"[+] SHA256 hash applied, final length: {len(keyBytes)}")
    else:
        print(f"[+] Key length {len(keyBytes)} is valid, no SHA256 needed")

    return keyBytes


def generate_token(
    secret: str,
    issuer: str = "korenet.cloud",
    audience: str = "api.korenet.cloud",
    user_id: str = "superadmin",
    roles: list = None,
    hours_valid: int = 24,
):
    """Generate JWT token with transformed secret"""

    if roles is None:
        roles = [
            "superadmin",
            "admin",
            "transfers.write",
            "transfers.read",
            "korevault.write",
            "korevault.read",
        ]

    # Transform secret exactly as API does
    signing_key = transform_secret(secret)

    # Create token payload (matching API's expectations)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=hours_valid)).timestamp()),
        "roles": ",".join(roles),
        "jti": f"korenet-{int(now.timestamp())}",
        "typ": "Bearer",
    }

    # Sign with HS256 (HMAC-SHA256)
    token = jwt.encode(payload, signing_key, algorithm="HS256")

    return token


if __name__ == "__main__":
    # Test multiple secret variations
    secrets_to_try = [
        "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade",
        "korenet-JWT-Secret-Key-2024-Production-Grade",
        os.getenv("KORENET_SECRET_KEY"),
    ]

    print("=" * 80)
    print("KoreNet JWT Token Generator - With Secret Transformation")
    print("=" * 80)

    for secret in secrets_to_try:
        print(f"\n{'='*80}")
        print(f"Secret: {secret}")
        print(f"{'='*80}")

        token = generate_token(secret)

        print(f"\n[+] Generated Token:")
        print(f"{token}\n")

        # Also show what to use in headers
        print(f"[+] Authorization Header:")
        print(f"Authorization: Bearer {token}\n")

        # Show curl example
        print(f"[+] Curl Example:")
        print(f'curl -H "Authorization: Bearer {token}" \\')
        print(f"     https://api.korenet.cloud/api/info\n")

        break  # Use first one for now
