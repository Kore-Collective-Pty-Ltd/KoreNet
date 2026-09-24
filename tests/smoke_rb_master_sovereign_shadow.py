from __future__ import annotations

import os
import sys
import uuid
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.orchestrator import SovereignOrchestrator


def build_payment(correlation_id: str) -> dict:
    return {
        "correlationId": correlation_id,
        "corridor": "ZA-GB",
        "amount": "125000.00",
        "currency": "GBP",
        "crossBorder": True,
        "debtorName": "KORE TREASURY LTD",
        "debtorAccount": "GB00KORE00000001",
        "debtorBic": "KOREGB2L",
        "debtorCountry": "GB",
        "creditorName": "ACME RECEIVABLES LTD",
        "creditorAccount": "GB00ACME00000099",
        "creditorBic": "ACMEGB2L",
        "creditorCountry": "GB",
        "remittanceInfo": "Invoice 4471 settlement",
        "reference": f"REF-{uuid.uuid4().hex[:12].upper()}",
    }


def main() -> int:
    orchestrator = SovereignOrchestrator()
    correlation_id = f"CORR-RB-MASTER-SOVEREIGN-FULL-STACK-V1-{uuid.uuid4().hex[:8].upper()}"
    payment = build_payment(correlation_id)

    result = orchestrator.process_payment(payment, shadow_mode=True)

    assert result["accepted"] is True, f"Expected accepted result, got: {result}"
    assert result["settlementStatus"] == "SHADOW_SETTLED", result
    assert result["rail"] in {"SWIFT", "WISE"}, result
    assert result["entryId"], "Expected a ledger entry id"
    assert result["correlationId"] == correlation_id

    ops_events = orchestrator.event_bus.get_events("korenet-ops-events")
    settlement_events = orchestrator.event_bus.get_events("korenet-settlement-events")

    stages = {e["stage"] for e in ops_events}
    assert "settlement.precheck" in stages, stages
    assert f"adapter.{result['rail'].lower()}.send" in stages, stages
    assert "banking.failover" in stages, stages

    assert settlement_events, "Expected a settlement event"
    assert settlement_events[-1]["status"] == "SHADOW_SETTLED", settlement_events[-1]

    print("SHADOW smoke test PASSED")
    print(f"  correlationId : {correlation_id}")
    print(f"  rail          : {result['rail']}")
    print(f"  status        : {result['settlementStatus']}")
    print(f"  entryId       : {result['entryId']}")
    print(f"  ops events    : {len(ops_events)}")
    print(f"  settle events : {len(settlement_events)}")
    print(f"  trial balance : {orchestrator.ledger.trial_balance()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
