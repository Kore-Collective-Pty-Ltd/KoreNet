import os
import sys
import json
import time
import urllib.request
import ssl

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
    req.add_header("X-Trace-Tag", os.getenv("TRACKING_ID", "D1872087387637"))
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return r.getcode(), r.read().decode("utf-8")


def main():
    korenet = os.getenv("KORENET_TOKEN") or (sys.argv[1] if len(sys.argv) > 1 else "")
    sentinel = os.getenv("SENTINEL_TOKEN") or (sys.argv[2] if len(sys.argv) > 2 else "")

    out = {
        "timestamp": int(time.time()),
        "tracking": os.getenv("TRACKING_ID", "D1872087387637"),
        "korenet": {},
        "sentinel": {},
    }

    try:
        code, body = http_get("https://api.korenet.cloud/health", korenet)
        out["korenet"]["health"] = {"status": code, "body": body}
    except Exception as e:
        out["korenet"]["health"] = {"error": str(e)}

    try:
        code, body = http_get("https://api.korenet.cloud/api/info", korenet)
        out["korenet"]["info"] = {"status": code, "body": body}
    except Exception as e:
        out["korenet"]["info"] = {"error": str(e)}

    try:
        code, body = http_get("https://sentinel.korenet.cloud/api/health", sentinel)
        out["sentinel"]["health"] = {"status": code, "body": body}
    except Exception as e:
        out["sentinel"]["health"] = {"error": str(e)}

    try:
        code, body = http_get("https://sentinel.korenet.cloud/api/info", sentinel)
        out["sentinel"]["info"] = {"status": code, "body": body}
    except Exception as e:
        out["sentinel"]["info"] = {"error": str(e)}

    print(json.dumps(out))


if __name__ == "__main__":
    main()
