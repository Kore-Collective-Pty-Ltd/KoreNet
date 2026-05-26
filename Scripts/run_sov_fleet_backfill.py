#!/usr/bin/env python3
"""Operator batch: MS/Citi re-seal, SA 8 banks, US correspondent fleet (SOV-FLEET-BACKFILL)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORRELATION = "SOV-FLEET-BACKFILL-20260521"


def _run(script: str, args: List[str]) -> Dict[str, Any]:
    path = REPO_ROOT / "Scripts" / script
    cmd = [sys.executable, str(path), *args]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=3600)
    return {
        "script": script,
        "args": args,
        "exitCode": proc.returncode,
        "ok": proc.returncode == 0,
        "stdoutTail": (proc.stdout or "")[-1500:],
        "stderrTail": (proc.stderr or "")[-800:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Full sovereign fleet backfill batch")
    parser.add_argument("--correlation-id", default=DEFAULT_CORRELATION)
    parser.add_argument("--date-stamp", default="20260521")
    parser.add_argument("--config-only", action="store_true", help="Write configs + edge artifacts only")
    parser.add_argument("--skip-ms-citi", action="store_true")
    parser.add_argument("--skip-sa", action="store_true")
    parser.add_argument("--skip-us", action="store_true")
    args = parser.parse_args()

    cid = args.correlation_id
    date = args.date_stamp
    steps: List[Dict[str, Any]] = []

    steps.append(
        _run(
            "apply_us_correspondent_banks_full_sovereign.py",
            ["--write-configs", "--correlation-prefix", cid]
            + ([] if args.config_only else []),
        )
    )
    steps.append(_run("generate_sa_edge_routing_artifacts.py", []))

    if not args.config_only:
        if not args.skip_ms_citi:
            steps.append(
                _run(
                    "run_morgan_stanley_full_sovereign.py",
                    ["--correlation-id", f"SOV-MS-FULL-SOVEREIGN-{date}", "--skip-deploy"],
                )
            )
            steps.append(
                _run(
                    "apply_citibank_schema.py",
                    ["--correlation-id", f"SOV-CITI-SCHEMA-{date}"],
                )
            )
            steps.append(
                _run(
                    "run_citibank_full_sovereign.py",
                    ["--correlation-id", f"SOV-CITI-SCHEMA-{date}", "--skip-deploy"],
                )
            )
        if not args.skip_sa:
            steps.append(
                _run(
                    "run_sa_banks_full_sovereign.py",
                    ["--correlation-date", date, "--write-configs"],
                )
            )
        if not args.skip_us:
            steps.append(
                _run(
                    "run_us_correspondent_banks_full_sovereign.py",
                    ["--correlation-date", date, "--write-configs"],
                )
            )

    evidence = REPO_ROOT / "deployments" / "sovereign_evidence" / f"sov_fleet_backfill_{cid}"
    evidence.mkdir(parents=True, exist_ok=True)
    report = {
        "correlationId": cid,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "configOnly": args.config_only,
        "steps": steps,
        "allOk": all(s.get("ok") for s in steps),
    }
    (evidence / "fleet_backfill_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["allOk"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
