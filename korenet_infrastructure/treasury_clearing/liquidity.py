"""Enhancement #4 — Intraday Liquidity Position Service.

Computes real-time liquidity positions from the treasury sub-ledger, aggregated
by account, domain, and currency, with corridor/rail tagging carried on the
movement flow metadata. Positions are derived (not stored) so they are always
consistent with the ledger — the single source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List

from .domains import AccountDomain, DomainRegistry
from .money import Money
from .store import LedgerStore


@dataclass
class LiquidityPosition:
    scope: str            # "ACCOUNT" | "DOMAIN" | "CURRENCY"
    key: str
    currency: str
    balance_minor: int
    account_count: int = 1

    def to_dict(self) -> dict:
        return {
            "scope": self.scope,
            "key": self.key,
            "currency": self.currency,
            "balance_minor": self.balance_minor,
            "balance_display": str(Money(self.balance_minor, self.currency).as_decimal()),
            "account_count": self.account_count,
        }


class IntradayLiquidityPositionService:
    def __init__(self, registry: DomainRegistry, ledger: LedgerStore) -> None:
        self._registry = registry
        self._ledger = ledger

    def by_account(self) -> List[LiquidityPosition]:
        positions: List[LiquidityPosition] = []
        for account_id, bal in self._ledger.all_balances().items():
            positions.append(
                LiquidityPosition(
                    scope="ACCOUNT",
                    key=account_id,
                    currency=bal.currency,
                    balance_minor=bal.minor,
                )
            )
        return sorted(positions, key=lambda p: (p.currency, p.key))

    def by_domain(self) -> List[LiquidityPosition]:
        agg: Dict[tuple, LiquidityPosition] = {}
        for account_id, bal in self._ledger.all_balances().items():
            acct = self._registry.try_get(account_id)
            domain = acct.domain.value if acct else AccountDomain.EXTERNAL.value
            key = (domain, bal.currency)
            if key not in agg:
                agg[key] = LiquidityPosition(
                    scope="DOMAIN",
                    key=domain,
                    currency=bal.currency,
                    balance_minor=0,
                    account_count=0,
                )
            agg[key].balance_minor += bal.minor
            agg[key].account_count += 1
        return sorted(agg.values(), key=lambda p: (p.currency, p.key))

    def by_currency(self) -> List[LiquidityPosition]:
        agg: Dict[str, LiquidityPosition] = {}
        for _account_id, bal in self._ledger.all_balances().items():
            if bal.currency not in agg:
                agg[bal.currency] = LiquidityPosition(
                    scope="CURRENCY",
                    key=bal.currency,
                    currency=bal.currency,
                    balance_minor=0,
                    account_count=0,
                )
            agg[bal.currency].balance_minor += bal.minor
            agg[bal.currency].account_count += 1
        return sorted(agg.values(), key=lambda p: p.currency)

    def snapshot(self) -> dict:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "by_account": [p.to_dict() for p in self.by_account()],
            "by_domain": [p.to_dict() for p in self.by_domain()],
            "by_currency": [p.to_dict() for p in self.by_currency()],
        }

    def treasury_core_concentration_ratio(self, currency: str) -> float:
        """Fraction of internal liquidity sitting in Treasury Core (KPI #29)."""
        currency = currency.upper()
        core = 0
        internal_total = 0
        for account_id, bal in self._ledger.all_balances().items():
            if bal.currency != currency:
                continue
            acct = self._registry.try_get(account_id)
            if acct is None or not acct.domain.is_internal:
                continue
            internal_total += bal.minor
            if acct.domain is AccountDomain.TREASURY_CORE:
                core += bal.minor
        if internal_total <= 0:
            return 0.0
        return round(core / internal_total, 6)
