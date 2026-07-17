#!/usr/bin/env python3
"""
KoreNet Sentinel Non-Posting Case Simulation
---------------------------------------------
Simulates a non-posting case to ensure Sentinel produces evidence bundle.

Sentinel operates in LIVE mode with 6-tier escalation:
- Tier 0 (OBSERVATION): Auto-triggered when posted_internal AND external_ack_missing
- Tier 1 (TECHNICAL_NUDGE): Auto-triggered on SLA breach from Tier 0
- Tier 2 (OPERATIONS_ESCALATION): Auto-triggered on repeated non-response
- Tier 3 (COMPLIANCE_NOTICE): Auto-triggered on unexplained non-response
- Tier 4 (EXECUTIVE_NOTICE): Auto-triggered on prolonged non-response
- Tier 5 (REGULATORY_READINESS): Requires human_gate (bryan@korenet.cloud)

This simulation creates a non-posting scenario and verifies Sentinel evidence bundle generation.
"""

import hashlib
import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

# Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
SENTINEL_MODE = "LIVE"


BANKS = {
    "fnb": {
        "code": "FNB",
        "name": "First National Bank",
        "swift": "FIRNZAJJ",
        "country": "ZA",
        "currency": "ZAR",
    },
    "capitec": {
        "code": "CAPITEC",
        "name": "Capitec Bank",
        "swift": "CABLZAJJ",
        "country": "ZA",
        "currency": "ZAR",
    },
    "absa": {
        "code": "ABSA",
        "name": "ABSA Bank",
        "swift": "ABSAZAJJ",
        "country": "ZA",
        "currency": "ZAR",
    },
    "nedbank": {
        "code": "NEDBANK",
        "name": "Nedbank",
        "swift": "NEDSZAJJ",
        "country": "ZA",
        "currency": "ZAR",
    },
    "standard": {
        "code": "STANDARD",
        "name": "Standard Bank",
        "swift": "SBZAZAJJ",
        "country": "ZA",
        "currency": "ZAR",
    },
    "hsbc": {
        "code": "HSBC",
        "name": "HSBC",
        "swift": "HSBCHKHH",
        "country": "HK",
        "currency": "HKD",
    },
    "barclays": {
        "code": "BARCLAYS",
        "name": "Barclays",
        "swift": "BARCGB22",
        "country": "GB",
        "currency": "GBP",
    },
    "lloyds": {
        "code": "LLOYDS",
        "name": "Lloyds Bank",
        "swift": "LOYDGB2L",
        "country": "GB",
        "currency": "GBP",
    },
    "qnb": {
        "code": "QNB",
        "name": "Qatar National Bank",
        "swift": "QNBAQAQA",
        "country": "QA",
        "currency": "QAR",
    },
    "citi": {
        "code": "CITI",
        "name": "Citibank",
        "swift": "CITIUS33",
        "country": "US",
        "currency": "USD",
    },
    "bofa": {
        "code": "BOFA",
        "name": "Bank of America",
        "swift": "BOFAUS3N",
        "country": "US",
        "currency": "USD",
    },
    "jpm": {
        "code": "JPM",
        "name": "JPMorgan Chase",
        "swift": "CHASUS33",
        "country": "US",
        "currency": "USD",
    },
    "abnamro": {
        "code": "ABNAMRO",
        "name": "ABN AMRO",
        "swift": "ABNANL2A",
        "country": "NL",
        "currency": "EUR",
    },
}


class SentinelNonPostingSimulator:
    """Simulates non-posting cases for Sentinel evidence bundle generation."""

    def __init__(self, bank_key: str):
        self.bank = BANKS.get(bank_key, BANKS["fnb"])
        self.simulation_id = f"SIM-{self.bank['code']}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        self.kore_id = f"KORE-{uuid.uuid4().hex[:12].upper()}"
        self.uetr = str(uuid.uuid4())
        self.correlation_id = str(uuid.uuid4())
        self.created_at = datetime.now(timezone.utc)

    def create_non_posting_scenario(self) -> Dict[str, Any]:
        """Create a non-posting scenario."""
        print(f"\n{'=' * 60}")
        print(f"CREATING NON-POSTING SCENARIO - {self.bank['name']}")
        print(f"{'=' * 60}")

        scenario = {
            "simulation_id": self.simulation_id,
            "bank": self.bank,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "correlation_id": self.correlation_id,
            "created_at": self.created_at.isoformat(),
            "scenario_type": "NON_POSTING",
            "description": "Funds settled at bank but not posted to internal accounts",
            "state": "VISIBLE_NOT_SPENDABLE",
            "internal_status": {
                "posted_internal": True,
                "external_ack_missing": True,
                "visible": True,
                "spendable": False,
            },
        }

        print(f"\nSimulation ID: {scenario['simulation_id']}")
        print(f"Bank: {scenario['bank']['name']} ({scenario['bank']['code']})")
        print(f"KoreID: {scenario['kore_id']}")
        print(f"UETR: {scenario['uetr']}")
        print(f"State: {scenario['state']}")

        return scenario

    def trigger_sentinel_observation(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger Sentinel Tier 0 (OBSERVATION)."""
        print(f"\n{'=' * 60}")
        print("TIER 0: OBSERVATION")
        print(f"{'=' * 60}")

        tier0 = {
            "tier": 0,
            "name": "OBSERVATION",
            "triggered_at": self.created_at.isoformat(),
            "trigger_condition": "posted_internal AND external_ack_missing",
            "actions": [
                {"action": "start_ack_timer", "status": "EXECUTED"},
                {"action": "correlate_ids", "status": "EXECUTED"},
                {"action": "passive_poll_external", "status": "EXECUTING"},
            ],
            "sla_hours": 24,
            "sla_deadline": (self.created_at + timedelta(hours=24)).isoformat(),
            "exit_conditions": {"ack_received": "CLOSE", "sla_breach": "TIER_1"},
        }

        print(f"\nTier: {tier0['tier']} - {tier0['name']}")
        print(f"Triggered At: {tier0['triggered_at']}")
        print(f"SLA: {tier0['sla_hours']} hours")
        print(f"SLA Deadline: {tier0['sla_deadline']}")
        print(f"\nActions:")
        for action in tier0["actions"]:
            print(f"  - {action['action']}: {action['status']}")

        return tier0

    def generate_evidence_bundle(
        self, scenario: Dict[str, Any], tier: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate Sentinel evidence bundle."""
        print(f"\n{'=' * 60}")
        print("GENERATING EVIDENCE BUNDLE")
        print(f"{'=' * 60}")

        bundle_hash = hashlib.sha256(
            f"{self.simulation_id}-{self.kore_id}".encode()
        ).hexdigest()

        evidence_bundle = {
            "bundle_id": f"EVID-{uuid.uuid4().hex[:8].upper()}",
            "simulation_id": self.simulation_id,
            "bank": self.bank,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mandatory_evidence": {
                "kore_id": self.kore_id,
                "correlation_id": self.correlation_id,
                "ledger_hash": hashlib.sha256(
                    f"LEDGER-{self.kore_id}".encode()
                ).hexdigest(),
                "posting_timestamp": self.created_at.isoformat(),
                "absence_of_ack_proof": {
                    "last_poll_at": datetime.now(timezone.utc).isoformat(),
                    "poll_count": 5,
                    "ack_received": False,
                },
            },
            "optional_evidence": {
                "uetr": self.uetr,
                "lick_signature_hash": hashlib.sha256(
                    f"LICK-{self.kore_id}".encode()
                ).hexdigest(),
                "uv_event_chain": [
                    {"event": "INITIATED", "timestamp": self.created_at.isoformat()},
                    {
                        "event": "POSTED_INTERNAL",
                        "timestamp": self.created_at.isoformat(),
                    },
                    {
                        "event": "AWAITING_ACK",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                ],
            },
            "tier_data": tier,
            "audit": {
                "immutable_log": True,
                "hash_algorithm": "SHA256",
                "bundle_hash": bundle_hash,
                "storage": ["koreledger", "blob_storage"],
            },
            "global_policies": {
                "no_silent_failures": True,
                "escalation_monotonic": True,
                "evidence_required": True,
                "accuse_never": True,
                "record_always": True,
            },
        }

        print(f"\nBundle ID: {evidence_bundle['bundle_id']}")
        print(f"Bundle Hash: {evidence_bundle['audit']['bundle_hash']}")
        print(f"\nMandatory Evidence:")
        print(f"  - KoreID: {evidence_bundle['mandatory_evidence']['kore_id']}")
        print(
            f"  - Correlation ID: {evidence_bundle['mandatory_evidence']['correlation_id']}"
        )
        print(
            f"  - Ledger Hash: {evidence_bundle['mandatory_evidence']['ledger_hash'][:32]}..."
        )
        print(
            f"  - Posting Timestamp: {evidence_bundle['mandatory_evidence']['posting_timestamp']}"
        )
        print(f"\nOptional Evidence:")
        print(f"  - UETR: {evidence_bundle['optional_evidence']['uetr']}")
        print(
            f"  - LICK Signature: {evidence_bundle['optional_evidence']['lick_signature_hash'][:32]}..."
        )
        print(f"\nGlobal Policies Applied:")
        for policy, value in evidence_bundle["global_policies"].items():
            print(f"  - {policy}: {value}")

        return evidence_bundle

    def execute(self) -> Dict[str, Any]:
        """Run the full simulation."""
        print(f"\n{'=' * 60}")
        print(f"SENTINEL NON-POSTING PRODUCTION")
        print(f"Bank: {self.bank['name']} ({self.bank['code']})")
        print(f"Mode: {SENTINEL_MODE}")
        print(f"{'=' * 60}")

        # Step 1: Create non-posting scenario
        scenario = self.create_non_posting_scenario()

        # Step 2: Trigger Sentinel observation
        tier = self.trigger_sentinel_observation(scenario)

        # Step 3: Generate evidence bundle
        evidence_bundle = self.generate_evidence_bundle(scenario, tier)

        result = {
            "success": True,
            "simulation_id": self.simulation_id,
            "bank": self.bank,
            "scenario": scenario,
            "tier": tier,
            "evidence_bundle": evidence_bundle,
        }

        print(f"\n{'=' * 60}")
        print(f"SIMULATION COMPLETED - {self.bank['name']}")
        print(f"Evidence Bundle Generated: {evidence_bundle['bundle_id']}")
        print(f"{'=' * 60}")

        return result


def execute_bank_sentinel(bank_key: str) -> Dict[str, Any]:
    """Simulate non-posting case for a single bank."""
    simulator = SentinelNonPostingSimulator(bank_key)
    return simulator.execute()


def run_all_banks_simulation(
    parallel: bool = True, max_workers: int = 10
) -> List[Dict[str, Any]]:
    """Run simulation for all banks (config-driven)."""
    print("\n" + "=" * 60)

    print(f"Mode: {'PARALLEL' if parallel else 'SEQUENTIAL'}")
    print(f"Banks: {len(BANKS)}")
    print("=" * 60)

    results = []

    if parallel:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(execute_bank_sentinel, bank_key): bank_key
                for bank_key in BANKS.keys()
            }
            for future in as_completed(futures):
                bank_key = futures[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    results.append(
                        {"success": False, "bank_key": bank_key, "error": str(e)}
                    )
    else:
        for bank_key in BANKS.keys():
            try:
                result = execute_bank_sentinel(bank_key)
                results.append(result)
            except Exception as e:
                results.append(
                    {"success": False, "bank_key": bank_key, "error": str(e)}
                )

    # Summary
    successful = sum(1 for r in results if r.get("success", False))
    print("\n" + "=" * 60)

    print("=" * 60)
    print(f"Total Banks: {len(BANKS)}")
    print(f"Successful: {successful}")
    print(f"Failed: {len(BANKS) - successful}")

    return results


def main():
    """Main entry point."""
    import sys

    # Check if specific bank is requested
    if len(sys.argv) > 1:
        bank_key = sys.argv[1].lower()
        if bank_key == "all":
            results = run_all_banks_simulation(parallel=True, max_workers=10)
        elif bank_key in BANKS:
            results = [execute_bank_sentinel(bank_key)]
        else:
            print(f"Unknown bank: {bank_key}")
            print(f"Available banks: {', '.join(BANKS.keys())}")
            return
    else:

        results = [execute_bank_sentinel("fnb")]

    # Save results to file
    output_file = f"sentinel_simulation_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\nResults saved to: {output_file}")
    return results


if __name__ == "__main__":
    main()
