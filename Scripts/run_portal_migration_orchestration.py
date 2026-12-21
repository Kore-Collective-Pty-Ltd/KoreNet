#!/usr/bin/env python3
"""
Trigger portal migration orchestration against a running NCD portal pod or local instance.

Examples:
  python Scripts/run_portal_migration_orchestration.py --base-url https://ncd.korenet.cloud
  python Scripts/run_portal_migration_orchestration.py \\
      --base-url http://ncd-portal-0.ncd-portal-headless.default.svc.cluster.local:8080 \\
      --token "$PORTAL_MIGRATION_INTERNAL_TOKEN"
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _request(
    method: str,
    url: str,
    token: str | None,
    body: dict | None = None,
) -> dict:
    data = None
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Portal-Migration-Token"] = token
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return {"ok": False, "http_status": exc.code, "body": json.loads(raw)}
        except Exception:
            return {"ok": False, "http_status": exc.code, "body": raw}


def main() -> int:
    parser = argparse.ArgumentParser(description="Portal migration orchestration operator CLI")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("NCD_PORTAL_URL", "https://ncd.korenet.cloud"),
    )
    parser.add_argument("--token", default=os.environ.get("PORTAL_MIGRATION_INTERNAL_TOKEN"))
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--status-only", action="store_true")
    parser.add_argument("--write-evidence", action="store_true")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    report: dict = {"timestamp": datetime.now(timezone.utc).isoformat(), "base_url": base}

    if args.status_only:
        report["status"] = _request("GET", f"{base}/api/internal/migration/status", args.token)
    else:
        report["run"] = _request("POST", f"{base}/api/internal/migration/run", args.token, {})
        report["status"] = _request("GET", f"{base}/api/internal/migration/status", args.token)

    ok = True
    run = report.get("run") or {}
    if run and not run.get("ok", True):
        ok = False
    ver = (run.get("verification") or {}) if run else {}
    if ver and not ver.get("ok", True):
        ok = False

    print(json.dumps(report, indent=2, default=str))

    if args.write_evidence:
        cid = args.correlation_id or datetime.now(timezone.utc).strftime("MIG-PORTAL-%Y%m%d%H%M%S")
        out_dir = REPO_ROOT / "deployments" / "sovereign_evidence" / "migrations"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"portal-migration-orchestration-{cid}.json"
        out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"Evidence: {out}", file=sys.stderr)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
