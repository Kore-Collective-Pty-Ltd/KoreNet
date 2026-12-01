"""Demo: replay the spec's sample transactions through the simulated router.

Run:  python demo.py
"""

import json
from decimal import Decimal
from pathlib import Path

from korenet_engine import BankRegistry, Instruction, QuantumRouter

SPEC = Path(__file__).resolve().parent.parent / "spec" / "korenet-master-file-v13.json"


def main() -> None:
    registry = BankRegistry.load(SPEC)
    router = QuantumRouter(registry)

    print(f"Registry loaded: {len(registry)} banks")
    for swift in ("CHASUS33", "BOFAUS3N", "EBILAEAD", "MBTCPHMM"):
        b = registry.by_swift(swift)
        print(f"  {b.swift:10} {b.name:45} vault={b.kore_vault_id}")

    print(
        "\n--- Sample: BoA -> Emirates NBD, $50M USD (spec sampleGlobalTransaction) ---"
    )
    result = router.settle(
        Instruction(
            sender_swift="BOFAUS3N",
            receiver_swift="EBILAEAD",
            amount=Decimal("50000000.00"),
            currency="USD",
            collateral_amount=Decimal("52500000.00"),  # 105% per spec
        )
    )
    print(
        json.dumps(
            {
                "tx_id": result.tx_id,
                "state": result.state.value,
                "path": " -> ".join(result.path),
                "fee": str(result.fee),
                "latency_ms": result.latency_ms,
                "compliance": {
                    "sanctioned_party": result.compliance.sanctioned_party,
                    "travel_rule_required": result.compliance.travel_rule_required,
                    "collateral_filing_required": result.compliance.collateral_filing_required,
                },
                "events": result.events,
                "failure_reason": result.failure_reason,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
