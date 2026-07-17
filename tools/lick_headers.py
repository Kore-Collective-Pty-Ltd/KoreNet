import hashlib
import hmac
import os
import time


def build_headers(payload: bytes):
    key = os.environ["KORE_LICK_HMAC_KEY"]
    ts = str(int(time.time()))
    msg = ts.encode() + b"." + payload
    sig = hmac.new(key.encode(), msg, hashlib.sha256).hexdigest()
    return {"x-lick-ts": ts, "x-lick-sig": sig}
