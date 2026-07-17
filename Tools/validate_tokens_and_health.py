import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

TLS_IGNORE = os.getenv("TLS_IGNORE", "0") == "1"


def http_get(url, token):
    ctx = None
    if TLS_IGNORE:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    req.add_header("X-Trace-Tag", os.environ["TRACKING_ID"])
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        code = r.getcode()
        body = r.read().decode("utf-8")
        if code not in (200, 201, 202):
            raise RuntimeError(f"GET {url} failed: {code} {body[:500]}")
        return code, body


def main():
    korenet = os.environ["KORENET_TOKEN"]
    sentinel = os.environ["SENTINEL_TOKEN"]

    out = {
        "timestamp": int(time.time()),
        "tracking": os.environ["TRACKING_ID"],
        "korenet": {},
        "sentinel": {},
    }

    code, body = http_get("https://api.korenet.cloud/health", korenet)
    out["korenet"]["health"] = {
        "status": code,
        "body": body,
    }

    code, body = http_get("https://api.korenet.cloud/api/info", korenet)
    out["korenet"]["info"] = {
        "status": code,
        "body": body,
    }

    code, body = http_get(
        "https://sentinel.korenet.cloud/api/health",
        sentinel,
    )
    out["sentinel"]["health"] = {
        "status": code,
        "body": body,
    }

    code, body = http_get(
        "https://sentinel.korenet.cloud/api/info",
        sentinel,
    )
    out["sentinel"]["info"] = {
        "status": code,
        "body": body,
    }

    print(json.dumps(out))


if __name__ == "__main__":
    main()
