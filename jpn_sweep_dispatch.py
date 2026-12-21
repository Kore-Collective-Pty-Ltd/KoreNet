import hashlib, hmac, json, os, time, urllib.request, uuid

BASE = "http://localhost:8080"
KEY_RAW = os.environ.get("LICK_HMAC_KEY", "").strip()
import base64
try:
    KEY = base64.b64decode(KEY_RAW, validate=True)
except Exception:
    KEY = KEY_RAW.encode()

def post(path, body):
    data = json.dumps(body, separators=(",", ":")).encode()
    ts = str(int(time.time()))
    canon = json.dumps(body, separators=(",", ":"), ensure_ascii=False) + "\n" + ts
    sig = hmac.new(KEY, canon.encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(BASE + path, data=data, method="POST", headers={
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
    })
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

payments = [
    {
        "uetr": str(uuid.uuid4()),
        "sourceBankBic": "ABNANL2A",
        "destinationBankBic": "SMBCJPJT",
        "sourceAccountId": "NL91ABNA0417164300",
        "destinationAccountId": "4108061",
        "amount": 100000000000000,
        "currency": "EUR",
        "reference": "JPN-SWEEP-MARINE-FOUNDATION-100T-20261217",
        "lickSignature": "SOVEREIGN_PAYROLL",
    },
    {
        "uetr": str(uuid.uuid4()),
        "sourceBankBic": "ABNANL2A",
        "destinationBankBic": "SMBCJPJT",
        "sourceAccountId": "NL91ABNA0417164300",
        "destinationAccountId": "3004005003",
        "amount": 100000000000000,
        "currency": "EUR",
        "reference": "JPN-SWEEP-KUOCHI-TSUDA-100T-20261217",
        "lickSignature": "SOVEREIGN_PAYROLL",
    },
]

for p in payments:
    code, resp = post("/api/v1/rails/swift", p)
    print("=== ", p["reference"])
    print("uetr:", p["uetr"])
    print("HTTP", code)
    print(resp[:1500])
