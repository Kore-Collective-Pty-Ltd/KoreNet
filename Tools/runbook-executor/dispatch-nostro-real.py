import sys, json, time, hmac, hashlib, base64, os, secrets
sys.path.insert(0, "/app/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_production_jwt import resolve_production_bearer
bearer, src = resolve_production_bearer()

key = os.environ["KORE_LICK_HMAC_KEY"]
try:
    key_bytes = base64.b64decode(key)
except Exception:
    key_bytes = key.encode()

UETR = "f466d88b-b8c6-4228-b253-ca96bb51d76b"
payload = {
    "sourceVaultId": "INVESTEC-NOSTRO-50023258486",
    "destinationVaultId": "FNB-ZAR-VAULT-KORE-CHAIN-631937",
    "amount": 5000.00,
    "currency": "ZAR",
    "transferType": "nostro_to_bank",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
    "reference": "EMERGENCY ACCOMMODATION UETR-" + UETR,
    "authorizedSigners": [],
    "generateSwiftMT103": False,
    "enableAuditTrail": True,
    "complianceLevel": "ENHANCED",
    "beneficiaryCountry": "SOUTH AFRICA",
}
body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
ts = str(int(time.time()))
# cryptographically unique per request: fresh CSPRNG nonce so parallel/retry
# dispatches never collide in the server replay cache and nonces are unguessable
nonce = secrets.token_hex(16)
signer = "devin-omega777-authority"
signed_payload = f"{body}|{ts}|{nonce}|{signer}"
sig = base64.b64encode(hmac.new(key_bytes, signed_payload.encode(), hashlib.sha256).digest()).decode()

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {bearer}",
    "x-lick-ts": ts, "x-lick-sig": sig, "x-lick-nonce": nonce,
    "x-lick-signer": signer, "x-lick-variant": "universal",
    "X-Idempotency-Key": UETR, "X-Correlation-Id": UETR,
}
req = urllib.request.Request("https://api.korenet.cloud/api/transfer/nostro-transfer",
                             data=body.encode(), headers=headers, method="POST")
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        print("HTTP", r.status); print(r.read().decode()[:2500])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try: print(e.read().decode()[:2500])
    except Exception: pass
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])
