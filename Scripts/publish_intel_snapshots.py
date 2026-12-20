#!/usr/bin/env python3
"""Publish live intel domain snapshots into the domain_snapshots registry.

For each configured domain this script:

1. GETs ``{SOURCE_BASE_URL}/api/v1/<domain>/snapshot`` — the live producer
   payload (e.g. the C# ``IntelligenceSnapshotController`` on korenet-api).
2. PUTs the body verbatim to ``{SINK_BASE_URL}/api/v1/<domain>/snapshot`` —
   the FastAPI ``intel_snapshot_router`` publish/read registry that the
   omega*-intelligence upstream clients consume.

The registry is fail-closed (404 SNAPSHOT_NOT_PUBLISHED until first PUT),
so this publisher keeps published domains fresh on a schedule. Payloads are
stored verbatim — the script never reshapes domain data.

Auth: mints a short-lived HS256 JWT from ``JWT_SECRET`` using the same
contract the omega*-intelligence upstream clients use
(``iss=korenet.cloud``, ``aud=api.korenet.cloud``). stdlib only.

Environment:
    JWT_SECRET            HS256 signing secret (required; mount from secret)
    SNAPSHOT_DOMAINS      comma-separated domains (default: sanc,aml)
    SOURCE_BASE_URL       live producer base (default: korenet-api svc :8080)
    SINK_BASE_URL         registry base (default: fastapi svc :8000)
    JWT_ISSUER            default korenet.cloud
    JWT_AUDIENCE          default api.korenet.cloud
    JWT_SUBJECT           default snapshot-publisher
    JWT_TTL_SECONDS       default 300
    REQUEST_TIMEOUT       default 30

Exit code is non-zero if any domain fails, so CronJob failures surface.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def mint_jwt(secret: str, ttl: int) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": os.environ.get("JWT_ISSUER", "korenet.cloud"),
        "aud": os.environ.get("JWT_AUDIENCE", "api.korenet.cloud"),
        "sub": os.environ.get("JWT_SUBJECT", "snapshot-publisher"),
        "iat": now,
        "exp": now + ttl,
        "jti": uuid.uuid4().hex,
    }
    signing_input = (
        _b64url(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + _b64url(json.dumps(payload, separators=(",", ":")).encode())
    )
    signature = hmac.new(
        secret.encode(), signing_input.encode(), hashlib.sha256
    ).digest()
    return f"{signing_input}.{_b64url(signature)}"


def _request(
    method: str, url: str, token: str, body: bytes | None
) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    timeout = float(os.environ.get("REQUEST_TIMEOUT", "30"))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def publish_domain(domain: str, token: str, source: str, sink: str) -> bool:
    get_url = f"{source}/api/v1/{domain}/snapshot"
    status, raw = _request("GET", get_url, token, None)
    if status != 200:
        print(
            f"[{domain}] source GET failed: HTTP {status} {raw[:200]!r}",
            file=sys.stderr,
        )
        return False
    try:
        payload = json.loads(raw)
    except Exception as exc:
        print(f"[{domain}] source GET returned invalid JSON: {exc}", file=sys.stderr)
        return False
    if not isinstance(payload, dict) or not payload:
        print(
            f"[{domain}] source GET returned empty/non-object payload", file=sys.stderr
        )
        return False

    put_url = f"{sink}/api/v1/{domain}/snapshot"
    status, raw = _request("PUT", put_url, token, json.dumps(payload).encode())
    if status != 200:
        print(
            f"[{domain}] sink PUT failed: HTTP {status} {raw[:200]!r}", file=sys.stderr
        )
        return False
    print(f"[{domain}] published ({len(raw)} bytes ack)")
    return True


def main() -> int:
    secret = (os.environ.get("JWT_SECRET") or "").strip()
    if not secret:
        print("JWT_SECRET is required", file=sys.stderr)
        return 2
    domains = [
        d.strip()
        for d in os.environ.get("SNAPSHOT_DOMAINS", "sanc,aml").split(",")
        if d.strip()
    ]
    if not domains:
        print("SNAPSHOT_DOMAINS is empty", file=sys.stderr)
        return 2
    source = os.environ.get(
        "SOURCE_BASE_URL", "http://korenet-api.default.svc.cluster.local:8080"
    ).rstrip("/")
    sink = os.environ.get(
        "SINK_BASE_URL",
        "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
    ).rstrip("/")
    token = mint_jwt(secret, int(os.environ.get("JWT_TTL_SECONDS", "300")))

    failures = 0
    for domain in domains:
        if not publish_domain(domain, token, source, sink):
            failures += 1
    if failures:
        print(f"{failures}/{len(domains)} domain(s) failed to publish", file=sys.stderr)
        return 1
    print(f"published {len(domains)} domain snapshot(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
