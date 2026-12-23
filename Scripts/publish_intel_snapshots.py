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
stored verbatim except for canonicalizing watchlist-entry source labels to
the consumer enum (uk->hmt, unknown->other); no domain data is reshaped.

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
    REQUEST_RETRIES       transient transport retries (default: 1)

Exit code is non-zero if any domain fails, so CronJob failures surface.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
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


_TRANSIENT_TRANSPORT_ERRORS = (
    TimeoutError,
    ConnectionError,
    http.client.IncompleteRead,
    http.client.RemoteDisconnected,
)


def _is_transient_transport(exc: BaseException) -> bool:
    if isinstance(exc, _TRANSIENT_TRANSPORT_ERRORS):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, _TRANSIENT_TRANSPORT_ERRORS):
            return True
        detail = str(reason).lower()
        return "timed out" in detail or "temporarily unavailable" in detail
    return False


def _request(
    method: str, url: str, token: str, body: bytes | None
) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    timeout = float(os.environ.get("REQUEST_TIMEOUT", "30"))
    attempts = int(os.environ.get("REQUEST_RETRIES", "1")) + 1
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
        ) as exc:
            transient = _is_transient_transport(exc)
            detail = f"{type(exc).__name__}: {exc}"
            if not transient or attempt == attempts:
                print(
                    f"{method} {url} transport failure after "
                    f"{attempt}/{attempts} attempt(s), timeout={timeout}s: {detail}",
                    file=sys.stderr,
                )
                raise
            delay = min(5, 2 ** (attempt - 1))
            print(
                f"{method} {url} transient transport failure on "
                f"{attempt}/{attempts}; retrying in {delay}s: {detail}",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise RuntimeError("unreachable")



# Canonical watchlist source labels accepted by the omega30-sanctions-intelligence
# WatchlistSource enum: ofac/un/eu/hmt/other. The upstream UK OFSI feed labels
# entries "uk"; map it to its canonical family "hmt" (UK HM Treasury / OFSI
# consolidated). Any other unknown label maps to "other" so one bad feed label
# cannot 500 every consumer report.
_SOURCE_LABEL_MAP = {"uk": "hmt"}
_SOURCE_LABELS = {"ofac", "un", "eu", "hmt", "other"}


def normalize_watchlist_sources(node) -> int:
    """Recursively rewrite watchlist-entry source labels to the canonical set.

    Returns the number of entries rewritten. Walks the whole payload so it is
    robust to whichever key the producer nests the watchlist under.
    """
    fixed = 0
    if isinstance(node, dict):
        src = node.get("source")
        if isinstance(src, str) and ("name" in node or "id" in node):
            low = src.strip().lower()
            if low in _SOURCE_LABEL_MAP:
                node["source"] = _SOURCE_LABEL_MAP[low]
                fixed += 1
            elif low not in _SOURCE_LABELS:
                node["source"] = "other"
                fixed += 1
        for value in node.values():
            fixed += normalize_watchlist_sources(value)
    elif isinstance(node, list):
        for item in node:
            fixed += normalize_watchlist_sources(item)
    return fixed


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

    rewritten = normalize_watchlist_sources(payload)
    if rewritten:
        print(f"[{domain}] normalized {rewritten} watchlist source label(s)")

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
