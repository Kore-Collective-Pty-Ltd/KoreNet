#!/usr/bin/env python3
"""
Probe welcome-pack bank onboarding status and classify outstanding accounts.

Reads each welcome-pack bank-config.yaml, queries enhanced onboarding workflow
status when API credentials are available, and writes outstanding slug list.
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

REPO = Path(__file__).resolve().parents[1]
WELCOME_PACKS = REPO / "welcome-packs"
API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
STATUS_PATH = "/api/onboard/enhanced/orchestration/status/{application_id}"

COMPLETE_STATUSES = frozenset(
    {
        "COMPLETE",
        "COMPLETED",
        "ACTIVATED",
        "ACTIVE",
        "GO_LIVE",
        "GOLIVE",
        "SUCCESS",
    }
)


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"PROBE-BANK-{uuid.uuid4().hex[:16].upper()}"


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


def _jwt_token() -> Optional[str]:
    try:
        sys.path.insert(0, str(REPO))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _load_banks(bank_filter: str) -> List[Dict[str, str]]:
    banks: List[Dict[str, str]] = []
    filter_slugs = {s.strip() for s in bank_filter.split(",") if s.strip()}
    for cfg in sorted(WELCOME_PACKS.glob("*/config/bank-config.yaml")):
        slug = cfg.parent.parent.name
        if filter_slugs and slug not in filter_slugs:
            continue
        with cfg.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        bank = data.get("bank") or {}
        swift = (bank.get("swiftCode") or slug.upper().replace("-", "")[:11]).strip()
        name = (bank.get("name") or slug).strip()
        app_id = f"BANK-ONBOARD-{swift}"
        banks.append(
            {
                "slug": slug,
                "swift": swift,
                "name": name,
                "applicationId": app_id,
            }
        )
    return banks


def _extract_status(body: Any) -> str:
    if not isinstance(body, dict):
        return "UNKNOWN"
    for key in ("overallStatus", "status", "workflowStatus", "phase"):
        raw = body.get(key)
        if raw:
            return str(raw).upper()
    steps = body.get("steps") or body.get("workflowSteps") or []
    if isinstance(steps, list) and steps:
        last = steps[-1]
        if isinstance(last, dict):
            return str(last.get("status") or last.get("step") or "UNKNOWN").upper()
    return "UNKNOWN"


def _fetch_status(application_id: str, headers: Dict[str, str]) -> Dict[str, Any]:
    url = f"{API_BASE}{STATUS_PATH.format(application_id=application_id)}"
    try:
        resp = requests.get(url, headers=headers, timeout=45)
        try:
            body = resp.json()
        except Exception:
            body = {"raw": (resp.text or "")[:500]}
        return {
            "applicationId": application_id,
            "statusCode": resp.status_code,
            "ok": resp.ok,
            "workflowStatus": _extract_status(body),
            "body": body if isinstance(body, dict) else {"raw": str(body)[:500]},
        }
    except Exception as exc:
        return {
            "applicationId": application_id,
            "ok": False,
            "error": str(exc),
            "workflowStatus": "UNREACHABLE",
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe outstanding bank onboarding")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--banks", default="", help="Comma-separated welcome-pack slugs")
    parser.add_argument("--output-json", default="")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip live API probe; mark all banks as outstanding for planning",
    )
    args = parser.parse_args()

    correlation_id = _correlation_id(args.correlation_id)
    banks = _load_banks(args.banks)
    token = None if args.offline else _jwt_token()
    headers = _sovereign_headers(correlation_id, token)

    rows: List[Dict[str, Any]] = []
    outstanding: List[str] = []
    complete: List[str] = []

    for bank in banks:
        if args.offline or not token:
            row = {
                **bank,
                "workflowStatus": "UNKNOWN",
                "outstanding": True,
                "reason": "offline_or_no_token",
            }
            outstanding.append(bank["slug"])
        else:
            status = _fetch_status(bank["applicationId"], headers)
            wf = str(status.get("workflowStatus", "UNKNOWN")).upper()
            is_complete = wf in COMPLETE_STATUSES or (
                status.get("ok") and wf.endswith("COMPLETE")
            )
            row = {
                **bank,
                "workflowStatus": wf,
                "outstanding": not is_complete,
                "probe": status,
            }
            if is_complete:
                complete.append(bank["slug"])
            else:
                outstanding.append(bank["slug"])
        rows.append(row)

    report: Dict[str, Any] = {
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "totalBanks": len(rows),
        "completeCount": len(complete),
        "outstandingCount": len(outstanding),
        "completeSlugs": sorted(complete),
        "outstandingSlugs": sorted(outstanding),
        "banks": rows,
    }

    if args.output_json:
        out = Path(args.output_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        report["evidencePath"] = str(out)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
