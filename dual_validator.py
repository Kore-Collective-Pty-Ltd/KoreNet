import time
from datetime import datetime, timezone
from typing import Dict, List
import hashlib


class DualValidator:
    def __init__(self):
        self.ledger_state = {}
        self.validation_threshold = 3  # 3 Bitcoin confirmations
        self.validation_log = []

    def validate_transaction(
        self, txid: str, uetr: str, bitcoin_confirmations: int, swift_ack_received: bool
    ) -> Dict:
        """Perform dual validation for blockchain and SWIFT"""
        validation_result = {
            "txid": txid,
            "uetr": uetr,
            "bitcoin_confirmations": bitcoin_confirmations,
            "swift_ack_received": swift_ack_received,
            "validation_timestamp": datetime.now(timezone.utc).isoformat(),
            "state": "pending",
        }

        # Check if both validations are complete
        if bitcoin_confirmations >= self.validation_threshold and swift_ack_received:
            validation_result["state"] = "confirmed_both"
            validation_result["proof"] = self._generate_validation_proof(txid, uetr)
        elif bitcoin_confirmations >= self.validation_threshold:
            validation_result["state"] = "confirmed_blockchain"
        elif swift_ack_received:
            validation_result["state"] = "confirmed_swift"
        else:
            validation_result["state"] = "pending"

        # Store in ledger
        self._update_ledger(txid, uetr, validation_result)

        # Log validation
        self.validation_log.append(validation_result)

        return validation_result

    def _generate_validation_proof(self, txid: str, uetr: str) -> str:
        """Generate cryptographic proof of dual validation"""
        proof_data = f"{txid}{uetr}{datetime.now(timezone.utc).isoformat()}"
        return hashlib.sha256(proof_data.encode()).hexdigest()

    def _update_ledger(self, txid: str, uetr: str, validation_result: Dict):
        """Update ledger state with validation results"""
        ledger_key = f"{txid}_{uetr}"

        self.ledger_state[ledger_key] = {
            "txid": txid,
            "uetr": uetr,
            "state": validation_result["state"],
            "proof": validation_result.get("proof"),
            "bitcoin_confirmations": validation_result["bitcoin_confirmations"],
            "swift_ack_received": validation_result["swift_ack_received"],
            "validation_timestamp": validation_result["validation_timestamp"],
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }

    def get_validation_state(self, txid: str, uetr: str) -> Dict:
        """Get current validation state for a transaction"""
        ledger_key = f"{txid}_{uetr}"
        return self.ledger_state.get(ledger_key, {})

    def generate_validation_report(self) -> Dict:
        """Generate validation status report"""
        total_transactions = len(self.ledger_state)
        confirmed_both = sum(
            1 for v in self.ledger_state.values() if v["state"] == "confirmed_both"
        )
        pending = total_transactions - confirmed_both

        return {
            "report_timestamp": datetime.now(timezone.utc).isoformat(),
            "total_transactions": total_transactions,
            "confirmed_both": confirmed_both,
            "pending": pending,
            "validation_success_rate": (
                (confirmed_both / total_transactions * 100)
                if total_transactions > 0
                else 0
            ),
            "recent_validations": self.validation_log[-10:],  # Last 10 validations
        }


# Test dual validation
def test_dual_validation():
    validator = DualValidator()

    # Test case 1: Both confirmations received
    result1 = validator.validate_transaction(
        txid="tx1234567890abcdef",
        uetr="uetr-1234-5678-90ab-cdef",
        bitcoin_confirmations=3,
        swift_ack_received=True,
    )

    print("✅ Dual Validation Test - Both Confirmations:")
    print("Result:", result1)
    assert result1["state"] == "confirmed_both", "Should be confirmed_both"

    # Test case 2: Only Bitcoin confirmations
    result2 = validator.validate_transaction(
        txid="txabcdef1234567890",
        uetr="uetr-abcd-ef12-3456-7890",
        bitcoin_confirmations=3,
        swift_ack_received=False,
    )

    print("✅ Dual Validation Test - Bitcoin Only:")
    print("Result:", result2)
    assert result2["state"] == "confirmed_blockchain", "Should be confirmed_blockchain"

    # Generate report
    report = validator.generate_validation_report()
    print("Validation Report:", report)


if __name__ == "__main__":
    test_dual_validation()
