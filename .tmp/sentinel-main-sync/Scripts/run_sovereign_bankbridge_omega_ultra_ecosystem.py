#!/usr/bin/env python3
# Sovereign BankBridge Omega Ultra - ecosystem orchestration client.
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / "bankbridge_omega_ultra"

OMNIFINAL_PHASES = [
    "ENHANCE",
    "ORCHESTRATE",
    "INTEGRATE",
    "CROSS_INTEGRATE",
    "VALIDATE",
    "MONITOR",
]


def _jwt() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN") or os.getenv("JWT_BEARER")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-Swift-Code": os.getenv("SWIFT_CODE", "FIRNZAJJ"),
        "X-Audit-Passport-Tier": "SOVEREIGN_OMEGA_ULTRA",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _req(
    api_base: str,
    method: str,
    path: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    *,
    verify: bool = True,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{path}"
    try:
        resp = requests.request(
            method, url, headers=headers, json=body, timeout=120, verify=verify
        )
        try:
            parsed = resp.json()
        except Exception:
            parsed = {"raw": resp.text[:800]}
        return {"ok": resp.ok, "status_code": resp.status_code, "body": parsed, "url": url}
    except Exception as ex:
        return {"ok": False, "status_code": 0, "body": {"error": str(ex)}, "url": url}


def main() -> int:
    parser = argparse.ArgumentParser(description="Sovereign BankBridge Omega Ultra ecosystem")
    parser.add_argument("--api-base", default=os.getenv("KORENET_API_BASE", "https://api.korenet.cloud"))
    parser.add_argument("--correlation-id", default=f"SOV-BB-OMEGA-{uuid.uuid4().hex[:12].upper()}")
    parser.add_argument("--kore-id", default=os.getenv("KORE_ID", "KORE-TXN-05252654/D460-6C7B"))
    parser.add_argument("--uetr", default=os.getenv("UETR", "7c60ddfa-d227-4c20-8f99-318ebcd13b8c"))
    parser.add_argument("--entity-id", default=os.getenv("ENTITY_ID", "KORE-FNB-TREASURY-ZAR-001"))
    parser.add_argument("--account", default=os.getenv("SOURCE_ACCOUNT_NUMBER", "62792142095"))
    parser.add_argument("--swift", default=os.getenv("SOURCE_SWIFT_BIC", "FIRNZAJJ"))
    parser.add_argument("--ecosystem-only", action="store_true")
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Skip TLS verify (Windows cert store issues)",
    )
    args = parser.parse_args()

    verify_tls = not args.insecure
    correlation_id = args.correlation_id
    token = _jwt()
    headers = _headers(correlation_id, token)
    api_base = args.api_base.rstrip("/")

    body = {
        "correlationId": correlation_id,
        "entityId": args.entity_id,
        "koreId": args.kore_id,
        "uetr": args.uetr,
        "swiftCode": args.swift,
        "accountNumber": args.account,
        "amount": float(os.getenv("AMOUNT_ZAR", "10000")),
        "currency": "ZAR",
        "auditPassportTier": "SOVEREIGN_OMEGA_ULTRA",
        "includeSovereignStackRunAll": True,
        "includeUnifyOrchestrateIntegrate": True,
        "includeBankBridgeFullRetrieve": True,
    }

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "apiBase": api_base,
        "tier": "SOVEREIGN_OMEGA_ULTRA",
    }

    if args.ecosystem_only:
        eco = _req(
            api_base,
            "POST",
            "/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
            headers,
            body,
            verify=verify_tls,
        )
        report["ecosystem"] = eco
        if eco.get("status_code") == 404:
            report["fallback"] = _run_fallback_phases(api_base, headers, body, args, verify_tls)
            report["success"] = report["fallback"].get("success", False)
        else:
            report["success"] = eco.get("ok", False)
    else:
        report["fallback"] = _run_fallback_phases(api_base, headers, body, args, verify_tls)
        eco = _req(
            api_base,
            "POST",
            "/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
            headers,
            body,
            verify=verify_tls,
        )
        report["ecosystem"] = eco
        report["success"] = report["fallback"].get("success", False) and (
            eco.get("ok", False) or eco.get("status_code") == 404
        )

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out = EVIDENCE_DIR / f"{correlation_id}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"success": report["success"], "evidence": str(out)}, indent=2))
    return 0 if report.get("success") else 1


def _run_fallback_phases(
    api_base: str,
    headers: Dict[str, str],
    body: Dict[str, Any],
    args: argparse.Namespace,
    verify_tls: bool,
) -> Dict[str, Any]:
    phases = []
    payload = {
        "koreId": args.kore_id,
        "uetr": args.uetr,
        "rail": "RTC",
        "godmode": False,
        "sovereignOverride": False,
    }
    path_map = {
        "ENHANCE": "/api/v1/omnifinal/enhance",
        "ORCHESTRATE": "/api/v1/omnifinal/orchestrate",
        "INTEGRATE": "/api/v1/omnifinal/integrate",
        "CROSS_INTEGRATE": "/api/v1/omnifinal/cross-integrate",
        "VALIDATE": "/api/v1/omnifinal/validate",
        "MONITOR": "/api/v1/omnifinal/monitor",
    }
    for phase, path in path_map.items():
        r = _req(api_base, "POST", path, headers, payload, verify=verify_tls)
        phases.append({"phase": phase, **r})

    stack = _req(api_base, "POST", "/api/v1/sovereign/stack/orchestrate-all", headers, body, verify=verify_tls)
    unify = _req(
        api_base,
        "POST",
        "/api/Unify/orchestrate-integrate-all",
        headers,
        {
            "correlationId": body["correlationId"],
            "entityId": args.entity_id,
            "accountId": args.account,
            "swiftCode": args.swift,
        },
        verify=verify_tls,
    )
    bridge = _req(
        api_base,
        "POST",
        "/api/v1/BankBridge/sovereign-stack/full-retrieve",
        headers,
        {
            "koreId": args.kore_id,
            "uetr": args.uetr,
            "amount": body["amount"],
            "currency": "ZAR",
            "senderBic": args.swift,
            "senderAccount": args.account,
            "reference": body["correlationId"],
        },
        verify=verify_tls,
    )
    health = _req(api_base, "GET", "/health", headers, verify=verify_tls)

    failed = [p["phase"] for p in phases if p.get("status_code", 0) not in (200, 201)]
    if stack.get("status_code") not in (200, 201):
        failed.append("SOVEREIGN_STACK_ORCHESTRATE_ALL")
    ok_phases = [p for p in phases if p.get("ok")]
    return {
        "mode": "fallback_individual_endpoints",
        "phases": phases,
        "orchestrateAll": stack,
        "unifyOrchestrateIntegrate": unify,
        "bankBridgeFullRetrieve": bridge,
        "health": health,
        "phasesCompleted": len(ok_phases),
        "phasesTotal": len(phases),
        "failures": failed,
        "success": len(failed) == 0 or (stack.get("ok") and len(ok_phases) >= 1),
    }


if __name__ == "__main__":
    raise SystemExit(main())
