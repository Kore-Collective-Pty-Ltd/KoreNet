import sys, json, time, hmac, hashlib, base64, os, secrets
sys.path.insert(0, "/app/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_production_jwt import resolve_production_bearer
bearer, _ = resolve_production_bearer()
key = os.environ["KORE_LICK_HMAC_KEY"]
try:
    key_bytes = base64.b64decode(key)
except Exception:
    key_bytes = key.encode()
ts = str(int(time.time()))
# cryptographically unique per request: fresh CSPRNG nonce so parallel/retry
# dispatches never collide in the server replay cache and nonces are unguessable
nonce = secrets.token_hex(16)
signer = "devin-omega777-authority"
signed = f"|{ts}|{nonce}|{signer}"
sig = base64.b64encode(hmac.new(key_bytes, signed.encode(), hashlib.sha256).digest()).decode()
headers = {"Authorization": f"Bearer {bearer}", "x-lick-ts": ts, "x-lick-sig": sig,
           "x-lick-nonce": nonce, "x-lick-signer": signer, "x-lick-variant": "universal"}
req = urllib.request.Request("https://api.korenet.cloud/api/vault/INVESTEC-NOSTRO-50023258486/balance", headers=headers)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        print("HTTP", r.status, r.read().decode()[:800])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try: print(e.read().decode()[:800])
    except Exception: pass
