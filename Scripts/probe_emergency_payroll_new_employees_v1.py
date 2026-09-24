#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe CRM vs baseline runbook for new emergency payroll employees."""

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

from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (  # noqa: E402
    detect_new_payroll_employees,
)

ARTIFACTS = REPO / "artifacts" / "emergency_payroll"
EVIDENCE = REPO / "evidence" / "emergency-payroll-new-employees"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description="probe-emergency-payroll-new-employees-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument(
        "--prior-runbook",
        default=os.getenv("PAYROLL_SETTLED_BASELINE_RUNBOOK", ""),
    )
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "new-employees-probe-latest.json"),
    )
    args = parser.parse_args()

    report = detect_new_payroll_employees(prior_runbook=args.prior_runbook)
    report["correlationId"] = args.correlation_id
    report["probedAt"] = _utcnow()
    report["runbookId"] = "probe-emergency-payroll-new-employees-v1"

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (ARTIFACTS / "new-employees-readiness-latest.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    sealed = EVIDENCE / f"new-employees-{args.correlation_id[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
