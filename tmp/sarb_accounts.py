#!/usr/bin/env python3
"""Fetch full account directory from sarb.korenet.cloud/api/v1/accounts
and filter for Kore Collective / SARB-held accounts."""
import base64, hashlib, hmac, json, os, subprocess, time
import urllib.request, urllib.error

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

AZ = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

def kv(name):
    p = subprocess.run([AZ, "keyvault", "secret", "show", "--vault-name",
                        "koreconfigsa", "--name", name, "--query", "value",
                        "-o", "tsv"], capture_output=True, text=True, shell=False)
    return p.stdout.strip() if p.returncode == 0 else ""

jwt_secret = kv("SARB-JWT-SECRET")
now = int(time.time())
header = {"alg": "HS256", "typ": "JWT", "kid": "korenet-rails-hs256-g1"}
claims = {
    "iss": "https://auth.korenet.cloud",
    "aud": ["https://api.korenet.cloud", "https://sarb.korenet.cloud"],
    "sub": "tenant:sarb",
    "iat": now, "nbf": now - 60, "exp": now + 3600,
    "jti": b64(os.urandom(16)),
    "scope": "rails:read transfers:read vault:read ledger:read compliance:read nostro:read regulator:read",
}
seg = b64(json.dumps(header).encode()) + "." + b64(json.dumps(claims).encode())
sarb_jwt = seg + "." + b64(hmac.new(jwt_secret.encode(), seg.encode(), hashlib.sha256).digest())

req = urllib.request.Request("https://sarb.korenet.cloud/api/v1/accounts")
req.add_header("Authorization", f"Bearer {sarb_jwt}")
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.loads(r.read().decode())

accounts = data.get("accounts", [])
print(f"totalAccounts: {data.get('totalAccounts')}, source: {data.get('source')}")
print("=" * 80)
for a in accounts:
    print(f"{a.get('accountId','?'):40s} | {a.get('accountNumber','?'):15s} | "
          f"{a.get('accountName','?')[:40]:40s} | {a.get('accountType','?'):14s} | "
          f"{a.get('currency','?'):4s} | bal={a.get('balance')} | "
          f"swift={a.get('swiftCode','?')} | owner={a.get('owner','?')[:30]}")

print("\n== Kore Collective matches ==")
hits = [a for a in accounts if "kore" in json.dumps(a).lower() and "collective" in json.dumps(a).lower()]
for a in hits:
    print(json.dumps(a, indent=2))
if not hits:
    print("none by name — listing all owners:")
    for a in accounts:
        print(f"  owner={a.get('owner')}  name={a.get('accountName')}")
