"""Quick test: probe /api/institutional/vaults/{id}/nostro/assign on current image."""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta, timezone

import jwt
import requests
import urllib3

urllib3.disable_warnings()

JWT_SECRET = os.environ["JWT_SECRET"]
# W26: LICK key from env / Key Vault only — no literal fallback.
LICK_KEY_B64 = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
if not LICK_KEY_B64:
    raise RuntimeError("KORE_LICK_HMAC_KEY (or UNIVERSAL_LICK_HMAC_KEY) env var is required (W26)")
API_BASE = "https://api.korenet.cloud"

# Generate JWT
now = datetime.now(timezone.utc)
token = jwt.encode(
    {
        "sub": "nostro.deploy@korenet.vip",
        "email": "nostro.deploy@korenet.vip",
        "roles": "superadmin,korevault.write,nostro.register",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now + timedelta(hours=1),
        "superadminOverride": True,
    },
    JWT_SECRET,
    algorithm="HS256",
)

# Test payload
payload = {
    "vaultId": "test-probe-vault",
    "bankName": "Test Bank",
    "swiftCode": "TESTUS33",
    "accountNumber": "1234567890",
    "currency": "USD",
    "jurisdiction": "US",
    "initialBalance": 0.0,
    "minimumBalance": 0.0,
    "maximumBalance": 0.0,
    "authorizedSigners": ["nostro-deploy@korenet.vip"],
    "intermediaryBank": "",
    "intermediarySwift": "",
    "enableAutoReconciliation": True,
    "enableRealTimeSettlement": True,
}

# LICK signature
canonical = json.dumps(payload, separators=(",", ":"))
canonical = (
    canonical.replace("+", "\\u002B")
    .replace("<", "\\u003C")
    .replace(">", "\\u003E")
    .replace("&", "\\u0026")
    .replace("'", "\\u0027")
)
ts = int(time.time())
msg = f"{canonical}\n{ts}"
key = base64.b64decode(LICK_KEY_B64)
sig = hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()

# Make request
session = requests.Session()
session.verify = False
r = session.post(
    f"{API_BASE}/api/institutional/vaults/test-probe-vault/nostro/assign",
    json=payload,
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-signer": "test-probe",
    },
    timeout=30,
)
print(f"HTTP {r.status_code}")
print(r.text[:1000])
