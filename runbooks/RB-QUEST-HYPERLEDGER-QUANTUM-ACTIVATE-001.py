#!/usr/bin/env python3
"""
Runbook: RB-QUEST-HYPERLEDGER-QUANTUM-ACTIVATE-001

Purpose:
- Record QUEST Hyperledger Quantum activation intent as a sealed evidence
  artifact. Requires spec load + all diagnostics PASS.
- Dry-run by default: pass EXECUTE=true env (or --execute) after the
  confirmation phrase to write the activation-intent record.
- The record is evidence of intent only — it arms nothing and moves no
  money. Live-fire arming stays under its own governed runbook.

Confirmation phrase (exact):
  CONFIRM RUNBOOK EXECUTION: RB-QUEST-HYPERLEDGER-QUANTUM-ACTIVATE-001
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-QUEST-HYPERLEDGER-QUANTUM-ACTIVATE-001"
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


def execute_flag() -> bool:
    if "--execute" in sys.argv[2:]:
        return True
    return os.environ.get("EXECUTE", "").strip().lower() == "true"


def main() -> int:
    must_confirm()
    execute = execute_flag()
    activated_by = os.environ.get("QUEST_ACTIVATED_BY", "BENJII_SOVEREIGN_MASTER").strip() or "BENJII_SOVEREIGN_MASTER"

    from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
        QuestHyperledgerQuantum,
        QuestSpecError,
        load_spec,
    )
    from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

    correlation_id = f"{RUNBOOK_ID}-{uuid.uuid4().hex[:12].upper()}"
    print(f"Runbook: {RUNBOOK_ID}")
    print(f"CorrelationId: {correlation_id}")
    print(f"Mode: {'EXECUTE' if execute else 'DRY-RUN'}")

    try:
        spec = load_spec()
    except QuestSpecError as exc:
        print(f"FAIL: spec unavailable — {exc}")
        return 2

    module = QuestHyperledgerQuantum(spec=spec)
    diag = module.run_diagnostics(correlation_id=correlation_id)
    if diag["overall"] != "PASS":
        print(f"FAIL: diagnostics not clean ({diag['failureCount']} failures) — refusing to record activation intent")
        return 2

    intent_id = f"QHQ-INTENT-{uuid.uuid4().hex[:16].upper()}"
    issued = now_iso()
    record = {
        "intentId": intent_id,
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "issuedUtc": issued,
        "activatedBy": activated_by,
        "specId": spec.get("configurationId"),
        "specVersion": spec["system"].get("version"),
        "diagnosticsOverall": diag["overall"],
        "status": "RECORDED_INTENT" if execute else "DRY_RUN",
        "note": (
            "Activation-intent evidence artifact. Records intent only — arms "
            "nothing; money movement remains under its own governed runbook."
        ),
        "deployment": module.deployment_registry(),
        "sovereignSeal": hashlib.sha256(
            "|".join([intent_id, correlation_id, issued, activated_by]).encode()
        ).hexdigest(),
    }

    result = {
        "runbook": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestamp": issued,
        "executed": execute,
        "record": record,
        "diagnostics": diag,
    }

    if execute:
        store = ScaffoldStore("quest_hyperledger_activation_intents")
        store.upsert(intent_id, record)
        print(f"- activation intent recorded: {intent_id}")
    else:
        print("- dry-run: intent record NOT written")

    out = OUTPUT_DIR / f"quest-hyperledger-activation-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Result written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
