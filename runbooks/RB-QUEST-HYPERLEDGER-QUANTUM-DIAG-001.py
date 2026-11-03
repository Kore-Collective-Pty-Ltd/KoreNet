#!/usr/bin/env python3
"""
Runbook: RB-QUEST-HYPERLEDGER-QUANTUM-DIAG-001

Purpose:
- Run spec-integrity diagnostics for QUEST Hyperledger Quantum against
  config/quest/quest-hyperledger-quantum-001.json.
- Writes a PASS/FAIL evidence report to docs/reports/.
- Read-only: no writes to any system of record; exits non-zero on FAIL
  unless QUEST_DIAG_FAIL_ON_FINDINGS=false.

Confirmation phrase (exact):
  CONFIRM RUNBOOK EXECUTION: RB-QUEST-HYPERLEDGER-QUANTUM-DIAG-001
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-QUEST-HYPERLEDGER-QUANTUM-DIAG-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUTPUT_DIR = ROOT / "docs" / "reports"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def must_confirm() -> None:
    user_input = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    if user_input != CONFIRMATION_PHRASE:
        raise RuntimeError(
            f"Confirmation mismatch. Expected '{CONFIRMATION_PHRASE}', got '{user_input}'"
        )


def main() -> int:
    must_confirm()

    from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
        QuestSpecError,
        load_spec,
        QuestHyperledgerQuantum,
    )

    correlation_id = f"{RUNBOOK_ID}-{uuid.uuid4().hex[:12].upper()}"
    print(f"Runbook: {RUNBOOK_ID}")
    print(f"CorrelationId: {correlation_id}")

    spec_path_override = os.environ.get("QUEST_HYPERLEDGER_SPEC_PATH", "").strip()
    spec_path = Path(spec_path_override) if spec_path_override else None

    try:
        spec = load_spec(spec_path)
    except QuestSpecError as exc:
        result = {
            "runbook": RUNBOOK_ID,
            "correlationId": correlation_id,
            "timestamp": now_iso(),
            "overall": "FAIL",
            "specLoadError": str(exc),
            "checks": [
                {
                    "check": "spec_load",
                    "result": "FAIL",
                    "detail": str(exc),
                    "recommendedAction": "Restore config/quest/quest-hyperledger-quantum-001.json",
                }
            ],
        }
        out = OUTPUT_DIR / f"quest-hyperledger-diagnostics-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"FAIL: {exc}")
        print(f"Result written: {out}")
        return 2

    module = QuestHyperledgerQuantum(spec=spec)
    report = module.run_diagnostics(correlation_id=correlation_id)

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestamp": now_iso(),
        **report,
    }

    out = OUTPUT_DIR / f"quest-hyperledger-diagnostics-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")

    for c in report["checks"]:
        print(f"- {c['check']}: {c['result']} ({c['detail']})")
    print(f"Overall: {report['overall']} ({report['failureCount']} failures)")
    print(f"Result written: {out}")

    fail_on = os.environ.get("QUEST_DIAG_FAIL_ON_FINDINGS", "true").strip().lower() != "false"
    if report["overall"] == "FAIL" and fail_on:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
