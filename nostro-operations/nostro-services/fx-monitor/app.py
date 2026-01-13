#!/usr/bin/env python3
"""
FX Auto-Release Monitor - South Africa
Monitors FX queue and auto-releases qualifying transactions
"""

import os
import sys
import json
import logging
from datetime import datetime
from typing import List, Dict
from kafka import KafkaConsumer
import requests

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "korenet-servicebus.servicebus.windows.net:9093")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "fx.queue.za")
KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "nostro-fx-monitor")
KAFKA_SECURITY_PROTOCOL = os.getenv("KAFKA_SECURITY_PROTOCOL", "SASL_SSL")
KAFKA_SASL_MECHANISM = os.getenv("KAFKA_SASL_MECHANISM", "PLAIN")
KAFKA_SASL_USERNAME = os.getenv("KAFKA_SASL_USERNAME", "$ConnectionString")
KAFKA_SASL_PASSWORD = os.getenv("KAFKA_SASL_PASSWORD", os.getenv("SERVICEBUS_CONNECTION_STRING", ""))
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

    def connect_kafka(self) -> KafkaConsumer:
        """Connect to Kafka with SASL authentication for Azure ServiceBus"""
        try:
            kafka_config = {
                "bootstrap_servers": KAFKA_BOOTSTRAP,
                "group_id": KAFKA_CONSUMER_GROUP,
                "auto_offset_reset": "earliest",
                "enable_auto_commit": True,
                "value_deserializer": lambda m: json.loads(m.decode("utf-8")),
            }
            
            # Add SASL authentication if configured (required for Azure ServiceBus)
            if KAFKA_SECURITY_PROTOCOL and KAFKA_SASL_PASSWORD:
                kafka_config.update({
                    "security_protocol": KAFKA_SECURITY_PROTOCOL,
                    "sasl_mechanism": KAFKA_SASL_MECHANISM,
                    "sasl_plain_username": KAFKA_SASL_USERNAME,
                    "sasl_plain_password": KAFKA_SASL_PASSWORD,
                })
                logger.info(f"Using SASL authentication for Kafka ({KAFKA_SECURITY_PROTOCOL})")
            
            consumer = KafkaConsumer(KAFKA_TOPIC, **kafka_config)
            logger.info(f"Connected to Kafka topic {KAFKA_TOPIC}")
            return consumer
        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            return None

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

    def process_fx_queue(self, consumer: KafkaConsumer):
        """Process FX queue messages"""
        logger.info("Starting FX queue processing")

        balance = self.check_pre_funded_balance()
        if balance < PRE_FUNDED_MINIMUM_ZAR:
            logger.error(
                f"Insufficient funds: {balance:,.2f} < {PRE_FUNDED_MINIMUM_ZAR:,.2f}"
            )
            logger.error("Pausing auto-release due to insufficient funds")
            return

        processed = 0
        for message in consumer:
            if self.released_count >= MAX_AUTO_RELEASE_PER_RUN:
                logger.info(
                    f"Reached max auto-release limit: {MAX_AUTO_RELEASE_PER_RUN}"
                )
                break

            transaction = message.value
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

        consumer = self.connect_kafka()
        if not consumer:
            logger.warning("No Kafka consumer available, exiting")
            sys.exit(0)  # Exit cleanly for development

        try:
            self.process_fx_queue(consumer)
        except Exception as e:
            logger.exception(f"FX monitoring failed: {e}")
            sys.exit(1)
        finally:
            if consumer:
                consumer.close()


if __name__ == "__main__":
    service = FXMonitorService()
    service.run()
