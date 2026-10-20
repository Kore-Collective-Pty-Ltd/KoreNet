"""Enhancement #2 — Segregated Payment Domain Model.

Defines the six operational domains of the KoreNet target treasury topology and
the *account registry* that binds concrete bank accounts to a single domain.
The domain of an account is immutable once registered — an account can never be
both Payroll and Settlement, which is what makes the ring-fence (#24) and purity
(#23) controls structurally enforceable rather than advisory.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Optional

from .errors import TreasuryClearingError


class AccountDomain(str, Enum):
    """The segregated operational domains. Order is significant for reporting."""

    TREASURY_CORE = "TREASURY_CORE"      # liquidity concentration & funding engine
    CLEARING = "CLEARING"                # mandatory control account (zero-daily)
    SWITCH_INFLOW = "SWITCH_INFLOW"      # card / EFT / wallet collection
    SETTLEMENT_OUT = "SETTLEMENT_OUT"    # merchant / partner / external payouts
    PAYROLL = "PAYROLL"                  # ring-fenced employee / payroll-tax flows
    CORPORATE_OPS = "CORPORATE_OPS"      # vendor / internal expense flows
    EXTERNAL = "EXTERNAL"                # counterparties outside the topology

    @property
    def is_internal(self) -> bool:
        return self is not AccountDomain.EXTERNAL

    @property
    def is_operational(self) -> bool:
        """Operational (transaction-noise) domains that must NOT touch core directly."""
        return self in (
            AccountDomain.SWITCH_INFLOW,
            AccountDomain.SETTLEMENT_OUT,
            AccountDomain.PAYROLL,
            AccountDomain.CORPORATE_OPS,
        )


class FlowType(str, Enum):
    """Business intent of a movement — drives the domain-separation matrix."""

    INBOUND = "INBOUND"        # external -> switch inflow (collections)
    OUTBOUND = "OUTBOUND"      # settlement out -> external (payouts)
    PAYROLL = "PAYROLL"        # payroll -> external (salaries / tax)
    PREFUND = "PREFUND"        # treasury core -> operational (funding)
    SWEEP = "SWEEP"            # operational -> treasury core (EOD concentration)


@dataclass(frozen=True)
class DomainAccount:
    """A concrete account pinned to exactly one operational domain."""

    account_id: str
    domain: AccountDomain
    currency: str
    display_name: str = ""
    bank_bic: str = ""
    account_number: str = ""
    sweep_target: bool = False  # true only for the treasury-core concentration acct

    def to_dict(self) -> dict:
        return {
            "account_id": self.account_id,
            "domain": self.domain.value,
            "currency": self.currency.upper(),
            "display_name": self.display_name,
            "bank_bic": self.bank_bic,
            "account_number": self.account_number,
            "sweep_target": self.sweep_target,
        }


class DomainRegistry:
    """Thread-safe registry mapping account ids -> domains.

    Enforces the invariants that make the topology safe:
      * an account id is unique and its domain is immutable;
      * there is at most one Treasury-Core sweep target per currency;
      * there is exactly one Clearing account per currency (mandatory hub).
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._accounts: Dict[str, DomainAccount] = {}

    # ── registration ────────────────────────────────────────────────────
    def register(self, account: DomainAccount) -> DomainAccount:
        with self._lock:
            existing = self._accounts.get(account.account_id)
            if existing is not None:
                if existing.domain != account.domain:
                    raise TreasuryClearingError(
                        f"account '{account.account_id}' already registered to "
                        f"{existing.domain.value}; domain is immutable",
                        code="DOMAIN_IMMUTABLE",
                        category="compliance",
                    )
                return existing
            if account.sweep_target and account.domain is AccountDomain.TREASURY_CORE:
                clash = self._sweep_target_for(account.currency)
                if clash is not None:
                    raise TreasuryClearingError(
                        f"sweep target for {account.currency} already set to "
                        f"'{clash.account_id}'",
                        code="DUPLICATE_SWEEP_TARGET",
                        category="compliance",
                    )
            self._accounts[account.account_id] = account
            return account

    def register_topology(self, accounts: Iterable[DomainAccount]) -> None:
        for acct in accounts:
            self.register(acct)

    # ── lookups ─────────────────────────────────────────────────────────
    def get(self, account_id: str) -> DomainAccount:
        with self._lock:
            acct = self._accounts.get(account_id)
        if acct is None:
            raise TreasuryClearingError(
                f"unknown account '{account_id}' — not in domain registry",
                code="ACCOUNT_NOT_REGISTERED",
                category="compliance",
            )
        return acct

    def domain_of(self, account_id: str) -> AccountDomain:
        return self.get(account_id).domain

    def try_get(self, account_id: str) -> Optional[DomainAccount]:
        with self._lock:
            return self._accounts.get(account_id)

    def accounts_in(self, domain: AccountDomain) -> List[DomainAccount]:
        with self._lock:
            return [a for a in self._accounts.values() if a.domain is domain]

    def clearing_account(self, currency: str) -> DomainAccount:
        currency = currency.upper()
        with self._lock:
            for a in self._accounts.values():
                if a.domain is AccountDomain.CLEARING and a.currency.upper() == currency:
                    return a
        raise TreasuryClearingError(
            f"no CLEARING account registered for {currency}; clearing is mandatory",
            code="NO_CLEARING_ACCOUNT",
            category="settlement",
        )

    def treasury_core_target(self, currency: str) -> DomainAccount:
        target = self._sweep_target_for(currency)
        if target is None:
            raise TreasuryClearingError(
                f"no Treasury-Core sweep target registered for {currency}",
                code="NO_TREASURY_TARGET",
                category="settlement",
            )
        return target

    def all(self) -> List[DomainAccount]:
        with self._lock:
            return list(self._accounts.values())

    # ── internals ───────────────────────────────────────────────────────
    def _sweep_target_for(self, currency: str) -> Optional[DomainAccount]:
        currency = currency.upper()
        for a in self._accounts.values():
            if (
                a.domain is AccountDomain.TREASURY_CORE
                and a.sweep_target
                and a.currency.upper() == currency
            ):
                return a
        return None
