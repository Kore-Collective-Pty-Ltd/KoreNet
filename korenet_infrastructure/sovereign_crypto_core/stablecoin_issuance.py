"""Enhancement #20 — Stablecoin issuance v2.

Reserve-backed issuance / redemption with a fail-closed reserve-ratio invariant,
compliance freeze/seize, and a circuit breaker. Amounts are integer minor units
(e.g. cents); reserve ratios are expressed in basis points (10000 bps = 100%).

Fail-closed invariants:
* issuance that would drop the reserve ratio below the policy minimum is refused;
* issuance / redemption on a frozen account is refused;
* any operation while the circuit breaker is tripped is refused;
* redemption exceeding an account's balance, or reserves, is refused.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, Optional

from .errors import SovereignCoreError

FULL_RESERVE_BPS = 10_000


class StablecoinError(SovereignCoreError):
    code = "STABLECOIN_ISSUANCE_ERROR"
    category = "compliance"


@dataclass(frozen=True)
class ReservePolicy:
    symbol: str
    min_reserve_ratio_bps: int

    def __post_init__(self) -> None:
        if not self.symbol:
            raise StablecoinError("symbol is required")
        if not 0 < self.min_reserve_ratio_bps <= FULL_RESERVE_BPS:
            raise StablecoinError(
                "min_reserve_ratio_bps must be in (0, 10000]"
            )


@dataclass(frozen=True)
class IssuanceReceipt:
    account: str
    amount_minor: int
    total_supply_minor: int
    total_reserves_minor: int
    reserve_ratio_bps: int


class StablecoinIssuer:
    def __init__(self, policy: ReservePolicy) -> None:
        self._policy = policy
        self._lock = threading.RLock()
        self._supply = 0
        self._reserves = 0
        self._balances: Dict[str, int] = {}
        self._frozen: set[str] = set()
        self._breaker_reason: Optional[str] = None

    # ----- state -----------------------------------------------------------
    @property
    def total_supply_minor(self) -> int:
        with self._lock:
            return self._supply

    @property
    def total_reserves_minor(self) -> int:
        with self._lock:
            return self._reserves

    def balance_of(self, account: str) -> int:
        with self._lock:
            return self._balances.get(account, 0)

    def reserve_ratio_bps(self) -> int:
        with self._lock:
            return self._ratio(self._reserves, self._supply)

    @staticmethod
    def _ratio(reserves: int, supply: int) -> int:
        if supply <= 0:
            return FULL_RESERVE_BPS  # nothing outstanding == fully backed
        return (reserves * FULL_RESERVE_BPS) // supply

    # ----- circuit breaker -------------------------------------------------
    @property
    def breaker_tripped(self) -> bool:
        with self._lock:
            return self._breaker_reason is not None

    def trip_breaker(self, reason: str) -> None:
        with self._lock:
            self._breaker_reason = reason or "unspecified"

    def reset_breaker(self) -> None:
        with self._lock:
            self._breaker_reason = None

    # ----- compliance ------------------------------------------------------
    def freeze(self, account: str) -> None:
        with self._lock:
            self._frozen.add(account)

    def unfreeze(self, account: str) -> None:
        with self._lock:
            self._frozen.discard(account)

    def is_frozen(self, account: str) -> bool:
        with self._lock:
            return account in self._frozen

    def seize(self, account: str, amount_minor: int) -> None:
        """Burn tokens from a frozen account (compliance seizure)."""
        with self._lock:
            if account not in self._frozen:
                raise StablecoinError("account must be frozen before seizure")
            if amount_minor <= 0:
                raise StablecoinError("seize amount must be positive")
            bal = self._balances.get(account, 0)
            if amount_minor > bal:
                raise StablecoinError("seize amount exceeds balance")
            self._balances[account] = bal - amount_minor
            self._supply -= amount_minor

    # ----- issuance / redemption ------------------------------------------
    def issue(
        self, account: str, amount_minor: int, reserve_deposit_minor: int
    ) -> IssuanceReceipt:
        with self._lock:
            self._guard(account)
            if amount_minor <= 0:
                raise StablecoinError("issue amount must be positive")
            if reserve_deposit_minor < 0:
                raise StablecoinError("reserve_deposit_minor must be non-negative")
            new_supply = self._supply + amount_minor
            new_reserves = self._reserves + reserve_deposit_minor
            ratio = self._ratio(new_reserves, new_supply)
            if ratio < self._policy.min_reserve_ratio_bps:
                raise StablecoinError(
                    f"issuance would drop reserve ratio to {ratio} bps, "
                    f"below minimum {self._policy.min_reserve_ratio_bps} bps"
                )
            self._supply = new_supply
            self._reserves = new_reserves
            self._balances[account] = self._balances.get(account, 0) + amount_minor
            return IssuanceReceipt(
                account=account,
                amount_minor=amount_minor,
                total_supply_minor=self._supply,
                total_reserves_minor=self._reserves,
                reserve_ratio_bps=ratio,
            )

    def redeem(
        self, account: str, amount_minor: int, reserve_release_minor: int
    ) -> IssuanceReceipt:
        with self._lock:
            self._guard(account)
            if amount_minor <= 0:
                raise StablecoinError("redeem amount must be positive")
            bal = self._balances.get(account, 0)
            if amount_minor > bal:
                raise StablecoinError("redeem amount exceeds account balance")
            if reserve_release_minor < 0:
                raise StablecoinError("reserve_release_minor must be non-negative")
            if reserve_release_minor > self._reserves:
                raise StablecoinError("reserve release exceeds available reserves")
            self._supply -= amount_minor
            self._reserves -= reserve_release_minor
            self._balances[account] = bal - amount_minor
            return IssuanceReceipt(
                account=account,
                amount_minor=amount_minor,
                total_supply_minor=self._supply,
                total_reserves_minor=self._reserves,
                reserve_ratio_bps=self._ratio(self._reserves, self._supply),
            )

    def _guard(self, account: str) -> None:
        if self._breaker_reason is not None:
            raise StablecoinError(
                f"circuit breaker tripped: {self._breaker_reason}"
            )
        if account in self._frozen:
            raise StablecoinError(f"account is frozen: {account}")
