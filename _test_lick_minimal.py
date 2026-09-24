"""
Minimal LICK test - no special chars at all.
If this fails, the issue is with key/timestamp matching.
If it passes, there's a specific character causing canonicalization issues.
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

import base64 as _b64
try:
    key_bytes = _b64.b64decode(LICK_HMAC_KEY)
    print(f"Key (b64-decoded): {key_bytes.hex()} ({len(key_bytes)} bytes = {key_bytes!r})")
except Exception as e:
    key_bytes = LICK_HMAC_KEY.encode("utf-8")
    print(f"Key (utf-8, b64 decode failed: {e}): {key_bytes.hex()} ({len(key_bytes)} bytes)")

def get_token():
    return pyjwt.encode(
        {"sub": "test", "roles": "korevault.write", "iat": int(time.time()), "exp": int(time.time())+600},
        JWT_SECRET, algorithm="HS256"
    )

def send(body_str, label):
    ts = int(time.time())
    message = f"{body_str}\n{ts}"
    sig = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest()
    body_bytes = body_str.encode("utf-8")
    headers = {
        "Authorization": f"Bearer {get_token()}",
        "Content-Type": "application/json",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-signer": f"min-{label}",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(total=0)))
    session.verify = False
    resp = session.post(
        f"{API_BASE_URL}/api/vault/register-nostro-account",
        data=body_bytes, headers=headers, timeout=30
    )
    print(f"\n[{label}] body={body_str!r}")
    print(f"  ts={ts}, sig={sig}")
    print(f"  HTTP {resp.status_code}: {resp.text[:200]}")
    return ts, sig, len(body_bytes)

# Test 1: Absolute minimal - no special chars, no floats, no booleans
minimal1 = '{"accountKey":"TEST","deployTimestamp":"2026-01-01T00:00:00Z"}'
ts1, sig1, len1 = send(minimal1, "1-minimal-noplus")

# Test 2: With + in timestamp  
minimal2 = '{"accountKey":"TEST","deployTimestamp":"2026-01-01T00:00:00+00:00"}'
ts2, sig2, len2 = send(minimal2, "2-minimal-plus")

# Test 3: With \u002B escaping
minimal3 = '{"accountKey":"TEST","deployTimestamp":"2026-01-01T00:00:00\\u002B00:00"}'
ts3, sig3, len3 = send(minimal3, "3-minimal-u002B")

print("\n\nSummary:")
print(f"  1: body_len={len1} (no +) → check pod logs for sig matching")
print(f"  2: body_len={len2} (with +)")
print(f"  3: body_len={len3} (with \\u002B)")
print("\nRun kubectl logs NOW to compare!")
