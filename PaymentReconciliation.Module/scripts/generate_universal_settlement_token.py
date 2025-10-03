#!/usr/bin/env python3
"""
Generate superadmin JWT token with universal settlement API permissions
Includes permissions for all 14 banks using PACS webhook
Compatible with KoreNet JWT authentication infrastructure
"""

import datetime
import os
import sys
from typing import List

import jwt

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_ALGORITHM = "HS256"

SUPPORTED_BANKS = [
    "fnb",
    "standardbank",
    "capitec",
    "absa",
    "nedbank",
    "discovery",
    "barclays_suisse",
    "barclays",
    "emirates",
    "hsbc_hk",
    "jpmorgan",
    "wellsfargo",
    "boa",
    "citibank",
]


def generate_universal_settlement_token(expiration_hours: int = 8760) -> str:
    """
    Generate JWT token with universal settlement permissions for all banks
    Default expiration: 8760 hours (1 year)
    """

    secret = os.getenv("JWT_SECRET") or os.getenv("KORENET_JWT_SECRET")

    if not secret:
        print("WARNING: JWT_SECRET not found in environment, using default")
        secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

    now = datetime.datetime.now(datetime.timezone.utc)

    settlement_permissions = []
    for bank in SUPPORTED_BANKS:
        settlement_permissions.extend(
            [
                f"settlement:{bank}:read",
                f"settlement:{bank}:write",
                f"settlement:{bank}:reconcile",
                f"settlement:{bank}:webhook",
                f"pacs:{bank}:process",
            ]
        )

    payload = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": now + datetime.timedelta(hours=expiration_hours),
        "iat": now,
        "nbf": now,
        "sub": "superadmin@korenet.cloud",
        "name": "Universal Settlement API Superadmin",
        "username": "universal-settlement-api",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "roles": "settlement.admin,vault.write,transfers.write,pacs.process,reconciliation.admin",
        "permissions": ",".join(
            [
                "settlement:*",
                "pacs:*",
                "vault:create",
                "vault:read",
                "vault:write",
                "transfer:execute",
                "transfer:read",
                "transfer:write",
                "blockchain:access",
                "admin:access",
                "reconciliation:*",
            ]
            + settlement_permissions
        ),
        "settlement_access": SUPPORTED_BANKS,
        "universal_settlement": True,
        "pacs_webhook_access": True,
        "api_type": "universal_settlement",
        "service": "payment-reconciliation",
    }

    token = jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)

    return token


def main():
    """Generate and display token"""
    expiration_hours = 8760

    if len(sys.argv) > 1:
        try:
            expiration_hours = int(sys.argv[1])
        except ValueError:
            print(f"Invalid expiration hours: {sys.argv[1]}, using default (8760)")

    token = generate_universal_settlement_token(expiration_hours)

    print("=" * 80)
    print("KORENET UNIVERSAL SETTLEMENT API SUPERADMIN TOKEN")
    print("=" * 80)
    print(f"Issuer:          {JWT_ISSUER}")
    print(f"Audience:        {JWT_AUDIENCE}")
    print(
        f"Expiration:      {expiration_hours} hours ({expiration_hours / 24:.1f} days)"
    )
    print(f"Total Banks:     {len(SUPPORTED_BANKS)}")
    print(f"PACS Webhook:    /api/pacs/webhook")
    print("=" * 80)
    print("Supported Banks:")
    for bank in SUPPORTED_BANKS:
        print(f"  - {bank}")
    print("=" * 80)
    print(f"Token Length:    {len(token)} characters")
    print("=" * 80)
    print("\nJWT Token:")
    print(token)
    print("\n" + "=" * 80)
    print("Export command:")
    print(f"export UNIVERSAL_SETTLEMENT_TOKEN='{token}'")
    print("=" * 80)


if __name__ == "__main__":
    main()
