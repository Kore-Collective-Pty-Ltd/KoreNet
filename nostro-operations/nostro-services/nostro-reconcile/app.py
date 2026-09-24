#!/usr/bin/env python3
"""
Nostro Reconciliation Service - South Africa
Automated two-way reconciliation between mirror ledger and nostro ledger
"""

import os
import sys
import time
import json
import logging
import psycopg2
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
REGION = os.getenv("REGION", "ZA")
RECON_DB_URI = os.getenv("RECON_DB_URI")
NOSTRO_API_TOKEN = os.getenv("NOSTRO_API_TOKEN")
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY")
TOLERANCE_AMOUNT = float(os.getenv("TOLERANCE_AMOUNT", "0.01"))
RECONCILE_MODE = os.getenv("RECONCILE_MODE", "two_way")
NOSTRO_API_URL = os.getenv(
    "NOSTRO_API_URL", "http://sentinel-api.default.svc.cluster.local"
)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("nostro-reconcile")


class NostroReconciliationService:
    def __init__(self):
        self.db_conn = None
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {NOSTRO_API_TOKEN}",
                "Content-Type": "application/json",
            }
        )

    def connect_db(self):
        """Connect to reconciliation database"""
        try:
            self.db_conn = psycopg2.connect(RECON_DB_URI)
            logger.info("Connected to reconciliation database")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False

    def get_last_sync_time(self) -> Optional[datetime]:
        """Get the last successful sync timestamp"""
        try:
            with self.db_conn.cursor() as cursor:
                cursor.execute(
                    "SELECT max(processed_at) FROM mirror_nostro_sync WHERE region = %s",
                    (REGION,),
                )
                result = cursor.fetchone()
                return (
                    result[0]
                    if result and result[0]
                    else datetime.now() - timedelta(days=1)
                )
        except Exception as e:
            logger.error(f"Failed to get last sync time: {e}")
            return datetime.now() - timedelta(days=1)

    def fetch_mirror_ledger_transactions(self, since: datetime) -> List[Dict]:
        """Fetch transactions from mirror ledger"""
        try:
            with self.db_conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT txn_id, amount, currency, status, nostro_ref, mirror_ref, updated_at 
                    FROM nostro_ledger 
                    WHERE region=%s AND updated_at >= %s
                """,
                    (REGION, since),
                )

                columns = [desc[0] for desc in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))

                logger.info(f"Fetched {len(results)} transactions from mirror ledger")
                return results
        except Exception as e:
            logger.error(f"Failed to fetch mirror ledger transactions: {e}")
            return []

    def fetch_nostro_ledger_transactions(self, since: datetime) -> List[Dict]:
        """Fetch transactions from nostro ledger API"""
        try:
            response = self.session.get(
                f"{NOSTRO_API_URL}/nostro/transactions",
                params={"region": REGION, "since": since.isoformat()},
                timeout=30,
            )

            if response.status_code == 200:
                data = response.json()
                logger.info(f"Fetched {len(data)} transactions from nostro API")
                return data
            else:
                logger.error(f"Nostro API returned status {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Failed to fetch nostro ledger transactions: {e}")
            return []

    def reconcile_transactions(self, mirror_txns: List[Dict], nostro_txns: List[Dict]):
        """Perform two-way reconciliation"""
        mismatches = []
        matched = 0

        mirror_map = {t["txn_id"]: t for t in mirror_txns}
        nostro_map = {t.get("txn_id"): t for t in nostro_txns}

        all_txn_ids = set(mirror_map.keys()) | set(nostro_map.keys())

        for txn_id in all_txn_ids:
            mirror_txn = mirror_map.get(txn_id)
            nostro_txn = nostro_map.get(txn_id)

            if not mirror_txn:
                mismatches.append(
                    {
                        "txn_id": txn_id,
                        "type": "missing_in_mirror",
                        "nostro_amount": nostro_txn.get("amount"),
                        "nostro_status": nostro_txn.get("status"),
                    }
                )
            elif not nostro_txn:
                mismatches.append(
                    {
                        "txn_id": txn_id,
                        "type": "missing_in_nostro",
                        "mirror_amount": mirror_txn["amount"],
                        "mirror_status": mirror_txn["status"],
                    }
                )
            else:
                mirror_amount = float(mirror_txn["amount"])
                nostro_amount = float(nostro_txn.get("amount", 0))

                if abs(mirror_amount - nostro_amount) > TOLERANCE_AMOUNT:
                    mismatches.append(
                        {
                            "txn_id": txn_id,
                            "type": "amount_mismatch",
                            "mirror_amount": mirror_amount,
                            "nostro_amount": nostro_amount,
                            "difference": abs(mirror_amount - nostro_amount),
                        }
                    )
                else:
                    matched += 1

        logger.info(
            f"Reconciliation complete: {matched} matched, {len(mismatches)} mismatches"
        )
        return matched, mismatches

    def handle_mismatches(self, mismatches: List[Dict]):
        """Handle reconciliation mismatches"""
        for mismatch in mismatches:
            try:
                with self.db_conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO nostro_audit_logs 
                        (txn_id, action, actor, created_at, payload, region)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                        (
                            mismatch["txn_id"],
                            "reconciliation_mismatch",
                            "nostro_auto",
                            datetime.now(),
                            json.dumps(mismatch),
                            REGION,
                        ),
                    )
                self.db_conn.commit()
                logger.warning(
                    f"Logged mismatch for txn {mismatch['txn_id']}: {mismatch['type']}"
                )

                if mismatch.get("difference", 0) > 100:
                    self.send_alert(mismatch)
            except Exception as e:
                logger.error(f"Failed to handle mismatch {mismatch['txn_id']}: {e}")

    def send_alert(self, mismatch: Dict):
        """Send alert for critical mismatches"""
        logger.critical(f"CRITICAL MISMATCH: {json.dumps(mismatch, indent=2)}")

    def update_sync_status(self):
        """Update last sync timestamp"""
        try:
            with self.db_conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO mirror_nostro_sync (region, processed_at, status)
                    VALUES (%s, %s, %s)
                """,
                    (REGION, datetime.now(), "success"),
                )
            self.db_conn.commit()
            logger.info("Updated sync status")
        except Exception as e:
            logger.error(f"Failed to update sync status: {e}")

    def run(self):
        """Main reconciliation run"""
        logger.info(f"Starting nostro reconciliation for region {REGION}")

        if not self.connect_db():
            logger.error("Cannot proceed without database connection")
            return False

        try:
            last_sync = self.get_last_sync_time()
            logger.info(f"Last sync: {last_sync}")

            mirror_txns = self.fetch_mirror_ledger_transactions(last_sync)
            nostro_txns = self.fetch_nostro_ledger_transactions(last_sync)

            matched, mismatches = self.reconcile_transactions(mirror_txns, nostro_txns)

            if mismatches:
                self.handle_mismatches(mismatches)

            self.update_sync_status()

            logger.info(
                f"Reconciliation complete: {matched} matched, {len(mismatches)} mismatches"
            )
            return True

        except Exception as e:
            logger.exception(f"Reconciliation failed: {e}")
            return False
        finally:
            if self.db_conn:
                self.db_conn.close()


if __name__ == "__main__":
    run_once = os.getenv("RUN_ONCE", "").strip().lower() in ("1", "true", "yes")
    interval_seconds = int(os.getenv("RECONCILE_INTERVAL_SECONDS", "300"))

    while True:
        service = NostroReconciliationService()
        ok = service.run()
        if run_once:
            sys.exit(0 if ok else 1)
        if not ok:
            logger.warning("Reconciliation cycle failed; retrying after interval")
        logger.info("Sleeping %s seconds before next reconciliation cycle", interval_seconds)
        time.sleep(interval_seconds)
