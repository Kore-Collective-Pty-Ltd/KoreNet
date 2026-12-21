import sys, json, time, hmac, hashlib, base64, os, secrets
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_production_jwt import resolve_production_bearer
bearer, src = resolve_production_bearer()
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
headers = {
    "Authorization": f"Bearer {bearer}",
    "x-lick-ts": ts, "x-lick-sig": sig, "x-lick-nonce": nonce,
    "x-lick-signer": signer, "x-lick-variant": "universal",
}
req = urllib.request.Request("https://api.korenet.cloud/api/vault/get-vaults", headers=headers)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read().decode()
        out = json.loads(data)
        vs = out if isinstance(out, list) else out.get("vaults") or out.get("data") or out
        for v in (vs if isinstance(vs, list) else []):
            s = json.dumps(v)
            if "OMEGA777" in s or "IVESZAJJ" in s or "KORE-CHAIN" in s.upper() or "58486" in s or "4006" in s or "FNB" in s:
                print(s[:600])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try: print(e.read().decode()[:1500])
    except Exception: pass
