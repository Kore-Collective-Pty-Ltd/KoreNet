#!/usr/bin/env python3
"""Probe BankBridge details and UL bridge health/readiness on api.korenet.cloud."""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")

PROBE_MATRIX = [
    ("GET", "/api/v1/BankBridge/health", False, "BankBridge liveness"),
    ("GET", "/api/v1/BankBridge/readiness", False, "BankBridge readiness"),
    ("GET", "/api/v1/BankBridge/accounts/2506550001/details", True, "BankBridge account details"),
    ("GET", "/api/v1/universal-accounts/health", False, "V1 universal accounts health"),
    ("GET", "/api/v1/universal-accounts/readiness", False, "V1 universal accounts readiness"),
    ("GET", "/api/v1/universal-ledger/blockchain-bridge/health", False, "UL blockchain bridge health"),
    ("GET", "/api/v1/universal-ledger/blockchain-bridge/readiness", False, "UL blockchain bridge readiness"),
    ("GET", "/api/v1/sovereign/stack/health", False, "Sovereign global stack health"),
    ("GET", "/api/v1/sovereign/stack/readiness", False, "Sovereign global stack readiness"),
]


def _jwt() -> str | None:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(token: str | None, sovereign_override: bool) -> dict[str, str]:
    h: dict[str, str] = {"Accept": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    if sovereign_override:
        h.update(
            {
                "X-KoreNet-Sovereign-Override": "1",
                "X-KoreNet-Quantum-Sovereign-Override": "1",
                "X-KoreNet-Mtls-Superadmin-Override": "1",
                "X-Sovereign-Stack-Override": "1",
            }
        )
    return h


def probe(
    api_base: str,
    token: str | None,
    sovereign_override: bool,
    account: str,
) -> dict:
    correlation_id = f"UL-BRIDGE-PROBE-{uuid.uuid4().hex[:12].upper()}"
    headers = _headers(token, sovereign_override)
    headers["X-Correlation-Id"] = correlation_id
    rows = []
    for method, path, needs_auth, label in PROBE_MATRIX:
        url_path = path.replace("2506550001", account)
        url = f"{api_base}{url_path}"
        try:
            resp = requests.request(method, url, headers=headers, timeout=60)
            try:
                body = resp.json()
            except Exception:
                body = {"raw": (resp.text or "")[:1500]}
            rows.append(
                {
                    "label": label,
                    "method": method,
                    "path": url_path,
                    "requires_jwt": needs_auth,
                    "status": resp.status_code,
                    "ok": resp.ok,
                    "body": body,
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "label": label,
                    "method": method,
                    "path": url_path,
                    "requires_jwt": needs_auth,
                    "error": str(exc),
                }
            )
    return {
        "correlationId": correlation_id,
        "apiBase": api_base,
        "sovereignOverride": sovereign_override,
        "hasJwt": bool(token),
        "probes": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument("--account", default="2506550001")
    parser.add_argument("--no-jwt", action="store_true")
    parser.add_argument("--no-override", action="store_true")
    args = parser.parse_args()

    token = None if args.no_jwt else _jwt()
    report = probe(args.api_base, token, not args.no_override, args.account)
    print(json.dumps(report, indent=2))
    failed = [r for r in report["probes"] if not r.get("ok")]
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
