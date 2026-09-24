"""
Balance Management Service
Handles multi-provider balance updates
"""

import logging

from models.reconciliation_models import Balance, Session

logger = logging.getLogger(__name__)


def update_balance(
    session: Session,
    provider: str,
    account_number: str,
    amount: float,
    currency: str = "ZAR",
):
    """
    Update balance for a provider account
    Creates new balance record if it doesn't exist
    """
    balance = (
        session.query(Balance)
        .filter_by(provider=provider, account_number=account_number, currency=currency)
        .first()
    )

    if not balance:
        balance = Balance(
            provider=provider,
            account_number=account_number,
            available_balance=0.0,
            currency=currency,
        )
        session.add(balance)

    balance.available_balance += float(amount)
    session.commit()

    logger.info(
        f"[{provider}] Updated balance for {account_number}: {balance.available_balance} {currency}"
    )

    return balance.available_balance


def get_balance(provider: str, account_number: str, currency: str = "ZAR"):
    """Get current balance for a provider account"""
    session = Session()
    try:
        balance = (
            session.query(Balance)
            .filter_by(
                provider=provider, account_number=account_number, currency=currency
            )
            .first()
        )

        if balance:
            return balance.available_balance
        return 0.0
    finally:
        session.close()
