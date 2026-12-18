"""
Single-account LICK test with full canonical debug output.
Compare Python canonical + sig vs pod log body + expected sig.
"""
import json, hmac, hashlib, os, time, uuid, requests
from datetime import datetime, timezone
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ── config ──────────────────────────────────────────────────────────────────
JWT_SECRET    = os.environ["JWT_SECRET"]
LICK_HMAC_KEY = os.environ["KORE_LICK_HMAC_KEY"]
API_BASE_URL  = "https://api.korenet.cloud"

# ── payload ──────────────────────────────────────────────────────────────────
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
    "deployRunId": "TEST-LICK-DEBUG-001",
    "deployTimestamp": deploy_ts,
}

# ── canonical (same as deploy script) ────────────────────────────────────────
def canonicalize(p):
    raw = json.dumps(p, separators=(",", ":"), sort_keys=False)
    raw = raw.replace("+", "\\u002B")
    raw = raw.replace("<", "\\u003C")
    raw = raw.replace(">", "\\u003E")
    raw = raw.replace("&", "\\u0026")
    raw = raw.replace("'", "\\u0027")
    return raw

canonical = canonicalize(payload)
body_bytes = canonical.encode("utf-8")

print("=" * 70)
print(f"deploy_ts: {deploy_ts!r}")
print(f"canonical len (chars/bytes): {len(canonical)}")
print(f"canonical[-100:]: ...{canonical[-100:]}")
print()

# ── JWT token ────────────────────────────────────────────────────────────────
import jwt as pyjwt
token = pyjwt.encode(
    {"sub": "test-lick-debug", "roles": "korevault.write", "iat": int(time.time()), "exp": int(time.time()) + 600},
    JWT_SECRET, algorithm="HS256"
)

# ── LICK headers ─────────────────────────────────────────────────────────────
ts_int = int(time.time())
message = f"{canonical}\n{ts_int}"
try:
    key_bytes = __import__("base64").b64decode(LICK_HMAC_KEY)
except Exception:
    key_bytes = LICK_HMAC_KEY.encode("utf-8")

sig = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest()

print(f"x-lick-ts: {ts_int}")
print(f"x-lick-sig: {sig}")
print(f"key_bytes len: {len(key_bytes)}")
print()

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json",
    "x-lick-ts": str(ts_int),
    "x-lick-sig": sig,
    "x-lick-signer": "test-lick-v1",
    "x-sentinel-trace": str(uuid.uuid4()),
    "idempotency_key": str(uuid.uuid4()),
}

session = requests.Session()
session.mount("https://", HTTPAdapter(max_retries=Retry(total=1, backoff_factor=1)))
session.verify = False

import warnings
from urllib3.exceptions import InsecureRequestWarning
warnings.filterwarnings("ignore", category=InsecureRequestWarning)

print(f"POST {API_BASE_URL}/api/vault/register-nostro-account")
print(f"body_bytes len: {len(body_bytes)}")
resp = session.post(
    f"{API_BASE_URL}/api/vault/register-nostro-account",
    data=body_bytes,
    headers=headers,
    timeout=30,
)

print(f"\nHTTP {resp.status_code}: {resp.text[:300]}")
print("\nNow check pod logs for body length and client signature comparison!")
print(f"  Expected pod log body length: {len(body_bytes)}")
print(f"  Client sig sent: {sig}")
