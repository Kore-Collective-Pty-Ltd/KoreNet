"""Intraday Liquidity Position Service + Sweep/ZBA executor — KoreNet Wave 1.

Builds directly on the Segregated Payment Domain Model (payment_domains.py):

  * IntradayLiquidityService computes real-time liquidity by account and by
    (domain, currency): free/available, trapped (locked or non-sweepable),
    prefunded (sitting in operating outflow domains), and buffer coverage.
    (Top-75 #4 Intraday Liquidity Position, #12 Buffer Policy, #13 Idle Cash.)

  * SweepExecutor turns the topology's end-of-day sweep plan into CONCRETE,
    amount-bearing, clearing-routed legs, honouring per-domain operating buffers
    and re-validating every leg through PaymentDomainPolicy before it is emitted.
    (Top-75 #3 End-of-Day Sweep / ZBA, #8 concentration back to Treasury Core.)

Doctrine honoured: fail-closed / NO_SILENT_FAILURES (unknown account or currency
mismatch RAISES; a leg that fails the domain policy aborts the whole plan),
Decimal money end-to-end (never float, never implicitly rounded), ENFORCE_KOREID
via the registry, additive + non-executing (this plans and measures; the caller
executes legs through the existing ledger/settlement path — settle before post).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from payment_domains import (
    AccountDomain,
    AccountDomainRegistry,
    MoveLeg,
    MoveType,
    PaymentDomainError,
    PaymentDomainPolicy,
)

__all__ = [
    "LiquidityError",
    "AccountBalance",
    "LiquidityPosition",
    "SweepPlan",
    "IntradayLiquidityService",
    "SweepExecutor",
]

# Operating outflow domains whose balance counts as "prefunded" liquidity (funded
# out of Treasury Core via Clearing, waiting to be disbursed).
_PREFUNDED_DOMAINS = frozenset(
    {
        AccountDomain.SETTLEMENT_OUT,
        AccountDomain.PAYROLL,
        AccountDomain.CORPORATE_OPS,
        AccountDomain.NOSTRO,
    }
)

# Domains that are never part of the concentration sweep back to Treasury Core.
_SWEEP_EXCLUDED_DOMAINS = frozenset(
    {AccountDomain.TREASURY_CORE, AccountDomain.CLEARING, AccountDomain.PAYROLL}
)


class LiquidityError(Exception):
    """Raised on a fail-closed liquidity violation."""


@dataclass(frozen=True)
class AccountBalance:
    """A point-in-time balance snapshot for one registered domain account."""

    kore_id: str
    available: Decimal
    locked: Decimal = Decimal("0")
    as_of: str = ""

    def __post_init__(self) -> None:
        if self.available < 0 or self.locked < 0:
            raise LiquidityError(
                f"balance for {self.kore_id} may not be negative "
                f"(available={self.available}, locked={self.locked})"
            )


@dataclass(frozen=True)
class LiquidityPosition:
    """Aggregated intraday liquidity for one currency."""

    currency: str
    available: Decimal  # free, sweepable cash across operating + treasury
    trapped: Decimal  # locked, or held in non-sweepable accounts
    prefunded: Decimal  # sitting in operating outflow domains
    buffer_total: Decimal  # sum of configured operating buffers
    by_domain: Mapping[str, Decimal]


@dataclass(frozen=True)
class SweepPlan:
    """A concrete, amount-bearing end-of-day concentration plan."""

    currency: str
    legs: Tuple[MoveLeg, ...]
    total: Decimal
    per_account: Mapping[str, Decimal]


def _amount(value: "Decimal | str | int") -> Decimal:
    try:
        return Decimal(str(value))
    except Exception as exc:  # noqa: BLE001
        raise LiquidityError(f"invalid amount: {value!r}") from exc


class IntradayLiquidityService:
    """Real-time liquidity position keyed by account and (domain, currency)."""

    def __init__(
        self,
        registry: AccountDomainRegistry,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._registry = registry
        self._balances: Dict[str, AccountBalance] = {}
        self._buffers: Dict[Tuple[AccountDomain, str], Decimal] = {}
        self._emit = event_sink or (lambda _t, _p: None)

    # ------------------------------------------------------------------ balances
    def record_balance(
        self,
        kore_id: str,
        available: "Decimal | str | int",
        locked: "Decimal | str | int" = 0,
    ) -> AccountBalance:
        # Registry lookup fails closed if the account is unknown.
        self._registry.get(kore_id)
        bal = AccountBalance(
            kore_id=kore_id,
            available=_amount(available),
            locked=_amount(locked),
            as_of=datetime.now(timezone.utc).isoformat(),
        )
        self._balances[kore_id] = bal
        return bal

    def balance(self, kore_id: str) -> AccountBalance:
        bal = self._balances.get(kore_id)
        if bal is None:
            raise LiquidityError(f"no balance recorded for {kore_id}")
        return bal

    # ------------------------------------------------------------------- buffers
    def set_buffer(
        self,
        domain: "AccountDomain | str",
        currency: str,
        amount: "Decimal | str | int",
    ) -> None:
        dom = AccountDomain.coerce(domain)
        amt = _amount(amount)
        if amt < 0:
            raise LiquidityError(f"buffer may not be negative: {amt}")
        self._buffers[(dom, currency.upper())] = amt

    def buffer_for(self, domain: AccountDomain, currency: str) -> Decimal:
        return self._buffers.get((domain, currency.upper()), Decimal("0"))

    # ------------------------------------------------------------------ position
    def position(self, currency: str) -> LiquidityPosition:
        currency = currency.upper()
        available = Decimal("0")
        trapped = Decimal("0")
        prefunded = Decimal("0")
        by_domain: Dict[str, Decimal] = {}
        for acct in self._registry.accounts():
            if acct.currency != currency:
                continue
            bal = self._balances.get(acct.kore_id)
            if bal is None:
                continue
            by_domain[acct.domain.value] = by_domain.get(
                acct.domain.value, Decimal("0")
            ) + (bal.available + bal.locked)
            trapped += bal.locked
            if acct.sweepable:
                available += bal.available
            else:
                trapped += bal.available
            if acct.domain in _PREFUNDED_DOMAINS:
                prefunded += bal.available
        buffer_total = sum(
            (amt for (dom, cur), amt in self._buffers.items() if cur == currency),
            Decimal("0"),
        )
        return LiquidityPosition(
            currency=currency,
            available=available,
            trapped=trapped,
            prefunded=prefunded,
            buffer_total=buffer_total,
            by_domain=by_domain,
        )

    def detect_idle(self, currency: str) -> List[Tuple[str, Decimal]]:
        """Operating-domain accounts holding available cash above their buffer.

        Returns (account_kore_id, idle_amount) pairs — candidates for #13 auto
        reallocation / sweep. Ring-fenced payroll and the pure/clearing domains
        are excluded.
        """
        currency = currency.upper()
        idle: List[Tuple[str, Decimal]] = []
        for acct in self._registry.accounts():
            if acct.currency != currency or acct.domain in _SWEEP_EXCLUDED_DOMAINS:
                continue
            if not acct.sweepable:
                continue
            bal = self._balances.get(acct.kore_id)
            if bal is None:
                continue
            excess = bal.available - self.buffer_for(acct.domain, currency)
            if excess > 0:
                idle.append((acct.kore_id, excess))
        return idle


class SweepExecutor:
    """Turns the topology sweep plan into concrete, policy-validated legs."""

    def __init__(
        self,
        registry: AccountDomainRegistry,
        policy: PaymentDomainPolicy,
        liquidity: IntradayLiquidityService,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._registry = registry
        self._policy = policy
        self._liquidity = liquidity
        self._emit = event_sink or (lambda _t, _p: None)

    def plan(self, currency: str) -> SweepPlan:
        currency = currency.upper()
        core = self._registry.treasury_core_for(currency)
        clearing = self._registry.clearing_for(currency)

        per_account: Dict[str, Decimal] = {}
        legs: List[MoveLeg] = []
        total = Decimal("0")
        seq = 0

        for kore_id, idle_amount in self._liquidity.detect_idle(currency):
            # Re-validate each operating -> clearing leg through the domain policy
            # (fail-closed: an illegal leg aborts the entire sweep, never a
            # silent partial concentration).
            decision = self._policy.evaluate(
                source_account=kore_id,
                destination_account=clearing.kore_id,
                move_type=MoveType.SWEEP,
                amount=idle_amount,
            )
            if not decision.allowed:
                self._emit(
                    "liquidity.sweep.aborted",
                    {
                        "currency": currency,
                        "account": kore_id,
                        "reason": decision.reason,
                    },
                )
                raise LiquidityError(
                    f"sweep leg {kore_id}->clearing blocked by domain policy: {decision.reason}"
                )
            legs.append(MoveLeg(kore_id, clearing.kore_id, idle_amount, sequence=seq))
            per_account[kore_id] = idle_amount
            total += idle_amount
            seq += 1

        if total > 0:
            # Final concentration leg: clearing -> Treasury Core, also validated.
            self._policy.evaluate(
                source_account=clearing.kore_id,
                destination_account=core.kore_id,
                move_type=MoveType.SWEEP,
                amount=total,
            ).require()
            legs.append(MoveLeg(clearing.kore_id, core.kore_id, total, sequence=seq))

        self._emit(
            "liquidity.sweep.planned",
            {
                "currency": currency,
                "accounts": len(per_account),
                "total": str(total),
                "concentratesTo": core.kore_id,
            },
        )
        return SweepPlan(
            currency=currency,
            legs=tuple(legs),
            total=total,
            per_account=per_account,
        )
