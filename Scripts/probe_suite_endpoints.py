#!/usr/bin/env python3
"""Smoke-test NCD, CRM, Academy, tenant, SARB, and ABSA endpoints (TLS + HTTP)."""
from __future__ import annotations

import json
import socket
import ssl
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional

CHECKS = [
    ("suite", "https://suite.korenet.cloud/health/live"),
    ("tenant", "https://tenant.korenet.cloud/healthz"),
    ("tenants", "https://tenants.korenet.cloud/healthz"),
    ("sarb", "https://sarb.korenet.cloud/healthz"),
    ("absa", "https://absa.korenet.cloud/healthz"),
    ("portal", "https://portal.korenet.cloud/healthz"),
    ("korenet-cloud", "https://korenet.cloud/healthz"),
    ("crm", "https://crm.korenet.cloud/health"),
    ("ncd", "https://ncd.korenet.cloud/health"),
    ("academy", "https://academy.korenet.cloud/health/ready"),
]


@dataclass
class Result:
    name: str
    url: str
    ok: bool
    status: Optional[int]
    ssl_ok: bool
    ssl_subject: str
    ssl_issuer: str
    error: str
    body_snip: str


def _ssl_probe(host: str, port: int = 443) -> tuple[bool, str, str, str]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=12) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                subject = dict(x[0] for x in cert.get("subject", ()))
                issuer = dict(x[0] for x in cert.get("issuer", ()))
                cn = subject.get("commonName", "")
                org = issuer.get("organizationName", "")
                return True, cn, org, ""
    except Exception as exc:
        return False, "", "", str(exc)


def _http_get(url: str) -> tuple[Optional[int], str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "KoreNet-suite-probe/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read(800).decode("utf-8", errors="replace")
            return resp.status, body[:240], ""
    except urllib.error.HTTPError as exc:
        body = exc.read(400).decode("utf-8", errors="replace")
        return exc.code, body[:240], ""
    except Exception as exc:
        return None, "", str(exc)


def run_check(name: str, url: str) -> Result:
    host = url.split("//", 1)[1].split("/", 1)[0]
    ssl_ok, subj, issuer, ssl_err = _ssl_probe(host)
    status, body, http_err = _http_get(url)
    ok = ssl_ok and status is not None and 200 <= status < 400 and not http_err
    err = "; ".join(x for x in (ssl_err, http_err) if x)
    return Result(name, url, ok, status, ssl_ok, subj, issuer, err, body)


def main() -> int:
    results = [run_check(n, u) for n, u in CHECKS]
    print(json.dumps([r.__dict__ for r in results], indent=2))
    failed = [r for r in results if not r.ok]
    print("\nSUMMARY")
    for r in results:
        mark = "PASS" if r.ok else "FAIL"
        print(f"  [{mark}] {r.name:14} status={r.status} ssl={r.ssl_subject or r.error}")
    if failed:
        print(f"\n{len(failed)} failure(s)")
        return 1
    print(f"\nAll {len(results)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
