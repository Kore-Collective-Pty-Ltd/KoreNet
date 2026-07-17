#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe attest-only courtesy deposit path (CoreLedger shadow) - no vault-to-account."""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_api_connect import ensure_api_reachable, resolve_api_base, stop_port_forward
from korenet_lick_client import apply_lick_headers, load_dotenv, try_load_production_lick_key

EVIDENCE = (
    REPO_ROOT
    / "deployments"
    / "sovereign_evidence"
    / "fnb_od_courtesy_deposit"
    / "bw-maiden-63143136273-r70m-attest-probe.json"
)

ACCOUNT = "63143136273"
SWIFT = "FIRNZAJJ"
AMOUNT = 70_000_000
LINKED_OD_REF = "KORE-OD-FIRNZAJJ-AE86DDCA4574"


def main() -> int:
    load_dotenv(REPO_ROOT)
    try_load_production_lick_key(REPO_ROOT)

    correlation_id = f"SOV-FNB-BW-CD-{uuid.uuid4().hex[:12].upper()}"
    token = None
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        token = generate_superadmin_jwt_token()
    except Exception:
        token = os.getenv("KORENET_JWT_TOKEN")

    headers = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "true",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    api_base, probe = ensure_api_reachable(resolve_api_base(), headers, auto_port_forward=True)

    def req(method: str, path: str, body: dict | None = None) -> dict:
        url = f"{api_base.rstrip('/')}{path}"
        h = dict(headers)
        if method == "GET":
            resp = requests.get(url, headers=h, timeout=120)
        else:
            body_str = json.dumps(body or {}, separators=(",", ":"), ensure_ascii=False)
            h = apply_lick_headers(h, body_str)
            resp = requests.post(url, headers=h, data=body_str.encode("utf-8"), timeout=120)
        try:
            data = resp.json() if resp.text.strip() else {}
        except Exception:
            data = {"raw": resp.text[:500]}
        return {"path": path, "status_code": resp.status_code, "ok": resp.ok, "body": data}

    report = {
        "correlationId": correlation_id,
        "apiBase": api_base,
        "apiProbe": probe,
        "operation": "courtesy_deposit_attest_probe_only",
        "fundTransfer": False,
        "account": ACCOUNT,
        "swift": SWIFT,
        "amountZar": AMOUNT,
        "linkedOdRef": LINKED_OD_REF,
    }
    report["health"] = req("GET", "/health")
    report["sovereignStatus"] = req("GET", "/api/v1/orchestrator/global/sovereign-override/status")
    report["coreledgerDeposit"] = req(
        "POST",
        "/api/v1/coreledger/deposit",
        {
            "bankId": "FIRNZAJJ_CORRIDOR",
            "bankSwift": SWIFT,
            "bankName": "First National Bank Limited",
            "amount": AMOUNT,
            "currency": "ZAR",
            "depositType": "COURTESY_DEPOSIT",
            "reference": f"COURTESY-DEP-BW-MAIDEN-70M-OD-{LINKED_OD_REF}",
            "depositorName": "BW Maiden",
            "accountNumber": ACCOUNT,
            "overdraftRef": LINKED_OD_REF,
        },
    )
    try:
        opt = requests.options(f"{api_base}/api/transfer/vault-to-account", headers=headers, timeout=30)
        report["transferVaultToAccountOptions"] = {
            "status_code": opt.status_code,
            "allow": opt.headers.get("Allow", ""),
        }
    except Exception as exc:
        report["transferVaultToAccountOptions"] = {"error": str(exc)}

    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "coreledger_http": report["coreledgerDeposit"]["status_code"],
                "coreledger_ok": report["coreledgerDeposit"]["ok"],
                "evidence": str(EVIDENCE),
            },
            indent=2,
        )
    )
    stop_port_forward()
    return 0 if report["coreledgerDeposit"].get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
