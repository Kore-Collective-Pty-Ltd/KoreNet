"""Staking, rewards & slashing for KoreNet (Genesis Block 07, E084).

Stake coordination over the sovereign monetary ledger. A participant stakes value
into a locked stake account for a bonding period; while bonded they accrue
rewards funded from a reward pool, and misbehaviour can be penalised by slashing a
fraction of the stake to the pool. Unstaking is only permitted after the bonding
period (fail-closed). Every move is a balanced ledger posting.

Pure standard library, exact ``Decimal`` money, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal
from typing import Any, Callable, Dict, Mapping, Optional

try:
    import koreid  # services/shared on sys.path (tests + runtime)
    import monetary_ledger as ml
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from . import monetary_ledger as ml  # type: ignore[no-redef]

__all__ = [
    "StakingError",
    "Stake",
    "StakingPool",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StakingError(Exception):
    """Raised on any staking rule violation. Fail-closed."""


@dataclass
class Stake:
    """A single bonded stake position."""

    id: str
    staker: str
    account: str
    amount: Decimal
    rewards: Decimal
    bonded_until: datetime
    correlation_id: str
    status: str = "BONDED"  # BONDED | UNSTAKED | SLASHED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "staker": self.staker,
            "amount": str(self.amount),
            "rewards": str(self.rewards),
            "bonded_until": self.bonded_until.isoformat(),
            "status": self.status,
        }


class StakingPool:
    """Stake / reward / slash coordination over the monetary ledger."""

    def __init__(
        self,
        ledger: "ml.MonetaryLedger",
        pool_account: str,
        *,
        bonding_period: timedelta = timedelta(days=7),
        quantum: Decimal = Decimal("0.01"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if bonding_period.total_seconds() <= 0:
            raise StakingError("bonding period must be positive")
        self._ledger = ledger
        self._pool = ledger.open_account(pool_account)
        self._bonding = bonding_period
        self._quantum = quantum
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._stakes: Dict[str, Stake] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def stake(self, staker: str, amount: Any, correlation_id: str) -> Stake:
        koreid.validate(staker)
        value = Decimal(str(amount))
        if value <= 0:
            raise StakingError("stake amount must be positive")
        if self._ledger.balance(staker) < value:
            raise StakingError("staker has insufficient funds")
        now = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "STAKE",
            "LEDGER",
            {"staker": staker, "amount": str(value), "correlation_id": correlation_id},
            when=now,
        )
        account = koreid.mint("STKAC", "LEDGER", {"stake": kid}, when=now)
        self._ledger.open_account(account)
        self._ledger.transfer(
            staker, account, value, correlation_id, memo=f"stake:{kid}"
        )
        stk = Stake(
            id=kid,
            staker=staker,
            account=account,
            amount=value,
            rewards=Decimal(0),
            bonded_until=now + self._bonding,
            correlation_id=correlation_id,
        )
        self._stakes[kid] = stk
        self._emit("stake.bonded", stk.as_dict())
        return stk

    def distribute_reward(self, stake_id: str, amount: Any) -> Stake:
        """Credit reward (funded from the pool) to a bonded stake."""
        stk = self._require_bonded(stake_id)
        value = Decimal(str(amount))
        if value <= 0:
            raise StakingError("reward must be positive")
        if self._ledger.balance(self._pool) < value:
            raise StakingError("reward pool has insufficient funds")
        # Reward moves pool -> stake account; tracked as claimable rewards.
        self._ledger.transfer(
            self._pool,
            stk.account,
            value,
            stk.correlation_id,
            memo=f"reward:{stake_id}",
        )
        stk.rewards += value
        self._emit(
            "stake.rewarded",
            {"id": stake_id, "reward": str(value), "total_rewards": str(stk.rewards)},
        )
        return stk

    def slash(self, stake_id: str, fraction_bps: int, reason: str) -> Stake:
        """Slash a fraction (bps) of the principal stake to the pool (penalty)."""
        stk = self._require_bonded(stake_id)
        if not (0 < fraction_bps <= 10000):
            raise StakingError("fraction_bps must be within (0, 10000]")
        penalty = (stk.amount * Decimal(fraction_bps) / Decimal(10000)).quantize(
            self._quantum, rounding=ROUND_DOWN
        )
        if penalty <= 0:
            raise StakingError("slash penalty rounds to zero")
        self._ledger.transfer(
            stk.account,
            self._pool,
            penalty,
            stk.correlation_id,
            memo=f"slash:{stake_id}",
        )
        stk.amount -= penalty
        self._emit(
            "stake.slashed",
            {
                "id": stake_id,
                "penalty": str(penalty),
                "reason": reason,
                "remaining": str(stk.amount),
            },
        )
        return stk

    def unstake(self, stake_id: str) -> Stake:
        """Return stake + rewards to the staker after the bonding period. Fail-closed."""
        stk = self._require_bonded(stake_id)
        now = self._clock().astimezone(timezone.utc)
        if now < stk.bonded_until:
            raise StakingError("stake is still within the bonding period")
        payout = self._ledger.balance(stk.account)
        if payout > 0:
            self._ledger.transfer(
                stk.account,
                stk.staker,
                payout,
                stk.correlation_id,
                memo=f"unstake:{stake_id}",
            )
        stk.status = "UNSTAKED"
        self._emit("stake.unstaked", {"id": stake_id, "returned": str(payout)})
        return stk

    def get(self, stake_id: str) -> Stake:
        if stake_id not in self._stakes:
            raise StakingError(f"unknown stake: {stake_id}")
        return self._stakes[stake_id]

    def _require_bonded(self, stake_id: str) -> Stake:
        stk = self.get(stake_id)
        if stk.status != "BONDED":
            raise StakingError(f"stake is {stk.status}, not BONDED")
        return stk
