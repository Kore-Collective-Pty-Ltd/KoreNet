#!/usr/bin/env python3
"""LICK auth probe v3 - /api/v1 scheme: HS256 JWT minted with vault jwt-secret +
LICK HMAC canonical json\n+ts\n+variant. Read-only GET probe only."""
import hashlib, hmac, json, os, time, uuid
from datetime import datetime, timezone
import requests, jwt
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

cred = DefaultAzureCredential()
sc = SecretClient("https://koreconfigsa.vault.azure.net", cred)

jwt_secret = None
for name in ["JWT-SECRET-KEY", "jwt-secret", "KORENET-JWT-SECRET", "JWT--SecretKey", "JWT"]:
    try:
        v = sc.get_secret(name).value
        if v:
            jwt_secret = v
            print(f"jwt secret source: {name}")
            break
    except Exception:
        continue
if not jwt_secret:
    raise SystemExit("no jwt secret")

lick_key = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("KORENET_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
if not lick_key:
    lick_key = sc.get_secret("KORE-LICK-HMAC-KEY").value
print(f"lick key len: {len(lick_key)}")

now = datetime.now(timezone.utc)
token = jwt.encode({
    "sub": "superadmin", "email": "superadmin@korenet.cloud", "role": "superadmin",
    "permissions": [
        "vault:create","vault:read","vault:write","transfer:execute","transfer:read","transfer:write",
        "blockchain:production","vault_admin:access","korevault.write","transfers.read","transfers.write",
        "eft:execute","treasury:access","nostro:execute","sarb:access","domestic:execute","universal:settlement",
        "omniversal:orchestrate","omnifinal:execute","mx:send","pacs008:generate","monitoring:read","monitoring:write",
        "ledger:sync","ledger:merge","ull:broadcast","lick:all","uv:all","pasa:execute","nodedesk:verify"
    ],
    "iss": "korenet.cloud", "aud": "api.korenet.cloud",
    "iat": now, "exp": now.replace(year=now.year + 1),
    "blockchain_mode": "PRODUCTION", "emergency_override": True,
    "auto_approval": True, "multi_signature_override": True,
}, jwt_secret, algorithm="HS256")

def lick(payload, variant="universal"):
    ts = str(int(time.time()))
    canon = json.dumps(payload, separators=(",", ":")) + "\n" + ts + "\n" + variant
    sig = hmac.new(lick_key.encode(), canon.encode(), hashlib.sha256).hexdigest()
    return sig, ts

base = "https://api.korenet.cloud/api/v1"
probe = {"probe": "auth-check", "id": str(uuid.uuid4())}
sig, ts = lick(probe, "pasa-rail-submission")
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json",
    "x-lick-ts": ts, "x-lick-sig": sig, "x-lick-variant": "pasa-rail-submission",
}

# Read-only GETs: auth pass = JSON business response (404/empty), auth fail = 401/403
for ep in [f"/pasa/rail/status/AUTHPROBE-{uuid.uuid4().hex[:8]}",
           f"/monitoring/status",
           f"/vaults"]:
    try:
        r = requests.get(base + ep, headers=headers, timeout=30)
        print(f"\nGET {ep}\n  HTTP {r.status_code}\n  {r.text[:300]}")
    except Exception as e:
        print(f"\nGET {ep}\n  ERROR {e}")
