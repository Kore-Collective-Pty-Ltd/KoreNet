from __future__ import annotations

import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.eventbus.bus import EventBus
from core.governance.armed_gate import (
    ARMED_RUNBOOK_ID,
    CONFIRMATION_PHRASE,
    ArmedExecutionGate,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUORUM_REQUEST_PATH = os.path.join(
    REPO_ROOT, "docs", "runbooks", "registration",
    "QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json",
)


def main() -> int:
    with open(QUORUM_REQUEST_PATH, "r", encoding="utf-8") as f:
        quorum_request = json.load(f)

    event_bus = EventBus()
    gate = ArmedExecutionGate(event_bus, kill_switch_armed=False)
    correlation_id = f"CORR-{ARMED_RUNBOOK_ID}-{uuid.uuid4().hex[:8].upper()}"

    # No sovereign signer keys are held by the agent. Quorum cannot be satisfied
    # here. PNR preflight is also not satisfied in this environment.
    decision = gate.evaluate(
        correlation_id=correlation_id,
        quorum_request=quorum_request,
        signer_keys={},
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    print(f"=== {ARMED_RUNBOOK_ID} ARMED PREFLIGHT (dry-run) ===")
    print(f"correlationId : {correlation_id}")
    print(f"allowed       : {decision.allowed}")
    print(f"failedGate    : {decision.failed_gate}")
    print(f"reason        : {decision.reason}")
    print(f"checks        : {decision.checks}")
    print()
    rejects = event_bus.get_events("korenet-infrastructure-errors")
    print(f"rejection events emitted: {len(rejects)}")
    for e in rejects:
        print(f"  [{e['error']['code']}] gate={e['context'].get('failedGate')} :: {e['error']['message']}")
    print()

    # The harness MUST refuse (fail-closed). If it ever allows here, that is a bug.
    assert decision.allowed is False, "Armed gate must refuse without quorum + PNR Armed"
    print("ARMED GATE REFUSED (fail-closed) - no armed action taken. Quorum + PNR Armed required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
