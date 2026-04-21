#!/usr/bin/env python3
"""Execute KIP resync with proper JWT authentication"""

import json
import os
from datetime import datetime, timedelta, timezone

import jwt
import requests

JWT_SECRET = os.getenv("JWT_SECRET", "fallback-jwt-secret")
API_BASE = "http://korenet-api.korenet-prod.svc.cluster.local:8080"

print(f"=== KIP Resync Workflow - {datetime.now(timezone.utc).isoformat()}Z ===\n")

# Generate JWT token
token_payload = {
    "sub": "system-admin",
    "name": "System Administrator",
    "role": "superadmin",
    "permissions": ["TransfersWrite", "TransfersRead", "VaultAdmin"],
    "iat": datetime.now(timezone.utc),
    "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
}

token = jwt.encode(token_payload, JWT_SECRET, algorithm="HS256")
print(f"✅ Generated JWT token")

# Execute KIP resync
print("\n1. Executing KIP Resync...")
try:
    response = requests.post(
        f"{API_BASE}/api/v1/workflows/kip-resync",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        json={
            "Mode": "swift",
            "BankStyle": "fnb",
            "IdempotencyKey": f"kip-resync-{int(datetime.now(timezone.utc).timestamp())}",
        },
        timeout=120,
    )
    print(f"   Status: {response.status_code}")
    if response.status_code in [200, 202]:
        result = response.json()
        print(f"   ✅ KIP Resync initiated: {json.dumps(result, indent=2)}")
    else:
        print(f"   ⚠️  Response: {response.text}")
except Exception as e:
    print(f"   ❌ Error: {e}")

print("\n=== KIP Resync workflow completed ===")
