#!/usr/bin/env python3
"""
FX Auto-Release Monitor - South Africa
Monitors FX queue and auto-releases qualifying transactions
Uses Azure Event Hubs for Azure ServiceBus compatibility
"""

import os
import sys
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
from azure.eventhub import EventHubConsumerClient
import requests

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
EVENTHUB_CONNECTION_STRING = os.getenv("SERVICEBUS_CONNECTION_STRING", os.getenv("EVENTHUB_CONNECTION_STRING", ""))
EVENTHUB_NAME = os.getenv("EVENTHUB_NAME", os.getenv("KAFKA_TOPIC", "fx.queue.za"))
CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "$Default")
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
        self.consumer_client: Optional[EventHubConsumerClient] = None
        self.messages: List[Dict] = []

    def connect_eventhub(self) -> Optional[EventHubConsumerClient]:
        """Connect to Azure Event Hub (ServiceBus)"""
        try:
            if not EVENTHUB_CONNECTION_STRING:
                logger.error("SERVICEBUS_CONNECTION_STRING not configured")
                return None
            
            self.consumer_client = EventHubConsumerClient.from_connection_string(
                conn_str=EVENTHUB_CONNECTION_STRING,
                consumer_group=CONSUMER_GROUP,
                eventhub_name=EVENTHUB_NAME,
            )
            logger.info(f"Connected to Event Hub: {EVENTHUB_NAME}")
            return self.consumer_client
        except Exception as e:
            logger.error(f"Failed to connect to Event Hub: {e}")
            return None

    def on_event(self, partition_context, event):
        """Process incoming event from Event Hub"""
        try:
            if event:
                body = event.body_as_str()
                transaction = json.loads(body)
                self.messages.append(transaction)
                partition_context.update_checkpoint(event)
        except Exception as e:
            logger.error(f"Error processing event: {e}")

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

    def run(self):
        """Main execution"""
        logger.info("Starting FX monitor service")

        client = self.connect_eventhub()
        if not client:
            logger.warning("No Event Hub client available, exiting")
            sys.exit(0)  # Exit cleanly for development

        try:
            # Receive events for up to 60 seconds
            logger.info("Receiving events from Event Hub...")
            with client:
                client.receive(
                    on_event=self.on_event,
                    starting_position="-1",  # Start from beginning
                    max_wait_time=60,  # Wait up to 60 seconds for events
                )
            
            # Process collected messages
            if self.messages:
                self.process_messages()
            else:
                logger.info("No messages received from Event Hub")
                
        except Exception as e:
            logger.exception(f"FX monitoring failed: {e}")
            sys.exit(1)
        finally:
            if self.consumer_client:
                self.consumer_client.close()


if __name__ == "__main__":
    service = FXMonitorService()
    service.run()
