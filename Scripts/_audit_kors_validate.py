#!/usr/bin/env python3
import base64
import hashlib
import hmac
import json
import subprocess
import time
import urllib.error
import urllib.request


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


secret = base64.b64decode(
    subprocess.check_output(
        [
            "kubectl",
            "-n",
            "default",
            "get",
            "secret",
            "korenet-secrets",
            "-o",
            "jsonpath={.data.jwt-secret}",
        ]
    )
).decode()
now = int(time.time())
kid = b64u(hashlib.sha256(secret.encode()).digest()[:8])
header = {"alg": "HS256", "typ": "JWT", "kid": kid}
payload = {
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "kors-golive-service",
    "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
    "service": "kors-golive",
    "auth_time": str(now),
    "iat": now,
    "nbf": now,
    "exp": now + 3600,
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
}
si = f"{b64u(json.dumps(header, separators=(',', ':')).encode())}.{b64u(json.dumps(payload, separators=(',', ':')).encode())}"
token = f"{si}.{b64u(hmac.new(secret.encode(), si.encode(), hashlib.sha256).digest())}"
req = urllib.request.Request(
    "https://kors-golive.korenet.cloud/api/v1/golive/validate",
    method="POST",
    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
)
try:
    with urllib.request.urlopen(req, timeout=120) as resp:
        status = resp.status
        body = resp.read().decode()
except urllib.error.HTTPError as exc:
    status = exc.code
    body = exc.read().decode()

data = json.loads(body)
print(
    json.dumps(
        {
            "httpStatus": status,
            "allHealthy": data.get("allHealthy"),
            "haltReason": data.get("haltReason"),
        },
        indent=2,
    )
)
for section in ("components", "infrastructure"):
    block = data.get(section) or {}
    unhealthy = {k: v for k, v in block.items() if not v.get("isHealthy")}
    if unhealthy:
        print(section, "unhealthy:")
        for key, val in unhealthy.items():
            print(f"  - {key}: {val.get('status')} ({val.get('errorMessage')})")
