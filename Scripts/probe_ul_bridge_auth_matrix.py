#!/usr/bin/env python3
"""Probe UL blockchain-bridge health/readiness across three auth modes."""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
PATHS = [
    "/api/v1/universal-ledger/blockchain-bridge/health",
    "/api/v1/universal-ledger/blockchain-bridge/readiness",
]
OVERRIDE_HEADERS = {
    "X-KoreNet-Sovereign-Override": "1",
    "X-KoreNet-Quantum-Sovereign-Override": "1",
    "X-KoreNet-Mtls-Superadmin-Override": "1",
    "X-Sovereign-Stack-Override": "1",
}


def _jwt() -> str | None:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _mode_headers(mode: str, token: str | None) -> dict[str, str]:
    h: dict[str, str] = {"Accept": "application/json", **OVERRIDE_HEADERS}
    if mode == "override_only":
        return h
    if token:
        h["Authorization"] = f"Bearer {token}"
    if mode == "jwt_mtls_override":
        h["X-Client-Cert-Subject"] = "CN=superadmin"
    return h


def run(api_base: str) -> dict:
    correlation_id = f"UL-AUTH-MATRIX-{uuid.uuid4().hex[:12].upper()}"
    token = _jwt()
    matrix: dict = {
        "correlationId": correlation_id,
        "apiBase": api_base,
        "modes": {},
    }
    for mode in ("override_only", "jwt_override", "jwt_mtls_override"):
        headers = _mode_headers(mode, token)
        headers["X-Correlation-Id"] = correlation_id
        rows = []
        for path in PATHS:
            url = f"{api_base}{path}"
            try:
                resp = requests.get(url, headers=headers, timeout=60)
                try:
                    body = resp.json()
                except Exception:
                    body = {"raw": (resp.text or "")[:1500]}
                rows.append(
                    {
                        "path": path,
                        "status": resp.status_code,
                        "ok": resp.ok,
                        "body": body,
                    }
                )
            except Exception as exc:
                rows.append({"path": path, "error": str(exc)})
        matrix["modes"][mode] = rows
    return matrix


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument("--out", default=None, help="Write JSON evidence file")
    args = parser.parse_args()

    report = run(args.api_base)
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    failed = [
        r
        for mode in report.get("modes", {}).values()
        for r in mode
        if not r.get("ok")
    ]
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
