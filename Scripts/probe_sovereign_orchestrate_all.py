#!/usr/bin/env python3
"""Probe POST /api/v1/sovereign/stack/orchestrate-all and report per-phase status."""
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

from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key  # noqa: E402

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


def _headers(correlation_id: str, token: str | None) -> dict:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _jwt_token() -> str | None:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--swift", default="SBZAZAJJ")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--api-base", default=API_BASE)
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)
    correlation_id = args.correlation_id or f"ORCH-PROBE-{uuid.uuid4().hex[:12].upper()}"
    swift = args.swift.upper()
    vault_id = "STANDBANK_ZAR_CORRIDOR" if swift == "SBZAZAJJ" else f"{swift}_CORRIDOR"
    app_id = f"BANK-ONBOARD-{swift}"

    body = {
        "correlationId": correlation_id,
        "entityId": vault_id,
        "koreId": vault_id,
        "uetr": f"PROBE-{correlation_id}",
        "kipSessionId": f"KIP-{swift}-{correlation_id[:8]}",
        "applicationId": app_id,
        "bankApplicationId": app_id,
        "swiftCode": swift,
        "bic": swift,
    }

    headers = apply_lick_headers(_headers(correlation_id, _jwt_token()), body)
    url = f"{args.api_base.rstrip('/')}/api/v1/sovereign/stack/orchestrate-all"
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=180)
        data: object
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:2000]}
        result = {
            "correlationId": correlation_id,
            "url": url,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": data,
        }
        print(json.dumps(result, indent=2))
        return 0 if resp.ok else 2
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc), "url": url}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
