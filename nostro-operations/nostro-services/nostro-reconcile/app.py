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
from datetime import datetime, timedelta
from typing import Dict, List, Optional

try:
    import korenet_observability as kobs
except ImportError:  # local/dev layout: module lives in ../common
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "common"))
    import korenet_observability as kobs

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
REGION = os.getenv("REGION", "ZA")
RECON_DB_URI = os.getenv("RECON_DB_URI")
TOLERANCE_AMOUNT = float(os.getenv("TOLERANCE_AMOUNT", "0.01"))
RECONCILE_MODE = os.getenv("RECONCILE_MODE", "two_way")
NOSTRO_API_URL = os.getenv(
    "NOSTRO_API_URL",
    "http://korenet-akskoreneet-nostro-management.korenet.svc.cluster.local",
)
NOSTRO_VIEW_PATH = os.getenv(
    "NOSTRO_VIEW_PATH", "/api/v1/nostro-recon-settlement/unified-view"
)
NOSTRO_POSITIONS_PATH = os.getenv(
    "NOSTRO_POSITIONS_PATH", "/api/v1/nostro/positions"
)
# positions = aggregate per-currency drift check (fast, always available)
# unified   = txn-level unified view (requires the upstream endpoint to
#             respond within NOSTRO_VIEW_TIMEOUT)
NOSTRO_FETCH_MODE = os.getenv("NOSTRO_FETCH_MODE", "positions").strip().lower()
NOSTRO_VIEW_LIMIT = int(os.getenv("NOSTRO_VIEW_LIMIT", "200"))
NOSTRO_VIEW_TIMEOUT = int(os.getenv("NOSTRO_VIEW_TIMEOUT", "240"))

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("nostro-reconcile")


class NostroReconciliationService:
    def __init__(self):
        self.db_conn = None
        self.correlation_id = kobs.new_correlation_id()

    @staticmethod
    def _connect_dsn(uri: str):
        """Connect accepting either a libpq URI or an ADO.NET-style string.

        Key Vault values such as FabricDb-ConnectionString arrive as
        'Server=h;Port=5432;Database=d;User Id=u;Password=p' which psycopg2
        cannot parse directly.
        """
        if "://" in uri:
            return psycopg2.connect(uri)
        parts = dict(
            p.strip().split("=", 1) for p in uri.split(";") if "=" in p
        )
        key = {k.lower().replace(" ", ""): v for k, v in parts.items()}
        return psycopg2.connect(
            host=key.get("server") or key.get("host") or key.get("datasource"),
            port=int(key.get("port", "5432")),
            dbname=key.get("database") or key.get("db"),
            user=key.get("userid") or key.get("uid") or key.get("username") or key.get("user"),
            password=key.get("password") or key.get("pwd"),
            sslmode=key.get("sslmode", "require").lower(),
        )

    def connect_db(self):
        """Connect to reconciliation database"""
        try:
            self.db_conn = self._connect_dsn(RECON_DB_URI)
            logger.info("Connected to reconciliation database")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            kobs.report_error(
                "nostro.reconcile.db_connect_failed", e,
                correlation_id=self.correlation_id,
            )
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

    @staticmethod
    def _extract_items(data) -> List[Dict]:
        """Locate the record list in a unified-view response."""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in (
                "items", "payments", "records", "transactions", "results",
                "data",
            ):
                value = data.get(key)
                if isinstance(value, list):
                    return value
                if isinstance(value, dict):
                    nested = NostroReconciliationService._extract_items(value)
                    if nested:
                        return nested
        return []

    @staticmethod
    def _map_nostro_item(item: Dict) -> Optional[Dict]:
        """Map a unified-view record to the reconciler's txn shape."""
        txn_id = (
            item.get("koreId") or item.get("kore_id")
            or item.get("paymentId") or item.get("payment_id")
            or item.get("uetr") or item.get("id")
        )
        if not txn_id:
            return None
        return {
            "txn_id": txn_id,
            "amount": item.get("amount") or item.get("paymentAmount") or 0,
            "currency": item.get("currency"),
            "status": (
                item.get("settlementStatus") or item.get("status")
                or item.get("nostroReconStatus")
            ),
            "nostro_ref": item.get("uetr") or item.get("nostroRef"),
            "mirror_ref": item.get("paymentId"),
        }

    def fetch_nostro_ledger_transactions(self, since: datetime) -> List[Dict]:
        """Fetch the unified payment/nostro view from the KoreNet API.

        Raises DependencyError on any upstream failure — a missing nostro
        source is a dependency failure, never an empty result set.
        """
        data = kobs.api_request(
            "GET", NOSTRO_API_URL, NOSTRO_VIEW_PATH,
            correlation_id=self.correlation_id,
            params={"fromDate": since.isoformat(), "limit": NOSTRO_VIEW_LIMIT},
            timeout=NOSTRO_VIEW_TIMEOUT,
        )
        items = self._extract_items(data)
        txns = [
            mapped for item in items
            if (mapped := self._map_nostro_item(item)) is not None
        ]
        logger.info(
            "Fetched %d unified-view records (%d usable) from nostro API",
            len(items), len(txns),
        )
        return txns

    def fetch_nostro_positions(self) -> Dict[str, Dict]:
        """Fetch aggregated nostro positions from the KoreNet API.

        Returns {currency: {balance, accounts, banks}}. Raises
        DependencyError on upstream failure.
        """
        data = kobs.api_request(
            "GET", NOSTRO_API_URL, NOSTRO_POSITIONS_PATH,
            correlation_id=self.correlation_id,
            timeout=60,
        )
        positions = (data.get("data") or {}).get("positions") \
            or data.get("positions") or []
        by_currency: Dict[str, Dict] = {}
        for p in positions:
            ccy = (p.get("currency") or "").upper()
            if not ccy:
                continue
            slot = by_currency.setdefault(
                ccy, {"balance": 0.0, "accounts": 0, "banks": []}
            )
            slot["balance"] += float(p.get("balance") or 0)
            slot["accounts"] += int(p.get("accounts") or 0)
            if p.get("bank"):
                slot["banks"].append(p["bank"])
        logger.info(
            "Fetched nostro positions for %d currencies", len(by_currency)
        )
        return by_currency

    def fetch_mirror_positions(self) -> Dict[str, float]:
        """Aggregate mirror-ledger amounts per currency."""
        with self.db_conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT currency, COALESCE(SUM(amount), 0), COUNT(*)
                FROM nostro_ledger
                WHERE region = %s
                GROUP BY currency
                """,
                (REGION,),
            )
            return {row[0]: float(row[1]) for row in cursor.fetchall()}

    def reconcile_positions(self, nostro_positions: Dict[str, Dict],
                            mirror_positions: Dict[str, float]):
        """Aggregate drift check: API nostro balance vs mirror ledger sum."""
        mismatches = []
        currencies = set(nostro_positions) | set(mirror_positions)
        for ccy in sorted(currencies):
            nostro = nostro_positions.get(ccy, {}).get("balance", 0.0)
            mirror = mirror_positions.get(ccy, 0.0)
            diff = abs(nostro - mirror)
            if diff > TOLERANCE_AMOUNT:
                # coverage_gap: mirror has no entries at all for this
                # currency — ingestion gap, warning-level. position_drift:
                # both sides have data but disagree — critical.
                mtype = ("coverage_gap" if abs(mirror) <= TOLERANCE_AMOUNT
                         else "position_drift")
                mismatches.append({
                    "txn_id": f"position:{ccy}",
                    "type": mtype,
                    "currency": ccy,
                    "nostro_balance": nostro,
                    "mirror_balance": mirror,
                    "difference": diff,
                    "nostro_accounts":
                        nostro_positions.get(ccy, {}).get("accounts", 0),
                })
        logger.info(
            "Position reconciliation: %d currencies, %d drifts",
            len(currencies), len(mismatches),
        )
        return mismatches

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
                mismatch["correlationId"] = self.correlation_id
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
                if mismatch.get("type") == "coverage_gap":
                    # EventBus only — consolidated Teams summary is emitted
                    # once per cycle in run().
                    kobs.emit_event(
                        "nostro.reconcile.coverage_gap",
                        mismatch,
                        correlation_id=self.correlation_id,
                    )
                else:
                    kobs.emit_event(
                        "nostro.reconcile.mismatch",
                        mismatch,
                        correlation_id=self.correlation_id,
                    )
                    if mismatch.get("difference", 0) > 100:
                        self.send_alert(mismatch)
            except Exception as e:
                logger.error(f"Failed to handle mismatch {mismatch['txn_id']}: {e}")
                kobs.report_error(
                    "nostro.reconcile.mismatch_handle_failed", e,
                    correlation_id=self.correlation_id,
                    txn_id=mismatch.get("txn_id"),
                )

    def send_alert(self, mismatch: Dict):
        """Send alert for critical mismatches"""
        logger.critical(f"CRITICAL MISMATCH: {json.dumps(mismatch, indent=2)}")
        kobs.emit_event(
            "nostro.reconcile.critical_mismatch",
            mismatch,
            correlation_id=self.correlation_id,
            teams_severity="critical",
        )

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
        kobs.emit_arm_attestation({"service": "nostro-reconcile"})
        kobs.emit_event(
            "nostro.reconcile.started",
            {"region": REGION, "mode": RECONCILE_MODE,
             "arm_fingerprint": kobs.arm_fingerprint()},
            correlation_id=self.correlation_id,
        )

        if not self.connect_db():
            logger.error("Cannot proceed without database connection")
            return False

        try:
            last_sync = self.get_last_sync_time()
            logger.info(f"Last sync: {last_sync}")

            if NOSTRO_FETCH_MODE == "positions":
                try:
                    nostro_positions = self.fetch_nostro_positions()
                except kobs.DependencyError as e:
                    logger.error("Nostro API dependency failure: %s", e)
                    kobs.emit_event(
                        "nostro.reconcile.dependency_failed",
                        {"dependency": "nostro_api", "error": str(e),
                         "endpoint":
                             f"{NOSTRO_API_URL}{NOSTRO_POSITIONS_PATH}"},
                        correlation_id=self.correlation_id,
                        teams_severity="error",
                    )
                    return False
                mirror_positions = self.fetch_mirror_positions()
                mismatches = self.reconcile_positions(
                    nostro_positions, mirror_positions
                )
                matched = len(nostro_positions)
            else:
                mirror_txns = self.fetch_mirror_ledger_transactions(last_sync)
                try:
                    nostro_txns = self.fetch_nostro_ledger_transactions(
                        last_sync
                    )
                except kobs.DependencyError as e:
                    logger.error("Nostro API dependency failure: %s", e)
                    kobs.emit_event(
                        "nostro.reconcile.dependency_failed",
                        {"dependency": "nostro_api", "error": str(e),
                         "endpoint":
                             f"{NOSTRO_API_URL}{NOSTRO_VIEW_PATH}"},
                        correlation_id=self.correlation_id,
                        teams_severity="error",
                    )
                    return False
                matched, mismatches = self.reconcile_transactions(
                    mirror_txns, nostro_txns
                )

            if mismatches:
                self.handle_mismatches(mismatches)
                gaps = [m for m in mismatches
                        if m.get("type") == "coverage_gap"]
                if gaps:
                    kobs.emit_event(
                        "nostro.reconcile.coverage_summary",
                        {"uncovered_currencies":
                            sorted(g["currency"] for g in gaps),
                         "gap_count": len(gaps)},
                        correlation_id=self.correlation_id,
                        teams_severity="warning",
                    )

            self.update_sync_status()

            logger.info(
                f"Reconciliation complete: {matched} matched, {len(mismatches)} mismatches"
            )
            kobs.emit_event(
                "nostro.reconcile.completed",
                {"region": REGION, "matched": matched,
                 "mismatches": len(mismatches)},
                correlation_id=self.correlation_id,
            )
            return True

        except Exception as e:
            logger.exception(f"Reconciliation failed: {e}")
            kobs.report_error(
                "nostro.reconcile.failed", e,
                correlation_id=self.correlation_id, region=REGION,
            )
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
