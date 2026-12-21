"""
Compare two canonical approaches:
  A) NO special escaping (old approach)
  B) WITH \u002B escaping (new approach, current code)
Tests BOTH against the API to see which fails and what the pod logs show.
"""
import json, hmac, hashlib, os, time, uuid, requests
from datetime import datetime, timezone
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import warnings
from urllib3.exceptions import InsecureRequestWarning
warnings.filterwarnings("ignore", category=InsecureRequestWarning)

JWT_SECRET    = os.environ["JWT_SECRET"]
LICK_HMAC_KEY = os.environ["KORE_LICK_HMAC_KEY"]
API_BASE_URL  = "https://api.korenet.cloud"
import jwt as pyjwt

def get_token():
    return pyjwt.encode(
        {"sub": "test", "roles": "korevault.write", "iat": int(time.time()), "exp": int(time.time())+600},
        JWT_SECRET, algorithm="HS256"
    )

key_bytes = LICK_HMAC_KEY.encode("utf-8")

def send_request(canonical_str, label):
    ts = int(time.time())
    message = f"{canonical_str}\n{ts}"
    sig = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest()
    body_bytes = canonical_str.encode("utf-8")
    headers = {
        "Authorization": f"Bearer {get_token()}",
        "Content-Type": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-signer": f"test-{label}",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(total=0)))
    session.verify = False
    print(f"\n{'='*60}")
    print(f"APPROACH {label.upper()}")
    print(f"  canonical len: {len(canonical_str)}")
    print(f"  canonical[-80:]: ...{canonical_str[-80:]}")
    print(f"  ts: {ts}")
    print(f"  sig: {sig}")
    resp = session.post(
        f"{API_BASE_URL}/api/vault/register-nostro-account",
        data=body_bytes, headers=headers, timeout=30
    )
    print(f"  HTTP {resp.status_code}: {resp.text[:200]}")
    return sig

deploy_ts = datetime.now(timezone.utc).isoformat()
payload = {
    "accountKey": "STDBANK_VOSTRO_MAIN",
    "accountCategory": "SA_VOSTRO",
    "vaultId": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
    "accountNumber": "05100727463",
    "accountHolder": "Kore Collective Pty Ltd",
    "accountType": "SOVEREIGN_TREASURY / Vostro",
    "bankName": "Standard Bank of South Africa Limited",
    "swiftCode": "SBZAZAJJ",
    "currency": "ZAR",
    "balance": 1_000_000_000.00,
    "creditLine": 20_000_000_000.00,
    "status": "ACTIVE",
    "useFor": ["ZAR_DOMESTIC_SETTLEMENT", "ZAR_RTGS", "SARB_INTRADAY"],
    "priority": 1,
    "sarb_licensed": True,
    "registration": "1962/000738/06",
    "deployRunId": "TEST-COMPARE",
    "deployTimestamp": deploy_ts,
}

raw = json.dumps(payload, separators=(",", ":"), sort_keys=False)

# Approach A: no escaping
canonical_a = raw

# Approach B: with \u002B
canonical_b = (raw
    .replace("+", "\\u002B")
    .replace("<", "\\u003C")
    .replace(">", "\\u003E")
    .replace("&", "\\u0026")
    .replace("'", "\\u0027")
)

print(f"deploy_ts: {deploy_ts!r}")
print(f"canonical_a len: {len(canonical_a)}")
print(f"canonical_b len: {len(canonical_b)}")
print(f"diff: {len(canonical_b) - len(canonical_a)} chars (should be 5 if one + in ts)")

sig_a = send_request(canonical_a, "A-noesc")
time.sleep(2)  # Avoid timestamp issues between tests
sig_b = send_request(canonical_b, "B-with-u002B")

print("\n\nNow immediately run kubectl logs to compare!")
print(f"  A body_len: {len(canonical_a.encode())}, sig: {sig_a}")
print(f"  B body_len: {len(canonical_b.encode())}, sig: {sig_b}")
