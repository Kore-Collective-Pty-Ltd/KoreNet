#!/usr/bin/env python3
"""
Debug JWT claims to understand authentication mismatch
"""

import jwt
import os


def analyze_jwt_claims():
    token = os.getenv("KORENET_PROD_TOKEN")
    if not token:
        print("No KORENET_PROD_TOKEN found")
        return

    print("=== Current JWT Token Claims ===")
    decoded = jwt.decode(token, options={"verify_signature": False})
    for key, value in decoded.items():
        print(f"  {key}: {value}")

    print("\n=== Expected by OnboardingController ===")
    print("  email: should be 'bryan@korenet.cloud'")
    print("  username: should be 'bryan@korenet.cloud'")
    print("  permissions: should be comma-separated string")

    print("\n=== Expected by BunkerVaultController ===")
    print("  User.Identity.Name should be 'bryan@korenet.cloud'")
    print("  This comes from JWT 'sub' or 'name' claim")


if __name__ == "__main__":
    analyze_jwt_claims()
