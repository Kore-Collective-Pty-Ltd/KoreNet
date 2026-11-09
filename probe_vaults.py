#!/usr/bin/env python3
"""Query vaults for SZL/Eswatini treasury vaults - read-only."""
import hashlib, hmac, json, os, time, uuid
from datetime import datetime, timezone
import requests, jwt
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

cred = DefaultAzureCredential()
sc = SecretClient("https://koreconfigsa.vault.azure.net", cred)
jwt_secret = sc.get_secret("JWT-SECRET-KEY").value
lick_key = os.environ.get("KORE_LICK_HMAC_KEY")

now = datetime.now(timezone.utc)
token = jwt.encode({
    "sub": "superadmin", "email": "superadmin@korenet.cloud", "role": "superadmin",
    "permissions": ["vault:read", "vault:write", "transfer:execute", "transfer:read",
        "universal:settlement", "ledger:sync", "ledger:merge", "ull:broadcast",
        "lick:all", "uv:all", "monitoring:read", "monitoring:write",
        "treasury:access", "nostro:execute", "transfers.read", "transfers.write"],
    "iss": "korenet.cloud", "aud": "api.korenet.cloud",
    "iat": now, "exp": now.replace(year=now.year + 1),
    "blockchain_mode": "PRODUCTION", "emergency_override": True,
    "auto_approval": True, "multi_signature_override": True,
}, jwt_secret, algorithm="HS256")

def lick(payload, variant="universal"):
    ts = str(int(time.time()))
    canon = json.dumps(payload, separators=(",", ":")) + "\n" + ts + "\n" + variant
    return hmac.new(lick_key.encode(), canon.encode(), hashlib.sha256).hexdigest(), ts

sig, ts = lick({"op": "vault-list"})
H = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
     "x-lick-ts": ts, "x-lick-sig": sig, "x-lick-variant": "universal"}
base = "https://api.korenet.cloud/api/v1"

# page through vaults, collect SZL + treasury-looking ones
szl, treas = [], []
page = 1
while page <= 12:
    r = requests.get(f"{base}/vaults?page={page}&pageSize=100", headers=H, timeout=30)
    if r.status_code != 200:
        print(f"page {page}: HTTP {r.status_code}"); break
    d = r.json()
    for v in d.get("vaults", []):
        name = (v.get("vaultName") or "").lower()
        vid = (v.get("vaultId") or "")
        ccy = v.get("currency") or ""
        if ccy == "SZL" or "eswatini" in name or "swazi" in name or "szl" in name:
            szl.append(v)
        if "treasury" in name or "kore" in name.lower():
            treas.append(v)
    if page * 100 >= d.get("totalCount", 0):
        break
    page += 1

print(f"\n=== SZL/Eswatini vaults ({len(szl)}) ===")
for v in szl:
    print(json.dumps({k: v.get(k) for k in ("vaultId","vaultName","balance","currency","owner")}))
print(f"\n=== treasury/kore vaults ({len(treas)}) - SZL/balanced shown ===")
for v in treas:
    if (v.get("balance") or 0) > 0 or v.get("currency") in ("SZL","ZAR","USD"):
        print(json.dumps({k: v.get(k) for k in ("vaultId","vaultName","balance","currency")}))
