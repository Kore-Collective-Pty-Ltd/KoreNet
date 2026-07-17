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
import requests

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
SERVICEBUS_CONNECTION_STRING = os.getenv("SERVICEBUS_CONNECTION_STRING")
QUEUE_NAME = os.getenv("QUEUE_NAME", os.getenv("KAFKA_TOPIC", "fx.queue.za"))
AUTO_RELEASE_THRESHOLD = float(os.getenv("AUTO_RELEASE_THRESHOLD", "0.01"))
MAX_AUTO_RELEASE_PER_RUN = int(os.getenv("MAX_AUTO_RELEASE_PER_RUN", "200"))
HOLD_TIMEOUT_SECONDS = int(os.getenv("HOLD_TIMEOUT_SECONDS", "600"))
PRE_FUNDED_MINIMUM_ZAR = float(os.getenv("PRE_FUNDED_MINIMUM_ZAR", "500000"))
CURRENCIES = os.getenv("CURRENCIES", "ZAR,USD,EUR").split(",")

NOSTRO_API_URL = "https://sentinelapi.korenet.cloud/api/v1"
API_TOKEN = os.getenv("NOSTRO_API_TOKEN", os.getenv("API_TOKEN"))

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("fx-monitor")


class FXMonitorService:
    def __init__(self):
        self.session = requests.Session()
        if API_TOKEN:
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {API_TOKEN}",
                    "Content-Type": "application/json",
                }
            )
        self.released_count = 0
        self.servicebus_client: Optional[ServiceBusClient] = None
        self.messages: List[Dict] = []

    def connect_servicebus(self) -> Optional[ServiceBusClient]:
        """Connect to Azure ServiceBus"""
        try:
            if not SERVICEBUS_CONNECTION_STRING:
                logger.error("SERVICEBUS_CONNECTION_STRING not configured")
                return None
            
            self.servicebus_client = ServiceBusClient.from_connection_string(
                conn_str=SERVICEBUS_CONNECTION_STRING,
            )
            logger.info(f"Connected to ServiceBus, queue: {QUEUE_NAME}")
            return self.servicebus_client
        except Exception as e:
            logger.error(f"Failed to connect to ServiceBus: {e}")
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
        """Check pre-funded ZAR balance"""
        try:
            response = self.session.get(
                f"{NOSTRO_API_URL}/nostro/balance",
                params={"currency": "ZAR"},
                timeout=10,
            )
            if response.status_code == 200:
                balance = response.json().get("balance", 0)
                logger.info(f"Current ZAR balance: {balance:,.2f}")
                return float(balance)
            else:
                logger.warning(f"Balance check returned status {response.status_code}")
                return 0
        except Exception as e:
            logger.error(f"Failed to check balance: {e}")
            return 0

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
        """Release transaction to settlement queue"""
        try:
            txn_id = transaction.get("txn_id")

            response = self.session.post(
                f"{NOSTRO_API_URL}/nostro/release",
                json={
                    "txn_id": txn_id,
                    "release_reason": "auto_release",
                    "currency": transaction.get("currency"),
                    "amount": transaction.get("amount"),
                },
                timeout=30,
            )

            if response.status_code in [200, 201]:
                logger.info(f"Released transaction {txn_id}")
                self.released_count += 1
                return True
            else:
                logger.error(f"Failed to release {txn_id}: HTTP {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Error releasing transaction: {e}")
            return False

    def process_messages(self):
        """Process collected messages from Event Hub"""
        logger.info(f"Processing {len(self.messages)} messages")

        balance = self.check_pre_funded_balance()
        if balance < PRE_FUNDED_MINIMUM_ZAR:
            logger.error(
                f"Insufficient funds: {balance:,.2f} < {PRE_FUNDED_MINIMUM_ZAR:,.2f}"
            )
            logger.error("Pausing auto-release due to insufficient funds")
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

        client = self.connect_servicebus()
        if not client:
            logger.warning("No ServiceBus client available")
            return True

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
