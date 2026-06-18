#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reconcile M1 payroll tokens against settlements, credit lines, and bank credits."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (  # noqa: E402
    reconcile_from_pack_index,
    write_m1_reconciliation_artifacts,
)

ARTIFACTS = REPO / "artifacts" / "emergency_payroll" / "m1_token_reconciliation"
EVIDENCE = REPO / "evidence" / "payroll-m1-token-reconciliation"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _latest_pack_index() -> Path | None:
    root = REPO / "artifacts" / "emergency_payroll" / "new_employee_packs"
    candidates = sorted(root.glob("*/NEW_EMPLOYEE_PACK_INDEX.json"), reverse=True)
    return candidates[0] if candidates else None


def main() -> int:
    parser = argparse.ArgumentParser(description="reconcile-m1-tokens-payroll-settlements-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--pack-index", default="")
    parser.add_argument("--output-dir", default="")
    args = parser.parse_args()

    pack_path = Path(args.pack_index) if args.pack_index else _latest_pack_index()
    if not pack_path or not pack_path.is_file():
        print(json.dumps({"ok": False, "error": "pack index not found"}))
        return 2

    pack_index = json.loads(pack_path.read_text(encoding="utf-8"))
    summary = reconcile_from_pack_index(pack_index)
    out_dir = Path(args.output_dir) if args.output_dir else pack_path.parent
    paths = write_m1_reconciliation_artifacts(summary, output_dir=out_dir)

    report = {
        "ok": summary.get("reconciliationPassed", False),
        "correlationId": args.correlation_id,
        "reconciledAt": _utcnow(),
        "packIndex": str(pack_path),
        "summary": {
            "runId": summary.get("runId"),
            "matchedCount": summary.get("matchedCount"),
            "exceptionCount": summary.get("exceptionCount"),
            "totalAvailableM1": summary.get("totalAvailableM1"),
        },
        "artifactPaths": paths,
    }
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    latest = ARTIFACTS / "m1-recon-latest.json"
    latest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sealed = EVIDENCE / f"m1-recon-{args.correlation_id[:8]}.json"
    sealed.write_text(json.dumps({**report, "fullSummary": summary}, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
