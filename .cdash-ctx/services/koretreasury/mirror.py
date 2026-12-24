"""Read-only Treasury OS snapshot projection from event-sourced aggregates."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Iterable, List

from domain import (
    AccountState,
    CashAccount,
    LiquidityProfile,
    SweepInstruction,
    SweepState,
    TreasuryError,
)
from money import Money

_ACCOUNT_TYPES = {
    "nostro": "NOSTRO",
    "vostro": "VOSTRO",
    "reserve": "RESERVE",
    "operating": "OPERATIONAL",
    "operational": "OPERATIONAL",
}


def _fx_rates() -> List[Dict[str, str]]:
    raw = os.getenv("KORETREASURY_FX_RATES_JSON", "").strip()
    if not raw:
        return []
    try:
        values = json.loads(raw)
        if not isinstance(values, list):
            raise ValueError("FX rates must be a JSON list")
        rates: List[Dict[str, str]] = []
        for value in values:
            pair = str(value["pair"]).upper()
            rate = Decimal(str(value["rate"]))
            if len(pair.split("/")) != 2 or rate <= 0:
                raise ValueError("FX rate requires BASE/QUOTE pair and positive rate")
            rates.append({"pair": pair, "rate": str(rate)})
        return rates
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise TreasuryError("KORETREASURY_FX_RATES_JSON is invalid") from exc


def build_treasury_snapshot(
    accounts: Iterable[CashAccount],
    profiles: Iterable[LiquidityProfile],
    sweeps: Iterable[SweepInstruction],
    correlation_id: str,
) -> Dict[str, Any]:
    """Project verified balances and pending obligations without mutating state."""
    account_list = list(accounts)
    account_by_id = {account.aggregate_id: account for account in account_list}
    projected_accounts: List[Dict[str, Any]] = []

    for account in account_list:
        if account.state == AccountState.CLOSED or account.balance is None:
            continue
        available = (
            account.balance.to_string()
            if account.state == AccountState.OPEN
            else Money.zero(account.currency).to_string()
        )
        projected_accounts.append(
            {
                "id": account.aggregate_id,
                "type": _ACCOUNT_TYPES.get(account.account_type.lower(), "UNKNOWN"),
                "currency": account.currency,
                "balance": account.balance.to_string(),
                "available": available,
                "creditLine": "0",
                "institutionBic": None,
                "isHqla": account.account_type.lower() == "reserve",
            }
        )

    obligations: List[Dict[str, Any]] = []
    for sweep in sweeps:
        if sweep.state not in {SweepState.APPROVED, SweepState.SETTLEMENT_PROPOSED}:
            continue
        if sweep.amount is None:
            raise TreasuryError(f"sweep {sweep.aggregate_id} has no amount")
        obligations.append(
            {
                "id": f"{sweep.aggregate_id}:outflow",
                "currency": sweep.amount.currency,
                "amount": sweep.amount.to_string(),
                "direction": "OUTFLOW",
                "dueInHours": 0,
                "counterparty": None,
            }
        )
        destination = account_by_id.get(sweep.to_account)
        if destination is not None and destination.currency == sweep.amount.currency:
            obligations.append(
                {
                    "id": f"{sweep.aggregate_id}:inflow",
                    "currency": sweep.amount.currency,
                    "amount": sweep.amount.to_string(),
                    "direction": "INFLOW",
                    "dueInHours": 0,
                    "counterparty": None,
                }
            )

    target_by_currency: Dict[str, Decimal] = {}
    for profile in profiles:
        if profile.target_buffer is None:
            continue
        current = target_by_currency.get(profile.currency, Decimal(0))
        target_by_currency[profile.currency] = max(
            current, profile.target_buffer.amount
        )
    for currency, target in target_by_currency.items():
        obligations.append(
            {
                "id": f"liquidity-buffer:{currency}",
                "currency": currency,
                "amount": str(target),
                "direction": "OUTFLOW",
                "dueInHours": 0,
                "counterparty": None,
            }
        )

    return {
        "baseCurrency": os.getenv("KORETREASURY_BASE_CURRENCY", "USD").upper(),
        "capturedAt": datetime.now(timezone.utc).isoformat(),
        "accounts": projected_accounts,
        "obligations": obligations,
        "fxRates": _fx_rates(),
        "correlationId": correlation_id,
        "source": "koretreasury-event-store",
        "executionMode": "read-only",
    }
