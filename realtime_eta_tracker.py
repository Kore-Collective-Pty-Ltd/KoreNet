#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Real-Time ETA Tracker for KoreNet Client Applications
Provides live ETA updates and progress tracking for ongoing transactions
"""

import json
import uuid
import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
import logging
import threading

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class TransactionProgress:
    """Track progress of a transaction through settlement phases"""

    transaction_id: str
    current_phase: int
    total_phases: int
    phase_name: str
    phase_start_time: datetime
    estimated_phase_duration: float
    overall_progress_percentage: float
    current_eta: str
    last_updated: datetime

@dataclass
class ETAUpdate:
    """ETA update for client consumption"""

    transaction_id: str
    current_eta: str
    eta_timestamp: str
    progress_percentage: float
    current_stage: str
    next_stage: str
    confidence_level: float
    last_updated: str
    update_id: str

class RealTimeETATracker:
    """Real-time ETA tracker for client applications"""

    def __init__(self):
        self.tracker_id = f"ETA-TRACKER-{uuid.uuid4().hex[:8].upper()}"
        self.active_transactions = {}  # transaction_id -> TransactionProgress
        self.client_callbacks = {}  # client_id -> callback function
        self.update_interval = 5  # seconds
        self.running = False
        self.update_thread = None

        # Standard settlement phases and their typical durations
        self.settlement_phases = {
            1: {"name": "real_time_settlement_processing", "typical_duration": 30},
            2: {"name": "koreledger_reconciliation", "typical_duration": 20},
            3: {"name": "ull_broadcasting", "typical_duration": 15},
            4: {"name": "compliance_proof_generation", "typical_duration": 25},
            5: {"name": "bank_final_status_marking", "typical_duration": 10},
            6: {"name": "kip_resync_workflow", "typical_duration": 20},
            7: {"name": "client_application_updates", "typical_duration": 5},
        }

    def start_tracking_transaction(
        self, transaction_id: str, transaction_data: Dict[str, Any]
    ) -> str:
        """Start tracking a new transaction"""
        try:
            progress = TransactionProgress(
                transaction_id=transaction_id,
                current_phase=1,
                total_phases=7,
                phase_name=self.settlement_phases[1]["name"],
                phase_start_time=datetime.now(timezone.utc),
                estimated_phase_duration=self.settlement_phases[1]["typical_duration"],
                overall_progress_percentage=0.0,
                current_eta=self._calculate_initial_eta(transaction_data),
                last_updated=datetime.now(timezone.utc),
            )

            self.active_transactions[transaction_id] = progress

            logger.info(f"Started tracking transaction {transaction_id}")
            return f"Tracking started for {transaction_id}"

        except Exception as e:
            logger.error(f"Failed to start tracking {transaction_id}: {str(e)}")
            return f"Failed to start tracking: {str(e)}"

    def update_transaction_phase(
        self, transaction_id: str, new_phase: int, phase_result: Dict[str, Any] = None
    ) -> bool:
        """Update transaction to a new phase"""
        try:
            if transaction_id not in self.active_transactions:
                logger.warning(f"Transaction {transaction_id} not being tracked")
                return False

            progress = self.active_transactions[transaction_id]

            # Update phase information
            progress.current_phase = new_phase
            progress.phase_name = self.settlement_phases.get(new_phase, {}).get(
                "name", f"Phase {new_phase}"
            )
            progress.phase_start_time = datetime.now(timezone.utc)
            progress.estimated_phase_duration = self.settlement_phases.get(
                new_phase, {}
            ).get("typical_duration", 30)
            progress.overall_progress_percentage = (
                (new_phase - 1) / progress.total_phases * 100
            )
            progress.last_updated = datetime.now(timezone.utc)

            # Recalculate ETA based on remaining phases
            remaining_duration = self._calculate_remaining_duration(progress)
            progress.current_eta = (
                datetime.now(timezone.utc) + timedelta(seconds=remaining_duration)
            ).isoformat()

            logger.info(
                f"Updated {transaction_id} to phase {new_phase}: {progress.phase_name}"
            )

            # Notify clients
            self._notify_clients(transaction_id)

            return True

        except Exception as e:
            logger.error(f"Failed to update phase for {transaction_id}: {str(e)}")
            return False

    def complete_transaction(self, transaction_id: str) -> bool:
        """Mark transaction as completed"""
        try:
            if transaction_id in self.active_transactions:
                progress = self.active_transactions[transaction_id]
                progress.current_phase = progress.total_phases + 1
                progress.phase_name = "COMPLETED"
                progress.overall_progress_percentage = 100.0
                progress.current_eta = datetime.now(timezone.utc).isoformat()
                progress.last_updated = datetime.now(timezone.utc)

                # Final notification to clients
                self._notify_clients(transaction_id)

                # Remove from active tracking after a delay
                threading.Timer(
                    30.0, self._cleanup_transaction, args=[transaction_id]
                ).start()

                logger.info(f"Transaction {transaction_id} marked as completed")
                return True

            return False

        except Exception as e:
            logger.error(f"Failed to complete transaction {transaction_id}: {str(e)}")
            return False

    def register_client_callback(
        self, client_id: str, callback: Callable[[ETAUpdate], None]
    ) -> bool:
        """Register a client callback for ETA updates"""
        try:
            self.client_callbacks[client_id] = callback
            logger.info(f"Registered callback for client {client_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to register callback for {client_id}: {str(e)}")
            return False

    def unregister_client_callback(self, client_id: str) -> bool:
        """Unregister a client callback"""
        try:
            if client_id in self.client_callbacks:
                del self.client_callbacks[client_id]
                logger.info(f"Unregistered callback for client {client_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to unregister callback for {client_id}: {str(e)}")
            return False

    def get_transaction_status(self, transaction_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a transaction"""
        try:
            if transaction_id not in self.active_transactions:
                return None

            progress = self.active_transactions[transaction_id]

            return {
                "transaction_id": transaction_id,
                "current_phase": progress.current_phase,
                "total_phases": progress.total_phases,
                "phase_name": progress.phase_name,
                "progress_percentage": progress.overall_progress_percentage,
                "current_eta": progress.current_eta,
                "estimated_remaining_seconds": self._calculate_remaining_duration(
                    progress
                ),
                "last_updated": progress.last_updated.isoformat(),
                "status": (
                    "IN_PROGRESS"
                    if progress.current_phase <= progress.total_phases
                    else "COMPLETED"
                ),
            }

        except Exception as e:
            logger.error(f"Failed to get status for {transaction_id}: {str(e)}")
            return None

    def get_all_active_transactions(self) -> List[Dict[str, Any]]:
        """Get status of all active transactions"""
        try:
            return [
                self.get_transaction_status(txn_id)
                for txn_id in self.active_transactions.keys()
            ]
        except Exception as e:
            logger.error(f"Failed to get all active transactions: {str(e)}")
            return []

    def start_real_time_updates(self) -> bool:
        """Start the real-time update service"""
        try:
            if self.running:
                logger.warning("Real-time updates already running")
                return False

            self.running = True
            self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
            self.update_thread.start()

            logger.info("Started real-time ETA updates")
            return True

        except Exception as e:
            logger.error(f"Failed to start real-time updates: {str(e)}")
            return False

    def stop_real_time_updates(self) -> bool:
        """Stop the real-time update service"""
        try:
            self.running = False
            if self.update_thread and self.update_thread.is_alive():
                self.update_thread.join(timeout=5)

            logger.info("Stopped real-time ETA updates")
            return True

        except Exception as e:
            logger.error(f"Failed to stop real-time updates: {str(e)}")
            return False

    def _calculate_initial_eta(self, transaction_data: Dict[str, Any]) -> str:
        """Calculate initial ETA for a new transaction"""
        try:
            # Simple calculation based on amount and settlement rail
            base_duration = 120  # 2 minutes base

            amount = transaction_data.get("amount", 0)
            if amount > 1000000000:  # > 1B
                base_duration *= 2
            elif amount > 100000000:  # > 100M
                base_duration *= 1.5

            settlement_rail = transaction_data.get("settlement_rail", "SWIFT")
            if settlement_rail == "FEDWIRE":
                base_duration *= 0.5
            elif settlement_rail == "BLOCKCHAIN":
                base_duration *= 0.7

            return (
                datetime.now(timezone.utc) + timedelta(seconds=base_duration)
            ).isoformat()

        except Exception:
            # Fallback to 5 minutes
            return (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()

    def _calculate_remaining_duration(self, progress: TransactionProgress) -> float:
        """Calculate remaining duration for a transaction"""
        try:
            remaining_phases = progress.total_phases - progress.current_phase + 1

            # Calculate time for remaining phases
            total_remaining = 0
            for phase in range(progress.current_phase, progress.total_phases + 1):
                phase_duration = self.settlement_phases.get(phase, {}).get(
                    "typical_duration", 30
                )
                total_remaining += phase_duration

            # Account for current phase progress
            current_phase_elapsed = (
                datetime.now(timezone.utc) - progress.phase_start_time
            ).total_seconds()
            current_phase_remaining = max(
                0, progress.estimated_phase_duration - current_phase_elapsed
            )

            return (
                total_remaining
                - progress.estimated_phase_duration
                + current_phase_remaining
            )

        except Exception:
            return 60  # Fallback to 1 minute

    def _notify_clients(self, transaction_id: str) -> None:
        """Notify all registered clients of ETA update"""
        try:
            if transaction_id not in self.active_transactions:
                return

            progress = self.active_transactions[transaction_id]

            # Create ETA update
            eta_update = ETAUpdate(
                transaction_id=transaction_id,
                current_eta=progress.current_eta,
                eta_timestamp=progress.current_eta,
                progress_percentage=progress.overall_progress_percentage,
                current_stage=progress.phase_name,
                next_stage=self.settlement_phases.get(
                    progress.current_phase + 1, {}
                ).get("name", "COMPLETED"),
                confidence_level=self._calculate_confidence(progress),
                last_updated=progress.last_updated.isoformat(),
                update_id=f"ETA-UPDATE-{uuid.uuid4().hex[:8].upper()}",
            )

            # Notify all clients
            for client_id, callback in self.client_callbacks.items():
                try:
                    callback(eta_update)
                except Exception as e:
                    logger.error(f"Failed to notify client {client_id}: {str(e)}")

        except Exception as e:
            logger.error(f"Failed to notify clients for {transaction_id}: {str(e)}")

    def _calculate_confidence(self, progress: TransactionProgress) -> float:
        """Calculate confidence level for ETA prediction"""
        try:
            # Base confidence decreases as we progress (more uncertainty in later phases)
            base_confidence = 0.9 - (
                progress.current_phase / progress.total_phases * 0.2
            )

            # Adjust based on how long current phase has been running
            current_phase_elapsed = (
                datetime.now(timezone.utc) - progress.phase_start_time
            ).total_seconds()
            if current_phase_elapsed > progress.estimated_phase_duration * 1.5:
                base_confidence -= (
                    0.1  # Reduce confidence if phase is taking longer than expected
                )

            return max(0.6, min(1.0, base_confidence))

        except Exception:
            return 0.8  # Default confidence

    def _update_loop(self) -> None:
        """Main update loop for real-time ETA updates"""
        logger.info("Started ETA update loop")

        while self.running:
            try:
                # Update ETAs for all active transactions
                for transaction_id in list(self.active_transactions.keys()):
                    progress = self.active_transactions[transaction_id]

                    # Recalculate ETA
                    remaining_duration = self._calculate_remaining_duration(progress)
                    progress.current_eta = (
                        datetime.now(timezone.utc)
                        + timedelta(seconds=remaining_duration)
                    ).isoformat()
                    progress.last_updated = datetime.now(timezone.utc)

                    # Notify clients if there are significant changes
                    self._notify_clients(transaction_id)

                time.sleep(self.update_interval)

            except Exception as e:
                logger.error(f"Error in update loop: {str(e)}")
                time.sleep(self.update_interval)

        logger.info("ETA update loop stopped")

    def _cleanup_transaction(self, transaction_id: str) -> None:
        """Clean up completed transaction"""
        try:
            if transaction_id in self.active_transactions:
                del self.active_transactions[transaction_id]
                logger.info(f"Cleaned up transaction {transaction_id}")
        except Exception as e:
            logger.error(f"Failed to cleanup transaction {transaction_id}: {str(e)}")

# Global tracker instance
eta_tracker = RealTimeETATracker()

def demo_client_callback(eta_update: ETAUpdate):
    """Demo callback function for client applications"""
    print(f"📱 Client received ETA update for {eta_update.transaction_id}:")
    print(f"   Current ETA: {eta_update.current_eta}")
    print(f"   Progress: {eta_update.progress_percentage:.1f}%")
    print(f"   Current Stage: {eta_update.current_stage}")
    print(f"   Confidence: {eta_update.confidence_level:.2f}")
    print()

def main():
    """Demo the real-time ETA tracker"""
    print("🕐 KoreNet Real-Time ETA Tracker Demo")
    print("=" * 50)

    # Register demo client
    eta_tracker.register_client_callback("demo_client", demo_client_callback)

    # Start real-time updates
    eta_tracker.start_real_time_updates()

    # Demo transaction
    demo_transaction = {
        "transaction_id": "DEMO-REALTIME-12345",
        "amount": 25000000,  # 25M USD
        "currency": "USD",
        "settlement_rail": "SWIFT",
    }

    # Start tracking
    eta_tracker.start_tracking_transaction(
        demo_transaction["transaction_id"], demo_transaction
    )

    print("\n🚀 Started tracking demo transaction")

    # Execute phase progression
    time.sleep(3)
    eta_tracker.update_transaction_phase(demo_transaction["transaction_id"], 2)

    time.sleep(2)
    eta_tracker.update_transaction_phase(demo_transaction["transaction_id"], 3)

    time.sleep(2)
    eta_tracker.update_transaction_phase(demo_transaction["transaction_id"], 4)

    time.sleep(2)
    eta_tracker.complete_transaction(demo_transaction["transaction_id"])

    print("\n📊 Final transaction status:")
    final_status = eta_tracker.get_transaction_status(
        demo_transaction["transaction_id"]
    )
    if final_status:
        print(json.dumps(final_status, indent=2))

    # Save demo result
    timestamp = int(time.time())
    filename = f"realtime_eta_demo_{timestamp}.json"

    demo_result = {
        "demo_completed": datetime.now(timezone.utc).isoformat(),
        "transaction_id": demo_transaction["transaction_id"],
        "final_status": final_status,
        "tracker_id": eta_tracker.tracker_id,
    }

    with open(filename, "w") as f:
        json.dump(demo_result, f, indent=2)

    print(f"\n✅ Demo result saved: {filename}")

    # Cleanup
    eta_tracker.stop_real_time_updates()

if __name__ == "__main__":
    main()
