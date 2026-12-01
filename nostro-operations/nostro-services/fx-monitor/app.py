#!/usr/bin/env python3
"""
FX Auto-Release Monitor - South Africa
Monitors FX queue and auto-releases qualifying transactions
Uses Azure ServiceBus for queue messaging
"""

import os
import sys
import time
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
from azure.servicebus import ServiceBusClient, ServiceBusReceiveMode

try:
    import korenet_observability as kobs
except ImportError:  # local/dev layout: module lives in ../common
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "common"))
    import korenet_observability as kobs

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
SERVICEBUS_CONNECTION_STRING = os.getenv("SERVICEBUS_CONNECTION_STRING")
QUEUE_NAME = os.getenv("QUEUE_NAME", os.getenv("KAFKA_TOPIC", "fx.queue.za"))
AUTO_RELEASE_THRESHOLD = float(os.getenv("AUTO_RELEASE_THRESHOLD", "0.01"))
MAX_AUTO_RELEASE_PER_RUN = int(os.getenv("MAX_AUTO_RELEASE_PER_RUN", "200"))
HOLD_TIMEOUT_SECONDS = int(os.getenv("HOLD_TIMEOUT_SECONDS", "600"))
PRE_FUNDED_MINIMUM_ZAR = float(os.getenv("PRE_FUNDED_MINIMUM_ZAR", "500000"))
CURRENCIES = os.getenv("CURRENCIES", "ZAR,USD,EUR").split(",")

NOSTRO_API_URL = os.getenv(
    "NOSTRO_API_URL",
    "http://korenet-akskoreneet-nostro-management.korenet.svc.cluster.local",
)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("fx-monitor")


class FXMonitorService:
    def __init__(self):
        self.correlation_id = kobs.new_correlation_id()
        self.released_count = 0
        self.servicebus_client: Optional[ServiceBusClient] = None
        self.messages: List[Dict] = []

    def connect_servicebus(self) -> Optional[ServiceBusClient]:
        """Connect to Azure ServiceBus"""
        try:
            if not SERVICEBUS_CONNECTION_STRING:
                logger.error("SERVICEBUS_CONNECTION_STRING not configured")
                kobs.report_error(
                    "fx.monitor.servicebus_unconfigured",
                    RuntimeError("SERVICEBUS_CONNECTION_STRING missing"),
                    correlation_id=self.correlation_id,
                )
                return None

            self.servicebus_client = ServiceBusClient.from_connection_string(
                conn_str=SERVICEBUS_CONNECTION_STRING,
            )
            logger.info(f"Connected to ServiceBus, queue: {QUEUE_NAME}")
            return self.servicebus_client
        except Exception as e:
            logger.error(f"Failed to connect to ServiceBus: {e}")
            kobs.report_error(
                "fx.monitor.servicebus_connect_failed", e,
                correlation_id=self.correlation_id, queue=QUEUE_NAME,
            )
            return None

    def receive_messages(self) -> List[Dict]:
        """Receive messages from ServiceBus queue"""
        messages = []
        try:
            with self.servicebus_client.get_queue_receiver(
                queue_name=QUEUE_NAME,
                receive_mode=ServiceBusReceiveMode.PEEK_LOCK,
                max_wait_time=30,
            ) as receiver:
                for msg in receiver:
                    try:
                        body = str(msg)
                        transaction = json.loads(body)
                        messages.append(transaction)
                        receiver.complete_message(msg)
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON message: {body[:100]}")
                        receiver.complete_message(msg)
                    except Exception as e:
                        logger.error(f"Error processing message: {e}")
        except Exception as e:
            logger.error(f"Error receiving messages: {e}")
        return messages

    def check_pre_funded_balance(self) -> float:
        """Check pre-funded ZAR balance across nostro positions.

        Raises DependencyError on upstream failure — the caller fails
        closed rather than releasing against an unknown balance.
        """
        data = kobs.api_request(
            "GET", NOSTRO_API_URL, "/api/v1/nostro/positions",
            correlation_id=self.correlation_id, timeout=30,
        )
        positions = (data.get("data") or {}).get("positions") \
            or data.get("positions") or []
        balance = sum(
            float(p.get("balance") or 0)
            for p in positions
            if (p.get("currency") or "").upper() == "ZAR"
        )
        logger.info(f"Current ZAR nostro balance: {balance:,.2f}")
        return balance

    def should_auto_release(self, transaction: Dict) -> tuple[bool, str]:
        """Determine if transaction should be auto-released"""
        try:
            amount = float(transaction.get("amount", 0))
            currency = transaction.get("currency", "")
            hold_time = transaction.get("hold_time_seconds", 0)
            status = transaction.get("status", "")

            if currency not in CURRENCIES:
                return False, f"Currency {currency} not in auto-release list"

            if amount > AUTO_RELEASE_THRESHOLD:
                return (
                    False,
                    f"Amount {amount} exceeds threshold {AUTO_RELEASE_THRESHOLD}",
                )

            if hold_time < HOLD_TIMEOUT_SECONDS:
                return (
                    False,
                    f"Hold time {hold_time}s less than required {HOLD_TIMEOUT_SECONDS}s",
                )

            if status not in ["pending", "on_hold", "awaiting_release"]:
                return False, f"Status {status} not eligible for auto-release"

            return True, "Eligible for auto-release"

        except Exception as e:
            logger.error(f"Error checking auto-release eligibility: {e}")
            return False, str(e)

    def release_transaction(self, transaction: Dict) -> bool:
        """Release transaction to settlement queue (gated financial action).

        In propose mode the release is emitted as an approval proposal to
        EventBus + Teams and no state change is made. In armed mode the
        call executes and emits an audit event.
        """
        txn_id = transaction.get("txn_id")
        permitted, reason = kobs.gated_execution_permitted("fx_auto_release")
        if not permitted:
            logger.info(f"fx_auto_release gated for {txn_id}: {reason}")
            kobs.propose_gated_action(
                "fx_auto_release",
                {
                    "txn_id": txn_id,
                    "amount": transaction.get("amount"),
                    "currency": transaction.get("currency"),
                    "reason": reason,
                },
                correlation_id=self.correlation_id,
            )
            return False
        try:
            kobs.api_request(
                "POST", NOSTRO_API_URL, "/api/v1/swift/release/initiate",
                correlation_id=self.correlation_id,
                json_body={
                    "transferId": txn_id,
                    "uetr": transaction.get("uetr"),
                    "rail": "SWIFT",
                    "release_reason": "auto_release",
                    "currency": transaction.get("currency"),
                    "amount": transaction.get("amount"),
                    "correlationId": self.correlation_id,
                },
                timeout=30,
            )
            logger.info(f"Released transaction {txn_id}")
            self.released_count += 1
            kobs.emit_event(
                "fx.release.executed",
                {"txn_id": txn_id, "amount": transaction.get("amount"),
                 "currency": transaction.get("currency")},
                correlation_id=self.correlation_id,
            )
            return True
        except kobs.DependencyError as e:
            logger.error(f"Failed to release {txn_id}: {e}")
            kobs.emit_event(
                "fx.release.failed",
                {"txn_id": txn_id, "error": str(e)},
                correlation_id=self.correlation_id,
                teams_severity="error",
            )
            return False
        except Exception as e:
            logger.error(f"Error releasing transaction: {e}")
            kobs.report_error(
                "fx.release.error", e,
                correlation_id=self.correlation_id, txn_id=txn_id,
            )
            return False

    def process_messages(self):
        """Process collected messages from Event Hub"""
        logger.info(f"Processing {len(self.messages)} messages")

        try:
            balance = self.check_pre_funded_balance()
        except kobs.DependencyError as e:
            logger.error(f"Balance check dependency failure: {e}")
            kobs.emit_event(
                "fx.monitor.dependency_failed",
                {"dependency": "nostro_api", "error": str(e),
                 "endpoint": f"{NOSTRO_API_URL}/api/v1/nostro/positions",
                 "action": "auto_release_paused"},
                correlation_id=self.correlation_id,
                teams_severity="error",
            )
            return
        if balance < PRE_FUNDED_MINIMUM_ZAR:
            logger.error(
                f"Insufficient funds: {balance:,.2f} < {PRE_FUNDED_MINIMUM_ZAR:,.2f}"
            )
            logger.error("Pausing auto-release due to insufficient funds")
            kobs.emit_event(
                "fx.shortage",
                {"balance_zar": balance,
                 "required_zar": PRE_FUNDED_MINIMUM_ZAR,
                 "action": "auto_release_paused"},
                correlation_id=self.correlation_id,
                teams_severity="critical",
            )
            return

        processed = 0
        for transaction in self.messages:
            if self.released_count >= MAX_AUTO_RELEASE_PER_RUN:
                logger.info(
                    f"Reached max auto-release limit: {MAX_AUTO_RELEASE_PER_RUN}"
                )
                break

            should_release, reason = self.should_auto_release(transaction)

            if should_release:
                if self.release_transaction(transaction):
                    logger.info(f"Auto-released: {transaction.get('txn_id')}")
                else:
                    logger.warning(f"Failed to release: {transaction.get('txn_id')}")
            else:
                logger.debug(f"Skipped {transaction.get('txn_id')}: {reason}")

            processed += 1
            if processed >= 1000:  # Safety limit
                break

        logger.info(
            f"Processed {processed} messages, released {self.released_count} transactions"
        )

    def run(self) -> bool:
        """Main execution"""
        logger.info("Starting FX monitor service")
        kobs.emit_arm_attestation({"service": "fx-monitor"})
        kobs.emit_event(
            "fx.monitor.started",
            {"queue": QUEUE_NAME, "currencies": CURRENCIES,
             "execution_mode": kobs.EXECUTION_MODE,
             "arm_fingerprint": kobs.arm_fingerprint()},
            correlation_id=self.correlation_id,
        )

        client = self.connect_servicebus()
        if not client:
            logger.warning("No ServiceBus client available")
            return False

        try:
            # Receive messages from ServiceBus queue
            logger.info(f"Receiving messages from queue: {QUEUE_NAME}")
            self.messages = self.receive_messages()
            
            # Process collected messages
            if self.messages:
                logger.info(f"Received {len(self.messages)} messages")
                self.process_messages()
            else:
                logger.info("No messages in queue")

            return True
                
        except Exception as e:
            logger.exception(f"FX monitoring failed: {e}")
            kobs.report_error(
                "fx.monitor.failed", e,
                correlation_id=self.correlation_id,
            )
            return False
        finally:
            if self.servicebus_client:
                self.servicebus_client.close()


if __name__ == "__main__":
    run_once = os.getenv("RUN_ONCE", "").strip().lower() in ("1", "true", "yes")
    interval_seconds = int(os.getenv("FX_MONITOR_INTERVAL_SECONDS", "300"))

    while True:
        service = FXMonitorService()
        ok = service.run()
        if run_once:
            sys.exit(0 if ok else 1)

        logger.info("Sleeping %s seconds before next FX monitor cycle", interval_seconds)
        time.sleep(interval_seconds)
