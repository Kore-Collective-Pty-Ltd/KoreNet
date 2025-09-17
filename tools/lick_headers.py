import os, hmac, hashlib, time

def build_headers(payload: bytes):
    key = os.environ.get("KORE_LICK_HMAC_KEY", "")
    ts = str(int(time.time()))
    msg = ts.encode() + b"." + payload
    sig = hmac.new(key.encode(), msg, hashlib.sha256).hexdigest()
    return {
        "x-lick-ts": ts,
        "x-lick-sig": sig
    }
