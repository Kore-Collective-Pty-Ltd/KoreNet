#!/usr/bin/env python3
"""
Backfill pending bank onboarding admin_approval steps and re-initiate workflows
under global sovereign stack override (correlationId required for audit).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WELCOME_PACKS = REPO_ROOT / "welcome-packs"
API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
INITIATE_PATH = "/api/onboard/enhanced/orchestration/initiate"
STATUS_PATH = "/api/onboard/enhanced/orchestration/status/{application_id}"
OVERRIDE_STATUS_PATH = "/api/v1/orchestrator/global/sovereign-override/status"


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-BACKFILL-{uuid.uuid4().hex[:16].upper()}"


def _sovereign_headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _load_banks() -> List[Dict[str, str]]:
    banks: List[Dict[str, str]] = []
    for cfg in sorted(WELCOME_PACKS.glob("*/config/bank-config.yaml")):
        slug = cfg.parent.parent.name
        with cfg.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        bank = data.get("bank") or {}
        swift = (bank.get("swiftCode") or slug.upper().replace("-", "")[:11]).strip()
        name = (bank.get("name") or slug).strip()
        app_id = f"BANK-ONBOARD-{swift}"
        banks.append({"slug": slug, "swift": swift, "name": name, "applicationId": app_id})
    return banks


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return os.getenv("KORENET_JWT_TOKEN")


def _get(url: str, headers: Dict[str, str], timeout: int = 60) -> requests.Response:
    return requests.get(url, headers=headers, timeout=timeout)


def _post(url: str, headers: Dict[str, str], body: Dict[str, Any], timeout: int = 120) -> requests.Response:
    return requests.post(url, headers=headers, json=body, timeout=timeout)


def check_override_active(headers: Dict[str, str]) -> Dict[str, Any]:
    url = f"{API_BASE}{OVERRIDE_STATUS_PATH}"
    resp = _get(url, headers)
    try:
        payload = resp.json()
    except Exception:
        payload = {"raw": resp.text[:500], "status_code": resp.status_code}
    return {"url": url, "status_code": resp.status_code, "body": payload}


def initiate_workflow(
    application_id: str,
    headers: Dict[str, str],
    triggered_by: str,
    dry_run: bool,
) -> Dict[str, Any]:
    if dry_run:
        return {"applicationId": application_id, "dryRun": True, "action": "would_initiate"}
    url = f"{API_BASE}{INITIATE_PATH}"
    body = {"applicationId": application_id, "triggeredBy": triggered_by}
    resp = _post(url, headers, body)
    try:
        data = resp.json() if resp.text.strip() else {"raw": ""}
    except Exception:
        data = {"raw": resp.text[:500]}
    if not resp.ok and isinstance(data, dict) and "error" not in data and resp.text.strip():
        data["error"] = resp.text[:500]
    return {
        "applicationId": application_id,
        "status_code": resp.status_code,
        "ok": resp.ok,
        "body": data,
    }


def fetch_workflow_status(application_id: str, headers: Dict[str, str]) -> Dict[str, Any]:
    url = f"{API_BASE}{STATUS_PATH.format(application_id=application_id)}"
    resp = _get(url, headers)
    try:
        return {"status_code": resp.status_code, "body": resp.json()}
    except Exception:
        return {"status_code": resp.status_code, "body": {"raw": resp.text[:500]}}


def main() -> int:
    parser = argparse.ArgumentParser(description="Sovereign bank onboarding backfill + re-initiate")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--banks", default="", help="Comma-separated welcome-pack slugs (default: all)")
    parser.add_argument("--skip-override-check", action="store_true")
    parser.add_argument("--triggered-by", default="sovereign_stack_override_backfill")
    parser.add_argument(
        "--full",
        action="store_true",
        help="Run full sovereign onboarding (all API tracks, profile activation, KIP, vault, etc.)",
    )
    args = parser.parse_args()

    if args.full:
        import subprocess

        cmd = [sys.executable, str(REPO_ROOT / "Scripts" / "run_full_sovereign_bank_onboarding_all.py")]
        if args.correlation_id:
            cmd.extend(["--correlation-id", args.correlation_id])
        if args.dry_run:
            cmd.append("--dry-run")
        if args.banks:
            cmd.extend(["--banks", args.banks])
        return subprocess.call(cmd)

    correlation_id = _correlation_id(args.correlation_id)
    token = _jwt_token()
    headers = _sovereign_headers(correlation_id, token)

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "dryRun": args.dry_run,
    }

    if not args.skip_override_check:
        report["sovereignOverrideStatus"] = check_override_active(headers)

    filter_slugs = {s.strip() for s in args.banks.split(",") if s.strip()}
    banks = _load_banks()
    if filter_slugs:
        banks = [b for b in banks if b["slug"] in filter_slugs]

    results: List[Dict[str, Any]] = []
    for bank in banks:
        app_id = bank["applicationId"]
        prior = fetch_workflow_status(app_id, headers)
        entry: Dict[str, Any] = {
            "slug": bank["slug"],
            "swift": bank["swift"],
            "name": bank["name"],
            "applicationId": app_id,
            "priorStatus": prior,
        }
        entry["initiate"] = initiate_workflow(
            app_id, headers, args.triggered_by, args.dry_run
        )
        if not args.dry_run and entry["initiate"].get("ok"):
            entry["postStatus"] = fetch_workflow_status(app_id, headers)
        results.append(entry)

    report["banksProcessed"] = len(results)
    report["results"] = results

    out_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / "bank_onboarding_backfill"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"backfill-{correlation_id}.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"correlationId": correlation_id, "evidence": str(out_file), "banks": len(results)}, indent=2))

    failed = [r for r in results if not r.get("initiate", {}).get("ok") and not args.dry_run]
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
