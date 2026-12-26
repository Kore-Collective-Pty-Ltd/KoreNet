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


secret_b64 = subprocess.check_output(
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
secret = base64.b64decode(secret_b64).decode()
issuer = "korenet.cloud"
aud = "api.korenet.cloud"
now = int(time.time())


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


kid = b64u(hashlib.sha256(secret.encode()).digest()[:8])
header = {"alg": "HS256", "typ": "JWT", "kid": kid}
payload = {
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier": "kors-golive-service",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name": "kors-golive-service",
    "http://schemas.microsoft.com/ws/2008/06/identity/claims/role": "superadmin",
    "service": "kors-golive",
    "auth_time": str(now),
    "iat": now,
    "nbf": now,
    "exp": now + 3600,
    "iss": issuer,
    "aud": aud,
}
si = f"{b64u(json.dumps(header, separators=(',', ':')).encode())}.{b64u(json.dumps(payload, separators=(',', ':')).encode())}"
token = f"{si}.{b64u(hmac.new(secret.encode(), si.encode(), hashlib.sha256).digest())}"

for url in [
    "https://kors-golive.korenet.cloud/api/v1/golive/validate",
    "https://kors-golive.korenet.cloud/api/v1/golive/execute",
    "https://kors-golive.korenet.cloud/health",
]:
    req = urllib.request.Request(
        url,
        method="POST" if "golive" in url else "GET",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = resp.read()
            print(url, resp.status, body[:800])
    except urllib.error.HTTPError as exc:
        print(url, exc.code, exc.read()[:800])
