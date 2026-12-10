#!/usr/bin/env python3
"""LICK signature sample — HMAC-SHA256 request signing (agent-standardbank)."""
import hmac, hashlib, time, uuid, os
KEY = os.environ["LICK_KEY_STANDARDBANK"].encode()   # from Key Vault, never inline
def lick_headers(body: bytes) -> dict:
    ts = str(int(time.time() * 1000)); nonce = str(uuid.uuid4())
    msg = ts.encode() + b"." + nonce.encode() + b"." + body
    sig = hmac.new(KEY, msg, hashlib.sha256).hexdigest()
    return {"X-Kore-LICK-Signature": sig, "X-Kore-LICK-Timestamp": ts, "X-Kore-LICK-Nonce": nonce}
