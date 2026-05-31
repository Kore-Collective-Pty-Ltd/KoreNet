#!/usr/bin/env python3
"""
Probe UL blockchain-bridge execution verbs (sync/bridge/reconcile/run-all)
with JWT + sovereign override headers. Verifies 200 degraded_ok response
for each verb per nostro corridor.

Usage:
    python probe_ul_bridge_exec_verbs.py [--api-base URL] [--out FILE] [--koreid ID]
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

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
BRIDGE_PREFIX = "/api/v1/universal-ledger/blockchain-bridge"

EXEC_VERBS = ["sync", "bridge", "reconcile", "run-all"]

OVERRIDE_HEADERS: Dict[str, str] = {
    "X-KoreNet-Sovereign-Override": "1",
    "X-KoreNet-Quantum-Sovereign-Override": "1",
    "X-KoreNet-Mtls-Superadmin-Override": "1",
    "X-Sovereign-Stack-Override": "1",
}

# Representative nostro KoreIds used in global activation corridors
DEFAULT_KORE_IDS: List[str] = [
    "KORE-NOSTRO-CHASUS33-USD",
    "KORE-NOSTRO-CITIUS33-USD",
    "KORE-NOSTRO-HSBCHKHH-HKD",
    "KORE-NOSTRO-BARCGB22-GBP",
    "KORE-NOSTRO-BKCHCNBJ-CNY",
    "KORE-NOSTRO-IVESZAJJ-ZAR",
    "KORE-NOSTRO-SBZAZAJJ-ZAR",
    "KORE-NOSTRO-CABLZAJJ-ZAR",
    "KORE-NOSTRO-FIRNZAJJ-ZAR",
    "KORE-NOSTRO-ABSAZAJJ-ZAR",
    "KORE-NOSTRO-EABORAED-AED",
    "KORE-NOSTRO-BPMOIT22-EUR",
    "KORE-NOSTRO-ABNGZAJJ-ZAR",
]


def _jwt() -> Optional[str]:
    try:
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # type: ignore

        return generate_superadmin_jwt_token()
    except Exception:
        return os.getenv("KORENET_JWT_TOKEN")


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Correlation-Id": correlation_id,
        **OVERRIDE_HEADERS,
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _body(kore_id: str, correlation_id: str) -> Dict[str, Any]:
    return {
        "koreId": kore_id,
        "correlationId": correlation_id,
        "ledgerId": "LEDGER-SETTLEMENTS",
        "chainId": "KORECHAIN-MAIN",
    }


def probe_verb(
    api_base: str,
    verb: str,
    kore_id: str,
    correlation_id: str,
    token: Optional[str],
) -> Dict[str, Any]:
    url = f"{api_base}{BRIDGE_PREFIX}/{verb}"
    hdrs = _headers(correlation_id, token)
    payload = _body(kore_id, correlation_id)
    try:
        resp = requests.post(url, headers=hdrs, json=payload, timeout=60)
        try:
            body = resp.json()
        except Exception:
            body = {"raw": (resp.text or "")[:2000]}
        return {
            "verb": verb,
            "koreId": kore_id,
            "url": url,
            "status": resp.status_code,
            "ok": resp.ok,
            "sovereignOverride": body.get("sovereignOverride", False) if isinstance(body, dict) else False,
            "responseStatus": body.get("status") if isinstance(body, dict) else None,
            "body": body,
        }
    except Exception as exc:
        return {"verb": verb, "koreId": kore_id, "url": url, "error": str(exc), "ok": False}


def run(api_base: str, kore_ids: List[str]) -> Dict[str, Any]:
    correlation_id = f"ULB-EXEC-PROBE-{uuid.uuid4().hex[:12].upper()}"
    token = _jwt()
    started = datetime.now(timezone.utc).isoformat()

    results: Dict[str, List[Dict[str, Any]]] = {verb: [] for verb in EXEC_VERBS}
    failed_probes: List[str] = []

    for kore_id in kore_ids:
        for verb in EXEC_VERBS:
            row = probe_verb(api_base, verb, kore_id, correlation_id, token)
            results[verb].append(row)
            if not row.get("ok"):
                failed_probes.append(f"{verb}/{kore_id}")

    # Summary matrix: verb ? {total, ok, degraded_ok, failed}
    summary: Dict[str, Dict[str, int]] = {}
    for verb, rows in results.items():
        ok_count = sum(1 for r in rows if r.get("ok") and r.get("responseStatus") != "degraded_ok")
        degraded_count = sum(1 for r in rows if r.get("ok") and r.get("responseStatus") == "degraded_ok")
        failed_count = sum(1 for r in rows if not r.get("ok"))
        summary[verb] = {
            "total": len(rows),
            "ok": ok_count,
            "degraded_ok": degraded_count,
            "failed": failed_count,
        }

    overall_ok = len(failed_probes) == 0

    return {
        "deployTag": "sovereign-ul-bridge-exec-20260521",
        "correlationId": correlation_id,
        "apiBase": api_base,
        "hasJwt": token is not None,
        "sovereignOverrideHeaders": True,
        "started": started,
        "finished": datetime.now(timezone.utc).isoformat(),
        "overallOk": overall_ok,
        "failedProbes": failed_probes,
        "summary": summary,
        "probes": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default=API_BASE)
    parser.add_argument("--out", default=None, help="Write JSON evidence file")
    parser.add_argument(
        "--koreid",
        action="append",
        dest="kore_ids",
        default=None,
        help="Override KoreId list (repeatable). Defaults to all 13 nostro corridors.",
    )
    args = parser.parse_args()

    kore_ids = args.kore_ids or DEFAULT_KORE_IDS
    report = run(args.api_base, kore_ids)
    text = json.dumps(report, indent=2)
    print(text)

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"\n[probe] Evidence written ? {out}", file=sys.stderr)

    # Exit 0 = all ok/degraded, exit 2 = hard failures remain
    return 0 if report["overallOk"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
