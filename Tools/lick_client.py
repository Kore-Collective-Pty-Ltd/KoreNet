import base64
import hashlib
import hmac
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request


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
    headers = {
        "content-type": "application/json",
        "x-lick-ts": ts,
        "x-lick-sig": sig,
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    ctx = None
    if tls_ignore:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            return r.getcode(), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LICK POST failed: {e.code} {body[:500]}") from e


def main():
    api_url = os.environ.get("LICK_API_URL") or os.environ["KORE_LICK_API_URL"]
    secret_b64 = os.environ.get("LICK_HMAC_SECRET") or os.environ["KORE_LICK_HMAC_KEY"]
    action = os.environ.get("LICK_ACTION") or (sys.argv[1] if len(sys.argv) > 1 else "")
    payload = os.environ.get("LICK_PAYLOAD_JSON")
    tracking = os.environ["TRACKING_ID"]
    tls_ignore = os.environ.get("TLS_IGNORE", "0") == "1"
    if not action:
        raise RuntimeError("LICK_ACTION must be set or passed as first argument")
    body_obj = (
        json.loads(payload) if payload else {"action": action, "tracking": tracking}
    )
    code, body = post(
        api_url,
        body_obj,
        secret_b64,
        {"X-Trace-Tag": tracking},
        tls_ignore,
    )
    print(json.dumps({"status": code, "body": body[:2000]}))


if __name__ == "__main__":
    main()
