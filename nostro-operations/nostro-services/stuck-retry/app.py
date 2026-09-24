#!/usr/bin/env python3
"""
Stuck Transaction Retry Service - South Africa
Automatically retries stuck transactions with exponential backoff
"""

import os
import sys
import time
import json
import logging
import requests
from datetime import datetime
from typing import List, Dict
from concurrent.futures import ThreadPoolExecutor, as_completed

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
API_GATEWAY = os.getenv("API_GATEWAY", "https://sentinelapi.korenet.cloud/v1")
API_TOKEN = os.getenv("API_TOKEN")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "5"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))
CONCURRENCY = int(os.getenv("CONCURRENCY", "5"))
LOCATION = os.getenv("LOCATION", "SA_NOSTRO")
STATUS_FILTER = os.getenv(
    "STATUS_FILTER", "stuck,pending_confirm,awaiting_mirror"
).split(",")
AGE_SECONDS_GTE = int(os.getenv("AGE_SECONDS_GTE", "120"))
BACKOFF_SECONDS = list(
    map(int, os.getenv("BACKOFF_SECONDS", "30,60,120,300,600").split(","))
)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("stuck-retry")


class StuckRetryService:
    def __init__(self):
        self.session = requests.Session()
        if API_TOKEN:
            self.session.headers.update(
                {
                    "Authorization": f"Bearer {API_TOKEN}",
                    "Content-Type": "application/json",
                }
            )
        self.retry_stats = {"total": 0, "success": 0, "failed": 0}

    def fetch_stuck_transactions(self) -> List[Dict]:
        """Fetch stuck transactions from API"""
        try:
            response = self.session.get(
                f"{API_GATEWAY}/transactions/stuck",
                params={
                    "location": LOCATION,
                    "status": ",".join(STATUS_FILTER),
                    "age_seconds_gte": AGE_SECONDS_GTE,
                    "limit": BATCH_SIZE,
                },
                timeout=30,
            )

            if response.status_code == 200:
                transactions = response.json()
                logger.info(f"Found {len(transactions)} stuck transactions")
                return transactions
            else:
                logger.error(f"API returned status {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Failed to fetch stuck transactions: {e}")
            return []

    def resend_swift_message(self, txn: Dict) -> bool:
        """Resend SWIFT message for transaction"""
        try:
            txn_id = txn.get("txn_id")
            message_type = txn.get("message_type", "MT103")

            response = self.session.post(
                f"{API_GATEWAY}/swift/resend",
                json={"txn_id": txn_id, "message_type": message_type},
                timeout=60,
            )

            if response.status_code in [200, 201]:
                logger.info(f"Resent SWIFT message for {txn_id}")
                return True
            else:
                logger.warning(
                    f"SWIFT resend failed for {txn_id}: HTTP {response.status_code}"
                )
                return False
        except Exception as e:
            logger.error(f"Error resending SWIFT message: {e}")
            return False

    def reconcile_accounts(self, txn: Dict) -> bool:
        """Trigger account reconciliation for transaction"""
        try:
            txn_id = txn.get("txn_id")

            response = self.session.post(
                f"{API_GATEWAY}/reconcile", json={"txn_id": txn_id}, timeout=30
            )

            if response.status_code in [200, 201]:
                logger.info(f"Reconciled accounts for {txn_id}")
                return True
            else:
                logger.warning(f"Reconciliation failed for {txn_id}")
                return False
        except Exception as e:
            logger.error(f"Error reconciling accounts: {e}")
            return False

    def force_settle(self, txn: Dict) -> bool:
        """Force settlement if reconciled"""
        try:
            txn_id = txn.get("txn_id")

            if txn.get("status") != "reconciled":
                logger.debug(
                    f"Transaction {txn_id} not in reconciled status, skipping force settle"
                )
                return False

            response = self.session.post(
                f"{API_GATEWAY}/settlement/force", json={"txn_id": txn_id}, timeout=30
            )

            if response.status_code in [200, 201]:
                logger.info(f"Force settled {txn_id}")
                return True
            else:
                logger.warning(f"Force settlement failed for {txn_id}")
                return False
        except Exception as e:
            logger.error(f"Error force settling: {e}")
            return False

    def retry_transaction(self, txn: Dict) -> bool:
        """Retry stuck transaction with all actions"""
        txn_id = txn.get("txn_id")
        attempts = txn.get("retry_attempts", 0)

        if attempts >= MAX_RETRIES:
            logger.warning(f"Transaction {txn_id} exceeded max retries ({MAX_RETRIES})")
            return False

        logger.info(
            f"Retrying transaction {txn_id} (attempt {attempts + 1}/{MAX_RETRIES})"
        )

        success = False

        if self.resend_swift_message(txn):
            if self.reconcile_accounts(txn):
                if self.force_settle(txn):
                    success = True

        if not success and attempts < len(BACKOFF_SECONDS):
            backoff = BACKOFF_SECONDS[attempts]
            logger.info(f"Waiting {backoff}s before next retry for {txn_id}")
            time.sleep(backoff)

        return success

    def process_stuck_transactions(self, transactions: List[Dict]):
        """Process stuck transactions with parallel execution"""
        logger.info(
            f"Processing {len(transactions)} stuck transactions with {CONCURRENCY} workers"
        )

        with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
            futures = {
                executor.submit(self.retry_transaction, txn): txn
                for txn in transactions
            }

            for future in as_completed(futures):
                txn = futures[future]
                self.retry_stats["total"] += 1

                try:
                    success = future.result()
                    if success:
                        self.retry_stats["success"] += 1
                        logger.info(f"Successfully retried {txn.get('txn_id')}")
                    else:
                        self.retry_stats["failed"] += 1
                        logger.warning(f"Failed to retry {txn.get('txn_id')}")
                except Exception as e:
                    self.retry_stats["failed"] += 1
                    logger.exception(f"Exception processing {txn.get('txn_id')}: {e}")

    def run(self) -> bool:
        """Main execution"""
        logger.info("Starting stuck transaction retry service")

        try:
            transactions = self.fetch_stuck_transactions()

            if not transactions:
                logger.info("No stuck transactions to process")
                return True

            self.process_stuck_transactions(transactions)

            logger.info(
                f"Retry complete: {self.retry_stats['total']} total, "
                f"{self.retry_stats['success']} success, "
                f"{self.retry_stats['failed']} failed"
            )

            return self.retry_stats["failed"] == 0

        except Exception as e:
            logger.exception(f"Stuck retry service failed: {e}")
            return False


if __name__ == "__main__":
    run_once = os.getenv("RUN_ONCE", "").strip().lower() in ("1", "true", "yes")
    interval_seconds = int(os.getenv("RETRY_INTERVAL_SECONDS", "300"))

    while True:
        service = StuckRetryService()
        ok = service.run()
        if run_once:
            sys.exit(0 if ok else 1)

        logger.info("Sleeping %s seconds before next retry cycle", interval_seconds)
        time.sleep(interval_seconds)
