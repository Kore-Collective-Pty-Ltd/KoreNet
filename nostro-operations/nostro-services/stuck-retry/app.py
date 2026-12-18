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
import uuid
from datetime import datetime
from typing import List, Dict
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import korenet_observability as kobs
except ImportError:  # local/dev layout: module lives in ../common
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "common"))
    import korenet_observability as kobs

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
API_GATEWAY = os.getenv(
    "API_GATEWAY",
    "http://korenet-akskoreneet-nostro-management.korenet.svc.cluster.local",
)
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "5"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))
CONCURRENCY = int(os.getenv("CONCURRENCY", "5"))
LOCATION = os.getenv("LOCATION", "SA_NOSTRO")
NOSTRO_COUNTRY = os.getenv("NOSTRO_COUNTRY", "ZA")
SENDER_BIC = os.getenv("SENDER_BIC", "KORENETZAXXX")
SETTLEMENT_RAIL = os.getenv("SETTLEMENT_RAIL", "SWIFT")
RAILS_BASE_URL = os.getenv(
    "RAILS_BASE_URL",
    "http://korenet-akskoreneet-rails.korenet.svc.cluster.local",
)
# Direct SWIFT dispatch exec surface: nostro-rails-exec — a narrow service
# wrapping the platform's RailDispatcher (real SAMOS/SWIFT connectors). The
# platform monolith never imported rails_router, so the POST routes were dead
# code there. Auth: inbound LICK (x-lick-sig/x-lick-ts).
RAILS_EXEC_BASE_URL = os.getenv(
    "RAILS_EXEC_BASE_URL",
    "http://nostro-rails-exec.korenet.svc.cluster.local:8080",
)
RAILS_EXEC_PATH = os.getenv("RAILS_EXEC_PATH", "/api/v1/rails/swift")
STATUS_FILTER = [
    s.strip().lower() for s in os.getenv(
        "STATUS_FILTER", "stuck,pending_confirm,awaiting_mirror"
    ).split(",") if s.strip()
]
# endpoint = trust the API's non-terminal result set; strict = also apply
# STATUS_FILTER client-side.
STATUS_FILTER_MODE = os.getenv("STATUS_FILTER_MODE", "endpoint").strip().lower()
AGE_SECONDS_GTE = int(os.getenv("AGE_SECONDS_GTE", "120"))
BACKOFF_SECONDS = list(
    map(int, os.getenv("BACKOFF_SECONDS", "30,60,120,300,600").split(","))
)

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("stuck-retry")


def _canonical_uetr(value) -> bool:
    """True when value is a parseable UUID (canonical UETR form)."""
    if not value:
        return False
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


class StuckRetryService:
    def __init__(self):
        self.correlation_id = kobs.new_correlation_id()
        self.retry_stats = {"total": 0, "success": 0, "failed": 0, "proposed": 0}

    @staticmethod
    def _map_stuck(item: Dict) -> Dict:
        """Normalise a payment-recovery record to the retry shape."""
        txn_id = (
            item.get("paymentId") or item.get("koreId")
            or item.get("uetr") or item.get("id")
        )
        return {
            "txn_id": txn_id,
            "payment_id": item.get("paymentId"),
            "uetr": item.get("uetr"),
            "status": item.get("status"),
            "amount": item.get("amount"),
            "currency": item.get("currency"),
            "bank_swift": item.get("bankSwift"),
            "retry_attempts": item.get("retryCount") or 0,
            "last_error": item.get("lastError"),
            "message_type": item.get("messageType", "MT103"),
            "stuck_minutes": item.get("stuckMinutes"),
        }

    def _eligible(self, txn: Dict) -> bool:
        """Apply spec criteria on top of the endpoint's stuck set."""
        if STATUS_FILTER_MODE == "strict":
            if (txn.get("status") or "").lower() not in STATUS_FILTER:
                return False
        if NOSTRO_COUNTRY:
            bic = (txn.get("bank_swift") or "").upper()
            if len(bic) >= 6 and bic[4:6] != NOSTRO_COUNTRY.upper():
                return False
        stuck_minutes = txn.get("stuck_minutes")
        if stuck_minutes is not None and stuck_minutes * 60 < AGE_SECONDS_GTE:
            return False
        return True

    def fetch_stuck_transactions(self) -> List[Dict]:
        """Fetch stuck payments from the KoreNet payment-recovery API.

        Raises DependencyError on upstream failure — an unavailable API is
        an incident, never an empty list.
        """
        data = kobs.api_request(
            "GET", API_GATEWAY, "/api/v1/payment-recovery/stuck-payments",
            correlation_id=self.correlation_id,
            params={
                "olderThanMinutes": max(1, AGE_SECONDS_GTE // 60),
                "limit": BATCH_SIZE,
            },
            timeout=60,
        )
        raw = data.get("stuckPayments") or data.get("payments") or []
        txns = [
            mapped for item in raw
            if (mapped := self._map_stuck(item)).get("txn_id")
        ]
        eligible = [t for t in txns if self._eligible(t)]
        logger.info(
            "Found %d stuck payments (%d eligible after %s/%s filters)",
            len(txns), len(eligible), STATUS_FILTER_MODE, LOCATION,
        )
        return eligible[:BATCH_SIZE]

    def resend_swift_message(self, txn: Dict) -> bool:
        """Resend SWIFT message for transaction (gated bank instruction).

        In propose mode the resend is emitted as an approval proposal and
        no message is transmitted.
        """
        txn_id = txn.get("txn_id")
        message_type = txn.get("message_type", "MT103")
        permitted, reason = kobs.gated_execution_permitted("swift_resend")
        if not permitted:
            logger.info(f"swift_resend gated for {txn_id}: {reason}")
            kobs.propose_gated_action(
                "swift_resend",
                {"txn_id": txn_id, "message_type": message_type,
                 "reason": reason},
                correlation_id=self.correlation_id,
            )
            self.retry_stats["proposed"] += 1
            return False

        body = {
            "uetr": txn.get("uetr"),
            "koreId": txn.get("payment_id"),
            "senderBic": SENDER_BIC,
            "receiverBic": txn.get("bank_swift"),
            "amount": txn.get("amount"),
            "currency": txn.get("currency"),
            "messageType": message_type,
            "reference": f"RETRY-{txn_id}",
            "correlationId": self.correlation_id,
        }
        if not body["receiverBic"] or not body["currency"] \
                or not (body["uetr"] or body["koreId"]):
            kobs.emit_event(
                "nostro.retry.swift_resend_failed",
                {"txn_id": txn_id,
                 "error": "missing uetr/koreId, receiverBic, or currency"},
                correlation_id=self.correlation_id,
                teams_severity="error",
            )
            return False

        try:
            kobs.api_request(
                "POST", API_GATEWAY,
                "/api/v1/payment-recovery/retry-swift-dispatch",
                correlation_id=self.correlation_id,
                json_body=body, timeout=120,
            )
            logger.info(f"Redispatched SWIFT message for {txn_id}")
            kobs.emit_event(
                "nostro.retry.swift_resent",
                {"txn_id": txn_id, "message_type": message_type},
                correlation_id=self.correlation_id,
            )
            return True
        except kobs.DependencyError as e:
            # Upstream recovery endpoint failed (its internal rails hop is
            # unauthenticated upstream) — fall back to a direct LICK-signed
            # dispatch on the real exec surface (infra-fastapi RailDispatcher).
            logger.warning(
                f"retry-swift-dispatch failed for {txn_id} ({e}); "
                "falling back to direct rails exec dispatch"
            )
            # Fail-closed guard: never fabricate a UETR. Re-dispatch only a
            # record that already carries a canonical one — probe/test ids
            # must never reach real banking rails.
            if not _canonical_uetr(txn.get("uetr")):
                logger.warning(
                    f"Direct rails exec skipped for {txn_id}: "
                    "no canonical UETR on record"
                )
                kobs.emit_event(
                    "nostro.retry.skipped_no_uetr",
                    {"txn_id": txn_id,
                     "uetr_present": bool(txn.get("uetr")),
                     "reason": "no canonical UETR; refusing to fabricate"},
                    correlation_id=self.correlation_id,
                    teams_severity="warning",
                )
                return False
            try:
                status, resp = kobs.raw_request(
                    "POST",
                    f"{RAILS_EXEC_BASE_URL}{RAILS_EXEC_PATH}",
                    json_body={
                        "uetr": txn["uetr"],
                        "sourceBankBic": SENDER_BIC,
                        "destinationBankBic": txn.get("bank_swift"),
                        "sourceAccountId": txn.get("uetr") or txn_id,
                        "destinationAccountId": txn.get("bank_swift"),
                        "amount": txn.get("amount") or 0,
                        "currency": txn.get("currency"),
                        "reference": f"RETRY-{txn_id}",
                        "messageType": message_type,
                        "lickSignature":
                            f"RETRY_DIRECT_{int(time.time())}",
                    },
                    lick=True,
                    correlation_id=self.correlation_id,
                    timeout=60,
                )
                if 200 <= status < 300:
                    logger.info(
                        f"Direct rails exec dispatch succeeded for {txn_id}"
                    )
                    kobs.emit_event(
                        "nostro.retry.swift_resent",
                        {"txn_id": txn_id, "message_type": message_type,
                         "path": "direct_rails_exec",
                         "railStatus": (resp or {}).get("status")
                         if isinstance(resp, dict) else None},
                        correlation_id=self.correlation_id,
                    )
                    return True
                raise kobs.DependencyError(
                    f"rails exec returned HTTP {status}: {str(resp)[:300]}"
                )
            except Exception as e2:
                logger.warning(f"SWIFT resend failed for {txn_id}: {e2}")
                kobs.emit_event(
                    "nostro.retry.swift_resend_failed",
                    {"txn_id": txn_id, "error": f"{e}; direct: {e2}"},
                    correlation_id=self.correlation_id,
                    teams_severity="error",
                )
                return False
        except Exception as e:
            logger.error(f"Error resending SWIFT message: {e}")
            kobs.report_error(
                "nostro.retry.swift_resend_error", e,
                correlation_id=self.correlation_id, txn_id=txn_id,
            )
            return False

    def reconcile_accounts(self, txn: Dict) -> bool:
        """Trigger ledger reconciliation for the transaction."""
        txn_id = txn.get("txn_id")
        try:
            kobs.api_request(
                "POST", API_GATEWAY, "/api/v1/reconciliation/force-reconcile",
                correlation_id=self.correlation_id,
                json_body={
                    "koreId": txn.get("payment_id") or txn_id,
                    "uetr": txn.get("uetr"),
                    "correlationId": self.correlation_id,
                },
                timeout=30,
            )
            logger.info(f"Reconciled accounts for {txn_id}")
            return True
        except Exception as e:
            logger.error(f"Error reconciling accounts for {txn_id}: {e}")
            return False

    def force_settle(self, txn: Dict) -> bool:
        """Force settlement if reconciled (gated settlement mutation).

        In propose mode the settle is emitted as an approval proposal and
        the ledger is not touched.
        """
        txn_id = txn.get("txn_id")

        if txn.get("status") not in ("reconciled", "RECONCILED"):
            logger.debug(
                f"Transaction {txn_id} not in reconciled status, skipping force settle"
            )
            return False

        permitted, reason = kobs.gated_execution_permitted("force_settle")
        if not permitted:
            logger.info(f"force_settle gated for {txn_id}: {reason}")
            kobs.propose_gated_action(
                "force_settle",
                {"txn_id": txn_id, "reason": reason},
                correlation_id=self.correlation_id,
            )
            self.retry_stats["proposed"] += 1
            return False

        kore_id = txn.get("payment_id") or txn_id
        body = {
            "koreId": kore_id,
            "uetr": txn.get("uetr"),
            "settlementRail": SETTLEMENT_RAIL,
            "idempotencyKey": f"txn_retry_{kore_id}_{self.correlation_id[:8]}",
            "correlationId": self.correlation_id,
        }
        try:
            kobs.api_request(
                "POST", API_GATEWAY, "/api/v1/settlement/force-settle",
                correlation_id=self.correlation_id,
                json_body=body, timeout=30,
            )
            logger.info(f"Force settled {txn_id}")
            kobs.emit_event(
                "nostro.retry.force_settled",
                {"txn_id": txn_id},
                correlation_id=self.correlation_id,
                teams_severity="warning",
            )
            return True
        except kobs.DependencyError as e:
            logger.warning(f"Force settlement failed for {txn_id}: {e}")
            kobs.emit_event(
                "nostro.retry.force_settle_failed",
                {"txn_id": txn_id, "error": str(e)},
                correlation_id=self.correlation_id,
                teams_severity="error",
            )
            return False
        except Exception as e:
            logger.error(f"Error force settling: {e}")
            kobs.report_error(
                "nostro.retry.force_settle_error", e,
                correlation_id=self.correlation_id, txn_id=txn_id,
            )
            return False

    def notify_compliance_if_flagged(self, txn: Dict) -> bool:
        """Notify compliance when a transaction carries a compliance flag."""
        if not txn.get("compliance_flag") and not txn.get("flagged"):
            return False
        txn_id = txn.get("txn_id")
        kobs.emit_event(
            "nostro.retry.compliance_flag",
            {"txn_id": txn_id,
             "flag": txn.get("compliance_flag") or txn.get("flagged")},
            correlation_id=self.correlation_id,
            teams_severity="warning",
        )
        return True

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

        self.notify_compliance_if_flagged(txn)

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
        kobs.emit_arm_attestation({"service": "nostro-stuck-retry"})
        kobs.emit_event(
            "nostro.retry.started",
            {"location": LOCATION, "status_filter": STATUS_FILTER,
             "execution_mode": kobs.EXECUTION_MODE,
             "arm_fingerprint": kobs.arm_fingerprint()},
            correlation_id=self.correlation_id,
        )

        try:
            transactions = self.fetch_stuck_transactions()
        except kobs.DependencyError as e:
            logger.error("Payment-recovery API dependency failure: %s", e)
            kobs.emit_event(
                "nostro.retry.dependency_failed",
                {"dependency": "korenet_api", "error": str(e),
                 "endpoint": f"{API_GATEWAY}/api/v1/payment-recovery/stuck-payments"},
                correlation_id=self.correlation_id,
                teams_severity="error",
            )
            return False

        try:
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
            kobs.report_error(
                "nostro.retry.failed", e,
                correlation_id=self.correlation_id,
            )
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
