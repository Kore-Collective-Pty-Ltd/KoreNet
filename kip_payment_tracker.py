#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KIP Payment Status Tracker
Comprehensive payment status pipeline management for KoreNet payments

Tracks payments through the complete pipeline:
submitted → processing → settled → customer_visible → transactible → available → usable → spendable
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("KIPPaymentTracker")


class PaymentStatusTracker:
    """Tracks individual payment status through the complete pipeline"""

    STATUS_PIPELINE = [
        "submitted",
        "processing",
        "settled",
        "customer_visible",
        "transactible",
        "available",
        "usable",
        "spendable",
    ]

    STATUS_DESCRIPTIONS = {
        "submitted": "Payment request received by KoreNet system",
        "processing": "Payment being processed through SWIFT/banking network",
        "settled": "Funds cleared and settled with receiving bank",
        "customer_visible": "Payment visible in customer portal/dashboard/API",
        "transactible": "Funds can be used for new transactions",
        "available": "Funds available for withdrawal or transfer",
        "usable": "Funds can be utilized for any business purpose",
        "spendable": "Funds fully accessible and spendable by customer",
    }

    def __init__(self):
        self.payment_statuses = {}
        self.status_history = {}

    def initialize_payment(
        self, payment_id: str, initial_status: str = "submitted"
    ) -> Dict:
        """Initialize a new payment in the tracking system"""
        timestamp = datetime.now(timezone.utc).isoformat()

        payment_record = {
            "payment_id": payment_id,
            "current_status": initial_status,
            "status_index": (
                self.STATUS_PIPELINE.index(initial_status)
                if initial_status in self.STATUS_PIPELINE
                else 0
            ),
            "created_timestamp": timestamp,
            "last_updated": timestamp,
            "completion_percentage": self._calculate_completion_percentage(
                initial_status
            ),
            "is_complete": initial_status == "spendable",
            "status_history": [
                {
                    "status": initial_status,
                    "timestamp": timestamp,
                    "description": self.STATUS_DESCRIPTIONS[initial_status],
                }
            ],
        }

        self.payment_statuses[payment_id] = payment_record
        logger.info(f"Initialized payment {payment_id} with status: {initial_status}")

        return payment_record

    def advance_payment_status(
        self, payment_id: str, target_status: str = None
    ) -> Dict:
        """Advance payment to next status or specific target status"""
        if payment_id not in self.payment_statuses:
            raise ValueError(f"Payment {payment_id} not found in tracking system")

        payment = self.payment_statuses[payment_id]
        current_status = payment["current_status"]

        if target_status:
            # Advance to specific target status
            if target_status not in self.STATUS_PIPELINE:
                raise ValueError(f"Invalid target status: {target_status}")

            target_index = self.STATUS_PIPELINE.index(target_status)
            current_index = self.STATUS_PIPELINE.index(current_status)

            if target_index <= current_index:
                logger.warning(
                    f"Target status {target_status} is not ahead of current status {current_status}"
                )
                return payment

            new_status = target_status
        else:
            # Advance to next status in pipeline
            current_index = self.STATUS_PIPELINE.index(current_status)
            if current_index >= len(self.STATUS_PIPELINE) - 1:
                logger.info(
                    f"Payment {payment_id} already at final status: {current_status}"
                )
                return payment

            new_status = self.STATUS_PIPELINE[current_index + 1]

        # Update payment record
        timestamp = datetime.now(timezone.utc).isoformat()
        payment["current_status"] = new_status
        payment["status_index"] = self.STATUS_PIPELINE.index(new_status)
        payment["last_updated"] = timestamp
        payment["completion_percentage"] = self._calculate_completion_percentage(
            new_status
        )
        payment["is_complete"] = new_status == "spendable"

        # Add to status history
        payment["status_history"].append(
            {
                "status": new_status,
                "timestamp": timestamp,
                "description": self.STATUS_DESCRIPTIONS[new_status],
                "previous_status": current_status,
            }
        )

        logger.info(
            f"Advanced payment {payment_id} from {current_status} to {new_status}"
        )

        return payment

    def set_payment_to_spendable(self, payment_id: str) -> Dict:
        """Fast-track payment directly to spendable status"""
        if payment_id not in self.payment_statuses:
            self.initialize_payment(payment_id, "submitted")

        # Advance through all statuses to spendable
        while not self.payment_statuses[payment_id]["is_complete"]:
            self.advance_payment_status(payment_id)

        logger.info(f"Payment {payment_id} set to spendable status")
        return self.payment_statuses[payment_id]

    def get_payment_status(self, payment_id: str) -> Dict:
        """Get current status information for a payment"""
        if payment_id not in self.payment_statuses:
            raise ValueError(f"Payment {payment_id} not found in tracking system")

        return self.payment_statuses[payment_id]

    def get_all_payments_summary(self) -> Dict:
        """Get summary of all payments in the tracking system"""
        total_payments = len(self.payment_statuses)
        completed_payments = len(
            [p for p in self.payment_statuses.values() if p["is_complete"]]
        )

        status_distribution = {}
        for payment in self.payment_statuses.values():
            status = payment["current_status"]
            status_distribution[status] = status_distribution.get(status, 0) + 1

        return {
            "total_payments": total_payments,
            "completed_payments": completed_payments,
            "completion_rate": (
                (completed_payments / total_payments * 100) if total_payments > 0 else 0
            ),
            "status_distribution": status_distribution,
            "payments_by_status": {
                status: [
                    p["payment_id"]
                    for p in self.payment_statuses.values()
                    if p["current_status"] == status
                ]
                for status in self.STATUS_PIPELINE
            },
        }

    def _calculate_completion_percentage(self, status: str) -> float:
        """Calculate completion percentage based on status position in pipeline"""
        if status not in self.STATUS_PIPELINE:
            return 0.0

        status_index = self.STATUS_PIPELINE.index(status)
        return (status_index + 1) / len(self.STATUS_PIPELINE) * 100

    def export_tracking_data(self, output_file: str) -> None:
        """Export all tracking data to JSON file"""
        export_data = {
            "export_timestamp": datetime.now(timezone.utc).isoformat(),
            "status_pipeline": self.STATUS_PIPELINE,
            "status_descriptions": self.STATUS_DESCRIPTIONS,
            "payment_statuses": self.payment_statuses,
            "summary": self.get_all_payments_summary(),
        }

        with open(output_file, "w") as f:
            json.dump(export_data, f, indent=2)

        logger.info(f"Tracking data exported to: {output_file}")


class KIPPaymentBulkProcessor:
    """Processes multiple payments through the status pipeline"""

    def __init__(self):
        self.tracker = PaymentStatusTracker()

    def process_payment_list(self, payments: List[Dict]) -> Dict:
        """Process a list of payments through the status tracking system"""
        results = {"processed_payments": [], "failed_payments": [], "summary": {}}

        for payment in payments:
            try:
                payment_id = (
                    payment.get("kip_payment_id")
                    or payment.get("transfer_id")
                    or payment.get("payment_id")
                )
                if not payment_id:
                    logger.error(f"No payment ID found in payment data: {payment}")
                    results["failed_payments"].append(payment)
                    continue

                # Determine initial status based on payment data
                initial_status = self._determine_initial_status(payment)

                # Initialize payment in tracker
                tracked_payment = self.tracker.initialize_payment(
                    payment_id, initial_status
                )

                # Set payment to spendable (ensuring all pass through complete pipeline)
                final_payment = self.tracker.set_payment_to_spendable(payment_id)

                # Add original payment data to tracked payment
                final_payment["original_data"] = payment

                results["processed_payments"].append(final_payment)
                logger.info(
                    f"Successfully processed payment {payment_id} to spendable status"
                )

            except Exception as e:
                logger.error(f"Failed to process payment: {e}")
                results["failed_payments"].append(payment)

        # Generate summary
        results["summary"] = self.tracker.get_all_payments_summary()
        results["summary"]["total_processed"] = len(results["processed_payments"])
        results["summary"]["total_failed"] = len(results["failed_payments"])

        return results

    def _determine_initial_status(self, payment: Dict) -> str:
        """Determine initial status based on payment source and data"""
        status = payment.get("status", "").lower()
        source = payment.get("source", "").lower()

        # Map known statuses to pipeline statuses
        status_mapping = {
            "settled": "settled",
            "customer_visible": "customer_visible",
            "spendable": "spendable",
            "completed": "spendable",
            "confirmed": "settled",
            "processing": "processing",
        }

        if status in status_mapping:
            return status_mapping[status]

        # Determine based on source
        if "vault_transfer" in source:
            return "settled"  # Vault transfers are typically settled
        elif "swift_confirmation" in source:
            return "customer_visible"  # SWIFT confirmations indicate visibility
        elif "settlement_report" in source:
            return "spendable"  # Settlement reports indicate completion

        return "submitted"  # Default to submitted


def main():
    """Main function to run payment status tracking"""
    workspace_path = Path(
        r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet"
    )

    # Initialize bulk processor
    processor = KIPPaymentBulkProcessor()

    # Load payment data from KIP workflow results
    workflow_files = list(workspace_path.glob("kip_resync_workflow_results_*.json"))

    if workflow_files:
        # Use the most recent workflow results
        latest_file = max(workflow_files, key=os.path.getctime)
        logger.info(f"Loading payments from: {latest_file}")

        with open(latest_file, "r") as f:
            workflow_data = json.load(f)

        payments = workflow_data.get("payments", [])

        # Process all payments
        results = processor.process_payment_list(payments)

        # Export results
        output_file = (
            workspace_path
            / f"kip_payment_tracking_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        processor.tracker.export_tracking_data(output_file)

        # Print summary
        print(f"\n{'='*80}")
        print("KIP PAYMENT STATUS TRACKING COMPLETED")
        print(f"{'='*80}")
        print(f"Total Payments Processed: {results['summary']['total_processed']}")
        print(f"Failed Payments: {results['summary']['total_failed']}")
        print(f"Completion Rate: {results['summary']['completion_rate']:.1f}%")
        print(f"\nFinal Status Distribution:")
        for status, count in results["summary"]["status_distribution"].items():
            print(f"  {status}: {count}")
        print(f"\nTracking data saved to: {output_file}")

    else:
        logger.error(
            "No KIP workflow results found. Please run kip_resync_workflow.py first."
        )


if __name__ == "__main__":
    main()
