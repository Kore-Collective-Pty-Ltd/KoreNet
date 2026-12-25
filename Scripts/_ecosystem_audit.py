#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sovereign ecosystem health audit - public endpoints + KORS Section 1 validation."""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PUBLIC_CHECKS = [
    ("KoreNet API", "https://api.korenet.cloud/health"),
    ("PNR Control Plane", "https://pnr.korenet.cloud/health"),
    ("KORS Go-Live", "https://kors-golive.korenet.cloud/health/live"),
    ("Sentinel", "https://sentinel.korenet.cloud/health"),
    ("GBCC", "https://gbcc.korenet.cloud/health"),
]


def probe(name: str, url: str) -> dict:
    req = urllib.request.Request(
        url, method="GET", headers={"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read(500).decode("utf-8", errors="replace")
            return {
                "name": name,
                "url": url,
                "ok": 200 <= resp.status < 300,
                "status": resp.status,
                "sample": body[:160],
            }
    except urllib.error.HTTPError as exc:
        detail = exc.read(500).decode("utf-8", errors="replace")
        return {
            "name": name,
            "url": url,
            "ok": False,
            "status": exc.code,
            "sample": detail[:160],
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "name": name,
            "url": url,
            "ok": False,
            "status": None,
            "sample": str(exc)[:160],
        }


def main() -> int:
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "public": [probe(n, u) for n, u in PUBLIC_CHECKS],
    }
    audit_script = Path(__file__).with_name("_audit_kors_validate.py")
    audit = subprocess.run(
        [sys.executable, str(audit_script)], capture_output=True, text=True, check=False
    )
    report["korsSection1"] = audit.stdout.strip() or audit.stderr.strip()
    ok_public = all(item["ok"] for item in report["public"])
    ok_kors = '"allHealthy": true' in report["korsSection1"]
    report["overallOk"] = ok_public and ok_kors
    print(json.dumps(report, indent=2))
    return 0 if report["overallOk"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
