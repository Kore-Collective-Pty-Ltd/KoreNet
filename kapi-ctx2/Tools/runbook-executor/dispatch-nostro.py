import sys, json
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_lick_client import post_json_headers_and_data
from korenet_production_jwt import resolve_production_bearer

UETR = "f466d88b-b8c6-4228-b253-ca96bb51d76b"
API = "https://api.korenet.cloud/api/transfer/nostro-transfer"

payload = {
    "sourceVaultId": "KORE-NOSTRO-IVESZAJJ-ZAR",
    "destinationVaultId": "FNB-ZAR-VAULT-KORE-CHAIN-631937",
    "amount": 5000.00,
    "currency": "ZAR",
    "transferType": "nostro_to_nostro",
    "priority": "IMMEDIATE",
    "settlementMode": "T0_REAL_TIME",
    "reference": "EMERGENCY ACCOMMODATION",
    "authorizedSigners": [],
    "generateSwiftMT103": False,
    "enableAuditTrail": True,
    "complianceLevel": "ENHANCED",
    "beneficiaryCountry": "SOUTH AFRICA",
}

bearer, src = resolve_production_bearer()
print("bearer:", src, "token:", "OK" if bearer else "MISSING")
headers, body = post_json_headers_and_data({}, payload)
headers["Authorization"] = f"Bearer {bearer}"
headers["X-Idempotency-Key"] = UETR
headers["X-Correlation-Id"] = UETR

req = urllib.request.Request(API, data=body, headers=headers, method="POST")
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        print("HTTP", r.status)
        print(r.read().decode()[:2000])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try:
        print(e.read().decode()[:2000])
    except Exception as e2:
        print("body-read fail:", e2)
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])

