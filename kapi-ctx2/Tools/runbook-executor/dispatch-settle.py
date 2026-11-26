import sys, json
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import urllib.request
from korenet_lick_client import post_json_headers_and_data
from korenet_production_jwt import resolve_production_bearer
bearer, src = resolve_production_bearer()
UETR = "f466d88b-b8c6-4228-b253-ca96bb51d76b"
payload = {
    "amount": 5000.00,
    "currency": "ZAR",
    "purpose": "EMERGENCY ACCOMMODATION",
    "workflow": "T+0",
    "koreId": UETR,
    "beneficiary": {
        "beneficiaryName": "Kore Chain (Pty) Ltd",
        "accountNumber": "63193784006",
        "bankName": "First National Bank",
        "swiftCode": "FIRNZAJJ",
        "branchCode": "201209",
    },
}
headers, body = post_json_headers_and_data({}, payload)
headers["Authorization"] = f"Bearer {bearer}"
headers["X-Idempotency-Key"] = UETR
headers["X-Correlation-Id"] = UETR
req = urllib.request.Request("https://api.korenet.cloud/api/universal/settlement", data=body, headers=headers, method="POST")
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        print("HTTP", r.status); print(r.read().decode()[:2500])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try: print(e.read().decode()[:2500])
    except Exception: pass
except Exception as e:
    print("ERR", type(e).__name__, str(e)[:300])
