"""
Universal Payment Reconciliation Service
Implements exact/partial/overpayment matching logic for all banks
Processes settlements from PACS webhook endpoint
"""

import logging
from decimal import Decimal
from typing import Dict, List, Optional

from config.bank_config import get_all_banks
from models.reconciliation_models import (
    Balance,
    LedgerEntry,
    LedgerStatus,
    ReconciliationLog,
    Session,
    Settlement,
)
from services.balance_service import update_balance

logger = logging.getLogger(__name__)


def attempt_match(session: Session, settlement: Settlement) -> bool:
    """
    Attempt to match settlement with pending ledger entries
    Supports: exact match, partial payment, overpayment
    """
    if settlement.matched:
        logger.debug(f"Settlement {settlement.provider_transaction_id} already matched")
        return True

    candidates = (
        session.query(LedgerEntry)
        .filter(
            LedgerEntry.account_number == settlement.account_number,
            LedgerEntry.provider == settlement.provider,
            LedgerEntry.currency == settlement.currency,
            LedgerEntry.status.in_([LedgerStatus.PENDING, LedgerStatus.PARTIAL]),
        )
        .order_by(LedgerEntry.created_at)
        .all()
    )

    if not candidates:
        logger.warning(
            f"No matching ledger entries for settlement {settlement.provider_transaction_id} "
            f"from {settlement.provider} (account: {settlement.account_number})"
        )
        settlement.matched = False
        session.add(settlement)
        session.commit()
        return False

    for ledger in candidates:
        remaining = Decimal(str(ledger.amount)) - Decimal(
            str(ledger.settled_amount or 0)
        )
        received = Decimal(str(settlement.amount))

        if received <= 0:
            continue

        if received == remaining:
            ledger.settled_amount = float(
                Decimal(str(ledger.settled_amount or 0)) + received
            )
            ledger.status = LedgerStatus.SETTLED
            settlement.ledger_entry_id = ledger.id
            settlement.matched = True

            logger.info(
                f"[{settlement.provider}] Exact match: Settlement {settlement.provider_transaction_id} "
                f"-> Ledger {ledger.id} ({received} {settlement.currency})"
            )

        elif received < remaining:
            ledger.settled_amount = float(
                Decimal(str(ledger.settled_amount or 0)) + received
            )
            ledger.status = LedgerStatus.PARTIAL
            settlement.ledger_entry_id = ledger.id
            settlement.matched = True

            logger.info(
                f"[{settlement.provider}] Partial match: Settlement {settlement.provider_transaction_id} "
                f"-> Ledger {ledger.id} ({received}/{remaining} {settlement.currency})"
            )

        elif received > remaining:
            ledger.settled_amount = float(
                Decimal(str(ledger.settled_amount or 0)) + remaining
            )
            ledger.status = LedgerStatus.SETTLED
            settlement.ledger_entry_id = ledger.id
            settlement.matched = True

            logger.warning(
                f"[{settlement.provider}] Overpayment: Settlement {settlement.provider_transaction_id} "
                f"-> Ledger {ledger.id}, excess: {received - remaining} {settlement.currency}"
            )

        session.add(ledger)
        session.add(settlement)
        update_balance(
            session,
            settlement.provider,
            settlement.account_number,
            float(received),
            settlement.currency,
        )
        session.commit()

        return True

    settlement.matched = False
    session.add(settlement)
    session.commit()
    return False


def reconcile_provider(provider_name: str) -> Dict:
    """Run reconciliation for a specific provider"""
    session = Session()
    try:
        unmatched = (
            session.query(Settlement)
            .filter_by(provider=provider_name, matched=False)
            .all()
        )

        matched_count = 0
        for settlement in unmatched:
            if attempt_match(session, settlement):
                matched_count += 1

        log = ReconciliationLog(
            provider=provider_name,
            note=f"Reconciled {matched_count}/{len(unmatched)} settlements",
            success=True,
            settlements_processed=len(unmatched),
            ledgers_matched=matched_count,
        )
        session.add(log)
        session.commit()

        logger.info(
            f"[{provider_name}] Reconciliation complete: {matched_count}/{len(unmatched)} matched"
        )

        return {
            "provider": provider_name,
            "total_unmatched": len(unmatched),
            "matched": matched_count,
            "success": True,
        }
    except Exception as e:
        logger.exception(f"Reconciliation failed for {provider_name}")
        session.rollback()

        log = ReconciliationLog(
            provider=provider_name,
            note=f"Reconciliation failed: {str(e)}",
            success=False,
        )
        session.add(log)
        session.commit()

        return {"provider": provider_name, "success": False, "error": str(e)}
    finally:
        session.close()


def reconcile_all_providers() -> List[Dict]:
    """Run reconciliation for all supported providers"""
    results = []
    for provider in get_all_banks():
        result = reconcile_provider(provider)
        results.append(result)

    total_matched = sum(r.get("matched", 0) for r in results)
    total_processed = sum(r.get("total_unmatched", 0) for r in results)

    logger.info(
        f"Global reconciliation complete: {total_matched}/{total_processed} settlements matched across all providers"
    )

    return results
