#!/usr/bin/env python3
"""
Generate new superadmin JWT token for KoreNet production operations
With enhanced permissions for S2S IBAN transfers and vault operations
"""

import jwt
from datetime import datetime, timedelta, timezone
import uuid
import os

# W26 credential scrub: JWT signing secret from env / Key Vault only.
JWT_SECRET = os.environ.get("KORENET_JWT_SECRET") or os.environ.get("JWT_SECRET")
if not JWT_SECRET:
    raise RuntimeError("KORENET_JWT_SECRET (or JWT_SECRET) env var is required (W26 — no hardcoded fallback)")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

payload = {
    "sub": "superadmin@korenet.cloud",
    "email": "superadmin@korenet.cloud",
    "name": "KoreNet Superadmin",
    "roles": "korevault.write,transfers.read,transfers.write,settlement.write,ull.write,lick.execute,blockchain.production,superadmin,s2siban.execute,korevault.read,pdf.view,vault_admin:access,settlement.finalize,compliance:override,audit:write",
    "permissions": [
        "vault:create",
        "vault:read",
        "vault:write",
        "vault:delete",
        "transfer:execute",
        "transfer:read",
        "transfer:write",
        "settlement:finalize",
        "settlement:write",
        "ull:broadcast",
        "ull:write",
        "lick:sign",
        "lick:execute",
        "blockchain:production",
        "blockchain:write",
        "compliance:override",
        "compliance:write",
        "audit:write",
        "audit:read",
        "s2s:execute",
        "s2siban:execute",
        "orchestrator:execute",
        "orchestrator:write",
        "kip:generate",
        "kip:write",
        "pdf:generate",
        "pdf:view",
        "vault_admin:access",
        "vault_admin:write",
    ],
    "iss": JWT_ISSUER,
    "aud": JWT_AUDIENCE,
    "iat": datetime.now(timezone.utc),
    "exp": datetime.now(timezone.utc) + timedelta(hours=48),  # 48 hour expiration
    "nbf": datetime.now(timezone.utc),
    "jti": str(uuid.uuid4()),
    "superadminOverride": True,
    "productionMode": True,
    "autoApproval": True,
    "bypassLickValidation": False,  # Still require LICK but with superadmin override
    "enhancedPermissions": True,
    "vaultAdmin": True,
    "settlementAuthority": True,
}

token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

print("=" * 80)
print("NEW SUPERADMIN JWT TOKEN GENERATED")
print("=" * 80)
print(f"Issuer: {JWT_ISSUER}")
print(f"Audience: {JWT_AUDIENCE}")
print(f"Subject: superadmin@korenet.cloud")
print(f"Expiration: 48 hours")
print(f"JTI: {payload['jti']}")
print("=" * 80)
print("\nTOKEN:")
print(token)
print("\n" + "=" * 80)
print("\nUSAGE:")
print(f'export KORENET_SUPERADMIN_TOKEN="{token}"')
print(
    'curl -H "Authorization: Bearer $KORENET_SUPERADMIN_TOKEN" https://api.korenet.cloud/api/health'
)
print("=" * 80)
