import os
import sys
import json
import time
import hmac
import base64
import hashlib
import urllib.request
import ssl


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def make_sig(secret_b64: str, body: bytes, ts: str) -> str:
    key = base64.b64decode(secret_b64)
    msg = body + ts.encode("utf-8")
    return b64url(hmac.new(key, msg, hashlib.sha256).digest())


def post(
    url: str,
    body_obj: dict,
    secret_b64: str,
    extra_headers: dict = None,
    tls_ignore: bool = False,
):
    body = json.dumps(body_obj, separators=(",", ":")).encode("utf-8")
    ts = str(int(time.time()))
    sig = make_sig(secret_b64, body, ts)
    headers = {"content-type": "application/json", "x-lick-ts": ts, "x-lick-sig": sig}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    ctx = None
    if tls_ignore:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
        return r.getcode(), r.read().decode("utf-8")


def main():
    api_url = os.getenv("LICK_API_URL") or os.getenv("KORE_LICK_API_URL")
    secret_b64 = os.getenv("LICK_HMAC_SECRET") or os.getenv("KORE_LICK_HMAC_KEY")
    action = os.getenv("LICK_ACTION") or (sys.argv[1] if len(sys.argv) > 1 else "")
    payload = os.getenv("LICK_PAYLOAD_JSON")
    tracking = os.getenv("TRACKING_ID", "D1872087387637")
    tls_ignore = os.getenv("TLS_IGNORE", "0") == "1"
    if not api_url or not secret_b64 or not action:
        print(
            "Missing LICK_API_URL/KORE_LICK_API_URL, LICK_HMAC_SECRET/KORE_LICK_HMAC_KEY, or LICK_ACTION",
            file=sys.stderr,
        )
        sys.exit(2)
    try:
        body_obj = (
            json.loads(payload) if payload else {"action": action, "tracking": tracking}
        )
    except Exception:
        body_obj = {"action": action, "tracking": tracking, "payload": payload}
    code, body = post(
        api_url, body_obj, secret_b64, {"X-Trace-Tag": tracking}, tls_ignore
    )
    print(json.dumps({"status": code, "body": body[:2000]}))


if __name__ == "__main__":
    main()
