import sys, json
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_lick_client import post_json_headers_and_data
from korenet_production_jwt import resolve_production_bearer

UETR = "f466d88b-b8c6-4228-b253-ca96bb51d76b"
BASE = "https://api.korenet.cloud"
bearer, src = resolve_production_bearer()
print("bearer:", src, "token:", "OK" if bearer else "MISSING")

def post(path, payload, label):
    headers, body = post_json_headers_and_data({}, payload)
    headers["Authorization"] = f"Bearer {bearer}"
    headers["X-Idempotency-Key"] = UETR
    headers["X-Correlation-Id"] = UETR
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            print(label, "HTTP", r.status, "->", r.read().decode()[:800])
    except urllib.error.HTTPError as e:
        try: b = e.read().decode()[:800]
        except Exception: b = "<no body>"
        print(label, "HTTPError", e.code, "->", b)
    except Exception as e:
        print(label, "ERR", type(e).__name__, str(e)[:200])

# Alt 1: vault-to-vault
post("/api/transfer/vault-to-vault", {
    "sourceVaultId": "OMEGA777-NOSTRO-IVESZAJJ-ZAR",
    "destinationVaultId": "FNB-ZAR-VAULT-KORE-CHAIN-631937",
    "amount": 5000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY ACCOMMODATION",
    "transferType": "nostro_to_nostro",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
}, "vault-to-vault")

# Alt 2: nostro controller transfer (nostroId = account)
post("/api/nostro/50023258486/transfer", {
    "sourceVaultId": "OMEGA777-NOSTRO-IVESZAJJ-ZAR",
    "destinationVaultId": "FNB-ZAR-VAULT-KORE-CHAIN-631937",
    "amount": 5000.00,
    "currency": "ZAR",
    "transferType": "nostro_to_nostro",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
    "reference": "EMERGENCY ACCOMMODATION",
    "authorizedSigners": [],
}, "nostro-acct-transfer")
