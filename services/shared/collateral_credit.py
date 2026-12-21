"""Collateralised credit engine for KoreNet (Genesis Block 07, E083).

Reputation-priced, over-collateralised credit over the sovereign monetary ledger.
A borrower locks collateral into a per-loan account and may draw up to a
loan-to-value (LTV) ceiling that is *tightened or loosened by reputation*: higher
reputation permits a higher LTV. Interest accrues over time. A loan whose health
factor (collateral / debt vs the liquidation threshold) falls below 1 is
liquidatable. Every money move is a balanced ledger posting; nothing releases
without collateral backing (fail-closed).

Pure standard library, exact ``Decimal`` money, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from typing import Any, Callable, Dict, Mapping, Optional

try:
    import koreid  # services/shared on sys.path (tests + runtime)
    import monetary_ledger as ml
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from . import monetary_ledger as ml  # type: ignore[no-redef]

__all__ = [
    "CreditError",
    "Loan",
    "CreditEngine",
]

_DOMAIN = "LEDGER"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CreditError(Exception):
    """Raised on any credit rule violation. Fail-closed."""


@dataclass
class Loan:
    """A single collateralised loan position."""

    id: str
    borrower: str
    collateral_account: str
    collateral: Decimal
    principal: Decimal
    accrued_interest: Decimal
    rate_bps_per_day: int
    max_ltv_bps: int
    liquidation_ltv_bps: int
    correlation_id: str
    opened_at: datetime
    last_accrued_at: datetime
    status: str = "OPEN"  # OPEN | REPAID | LIQUIDATED

    @property
    def debt(self) -> Decimal:
        return self.principal + self.accrued_interest

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "borrower": self.borrower,
            "collateral": str(self.collateral),
            "principal": str(self.principal),
            "accrued_interest": str(self.accrued_interest),
            "debt": str(self.debt),
            "max_ltv_bps": self.max_ltv_bps,
            "liquidation_ltv_bps": self.liquidation_ltv_bps,
            "status": self.status,
        }


class CreditEngine:
    """Over-collateralised, reputation-priced credit over the monetary ledger."""

    def __init__(
        self,
        ledger: "ml.MonetaryLedger",
        pool_account: str,
        *,
        base_max_ltv_bps: int = 5000,  # 50% base
        liquidation_ltv_bps: int = 8000,  # 80% liquidation
        rate_bps_per_day: int = 10,  # 0.10%/day
        reputation_fn: Optional[Callable[[str], Decimal]] = None,
        quantum: Decimal = Decimal("0.01"),
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not (0 < base_max_ltv_bps < liquidation_ltv_bps <= 10000):
            raise CreditError("require 0 < base_max_ltv < liquidation_ltv <= 10000")
        if rate_bps_per_day < 0:
            raise CreditError("rate must be non-negative")
        self._ledger = ledger
        self._pool = ledger.open_account(pool_account)
        self._base_ltv = base_max_ltv_bps
        self._liq_ltv = liquidation_ltv_bps
        self._rate = rate_bps_per_day
        self._rep_fn = reputation_fn
        self._quantum = quantum
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._loans: Dict[str, Loan] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _max_ltv_for(self, borrower: str) -> int:
        """Reputation-priced LTV: +1 bps of headroom per reputation point, capped."""
        ltv = self._base_ltv
        if self._rep_fn is not None:
            score = self._rep_fn(borrower)
            # up to +2000 bps (20%) uplift at max reputation (1000)
            uplift = int((Decimal(str(score)) / Decimal(1000)) * Decimal(2000))
            ltv = min(self._liq_ltv - 500, self._base_ltv + max(0, uplift))
        return ltv

    def open(
        self,
        borrower: str,
        collateral: Any,
        draw: Any,
        correlation_id: str,
    ) -> Loan:
        koreid.validate(borrower)
        col = Decimal(str(collateral))
        amount = Decimal(str(draw))
        if col <= 0 or amount <= 0:
            raise CreditError("collateral and draw must be positive")
        if self._ledger.balance(borrower) < col:
            raise CreditError("borrower has insufficient collateral")
        if self._ledger.balance(self._pool) < amount:
            raise CreditError("credit pool has insufficient liquidity")

        max_ltv = self._max_ltv_for(borrower)
        # draw / collateral <= max_ltv
        if amount * Decimal(10000) > col * Decimal(max_ltv):
            raise CreditError(f"draw exceeds max LTV {max_ltv}bps for borrower")

        now = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "LOAN",
            _DOMAIN,
            {
                "borrower": borrower,
                "collateral": str(col),
                "draw": str(amount),
                "correlation_id": correlation_id,
            },
            when=now,
        )
        col_account = koreid.mint("COLL", _DOMAIN, {"loan": kid}, when=now)
        self._ledger.open_account(col_account)
        # Lock collateral, then disburse the draw from the pool.
        self._ledger.transfer(
            borrower, col_account, col, correlation_id, memo=f"collateral:{kid}"
        )
        self._ledger.transfer(
            self._pool, borrower, amount, correlation_id, memo=f"loan-draw:{kid}"
        )
        loan = Loan(
            id=kid,
            borrower=borrower,
            collateral_account=col_account,
            collateral=col,
            principal=amount,
            accrued_interest=Decimal(0),
            rate_bps_per_day=self._rate,
            max_ltv_bps=max_ltv,
            liquidation_ltv_bps=self._liq_ltv,
            correlation_id=correlation_id,
            opened_at=now,
            last_accrued_at=now,
        )
        self._loans[kid] = loan
        self._emit("credit.opened", loan.as_dict())
        return loan

    def accrue(self, loan_id: str) -> Loan:
        """Accrue simple interest since the last accrual to the current clock."""
        loan = self._require_open(loan_id)
        now = self._clock().astimezone(timezone.utc)
        days = Decimal(str((now - loan.last_accrued_at).total_seconds())) / Decimal(
            86400
        )
        if days > 0 and loan.rate_bps_per_day > 0:
            interest = (
                loan.principal * Decimal(loan.rate_bps_per_day) / Decimal(10000) * days
            ).quantize(self._quantum, rounding=ROUND_DOWN)
            loan.accrued_interest += interest
            loan.last_accrued_at = now
            self._emit(
                "credit.accrued",
                {"id": loan_id, "interest": str(interest), "debt": str(loan.debt)},
            )
        return loan

    def health_factor_bps(self, loan_id: str) -> int:
        """LTV of the loan in bps (debt/collateral). >= liquidation_ltv is unsafe."""
        loan = self.get(loan_id)
        if loan.collateral <= 0:
            return 10000
        return int((loan.debt * Decimal(10000) / loan.collateral))

    def repay(self, loan_id: str, amount: Any) -> Loan:
        """Repay debt; when fully repaid, collateral returns to the borrower."""
        loan = self._require_open(loan_id)
        self.accrue(loan_id)
        pay = Decimal(str(amount))
        if pay <= 0:
            raise CreditError("repayment must be positive")
        if self._ledger.balance(loan.borrower) < pay:
            raise CreditError("borrower has insufficient funds to repay")
        pay = min(pay, loan.debt)
        # Interest goes to the pool; principal returns to the pool.
        self._ledger.transfer(
            loan.borrower, self._pool, pay, loan.correlation_id, memo=f"repay:{loan_id}"
        )
        # Reduce interest first, then principal.
        interest_part = min(pay, loan.accrued_interest)
        loan.accrued_interest -= interest_part
        loan.principal -= pay - interest_part
        if loan.debt == 0:
            self._ledger.transfer(
                loan.collateral_account,
                loan.borrower,
                loan.collateral,
                loan.correlation_id,
                memo=f"collateral-return:{loan_id}",
            )
            loan.status = "REPAID"
            self._emit("credit.repaid", loan.as_dict())
        else:
            self._emit("credit.partial_repay", loan.as_dict())
        return loan

    def liquidate(self, loan_id: str) -> Loan:
        """Liquidate an unhealthy loan: collateral seized to the pool. Fail-closed."""
        loan = self._require_open(loan_id)
        self.accrue(loan_id)
        if self.health_factor_bps(loan_id) < loan.liquidation_ltv_bps:
            raise CreditError("loan is healthy; cannot liquidate")
        self._ledger.transfer(
            loan.collateral_account,
            self._pool,
            loan.collateral,
            loan.correlation_id,
            memo=f"liquidate:{loan_id}",
        )
        loan.status = "LIQUIDATED"
        self._emit("credit.liquidated", loan.as_dict())
        return loan

    def get(self, loan_id: str) -> Loan:
        if loan_id not in self._loans:
            raise CreditError(f"unknown loan: {loan_id}")
        return self._loans[loan_id]

    def _require_open(self, loan_id: str) -> Loan:
        loan = self.get(loan_id)
        if loan.status != "OPEN":
            raise CreditError(f"loan is {loan.status}, not OPEN")
        return loan
