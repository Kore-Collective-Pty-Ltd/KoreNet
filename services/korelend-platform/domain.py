"""KoreLend deposits & lending domain — event-sourced, propose-only.

Two aggregates, each the fold of an immutable event stream:

  * ``DepositAccount`` — a term/savings deposit. Lifecycle: OPEN -> (accrue
    interest, projection only) -> MATURED -> CLOSED. Interest accrual is the exact
    ``interest.accrue_simple`` projection recorded as events; it moves no cash. At
    maturity the principal + accrued interest becomes a gated payout PROPOSAL.

  * ``Loan`` — a fixed-rate amortizing loan. Lifecycle: APPLIED -> UNDERWRITTEN
    (APPROVED | DECLINED, via the deterministic ``underwrite`` engine) ->
    DISBURSEMENT_PROPOSED (approved only). The amortization schedule is exact
    (zero residual). Disbursement is NEVER executed here — it is a gated runbook
    action; repayments settle through the gated executor too.

Money is exact ``Money`` (Decimal). Invalid transitions RAISE (``LendError``).
Nothing executes value movement.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from interest import InterestError, accrue_simple, amortization_schedule
from money import Money
from underwrite import UnderwriteError, UnderwritingPolicy, underwrite_loan

__all__ = [
    "LendError",
    "DepositState",
    "LoanState",
    "DomainEvent",
    "DepositOpened",
    "InterestAccrued",
    "DepositMatured",
    "DepositClosed",
    "LoanApplied",
    "LoanUnderwritten",
    "LoanDisbursementProposed",
    "LoanCancelled",
    "DepositAccount",
    "Loan",
]

SOURCE = "korelend-platform"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LendError(Exception):
    """Raised on any invalid deposit/loan transition (fail-closed)."""


class DepositState(str, enum.Enum):
    OPEN = "open"
    MATURED = "matured"  # principal + accrued -> gated payout proposal
    CLOSED = "closed"


class LoanState(str, enum.Enum):
    APPLIED = "applied"
    APPROVED = "approved"
    DECLINED = "declined"
    DISBURSEMENT_PROPOSED = "disbursement_proposed"  # gated, terminal here
    CANCELLED = "cancelled"


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.banking.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- Deposit events


@dataclass(frozen=True)
class DepositOpened(DomainEvent):
    holder: str = ""
    kore_id: str = ""
    principal: Dict[str, Any] = field(default_factory=dict)
    annual_rate_bps: int = 0
    term_days: int = 0
    start_date: str = ""
    day_count: int = 365


@dataclass(frozen=True)
class InterestAccrued(DomainEvent):
    interest: Dict[str, Any] = field(default_factory=dict)
    cumulative_interest: Dict[str, Any] = field(default_factory=dict)
    as_of: str = ""
    days: int = 0


@dataclass(frozen=True)
class DepositMatured(DomainEvent):
    maturity_value: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""


@dataclass(frozen=True)
class DepositClosed(DomainEvent):
    reason: str = ""


# -- Loan events


@dataclass(frozen=True)
class LoanApplied(DomainEvent):
    borrower: str = ""
    kore_id: str = ""
    principal: Dict[str, Any] = field(default_factory=dict)
    annual_rate_bps: int = 0
    term_months: int = 0
    gross_monthly_income: Dict[str, Any] = field(default_factory=dict)
    existing_monthly_debt: Dict[str, Any] = field(default_factory=dict)
    credit_score: int = 0
    collateral_value: Optional[Dict[str, Any]] = None


@dataclass(frozen=True)
class LoanUnderwritten(DomainEvent):
    approved: bool = False
    decision: Dict[str, Any] = field(default_factory=dict)
    schedule_summary: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LoanDisbursementProposed(DomainEvent):
    runbook_id: str = ""
    principal: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LoanCancelled(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- DepositAccount


@dataclass
class DepositAccount:
    aggregate_id: str
    state: DepositState = DepositState.OPEN
    holder: str = ""
    kore_id: str = ""
    principal: Optional[Money] = None
    annual_rate_bps: int = 0
    term_days: int = 0
    start_date: Optional[date] = None
    day_count: int = 365
    accrued_interest: Optional[Money] = None
    last_accrual_date: Optional[date] = None
    maturity_value: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        holder: str,
        principal: Money,
        annual_rate_bps: int,
        term_days: int,
        start_date: date,
        kore_id: str = "",
        day_count: int = 365,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[DepositAccount, DepositOpened]":
        if not holder:
            raise LendError("holder is required")
        if not isinstance(principal, Money) or not principal.is_positive:
            raise LendError("principal must be a positive Money")
        if annual_rate_bps < 0:
            raise LendError("annual_rate_bps must be >= 0")
        if term_days <= 0:
            raise LendError("term_days must be > 0")
        if day_count not in (360, 365):
            raise LendError("day_count must be 360 or 365")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = DepositOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            holder=holder,
            kore_id=kore_id,
            principal=principal.to_dict(),
            annual_rate_bps=annual_rate_bps,
            term_days=term_days,
            start_date=start_date.isoformat(),
            day_count=day_count,
        )
        acct = cls(aggregate_id=agg_id)
        acct.apply(evt)
        return acct, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "DepositAccount":
        a = cls(aggregate_id=aggregate_id)
        for e in events:
            a.apply(e)
        return a

    @property
    def maturity_date(self) -> date:
        from datetime import timedelta

        return self.start_date + timedelta(days=self.term_days)

    def accrue(self, *, as_of: date, correlation_id: str) -> InterestAccrued:
        """Record simple-interest accrual from the last accrual to ``as_of`` (projection)."""
        if self.state != DepositState.OPEN:
            raise LendError(
                f"can only accrue on an OPEN deposit (state={self.state.value})"
            )
        if as_of < self.last_accrual_date:
            raise LendError(
                f"as_of {as_of.isoformat()} precedes last accrual "
                f"{self.last_accrual_date.isoformat()}"
            )
        cap = self.maturity_date
        effective = as_of if as_of <= cap else cap
        days = (effective - self.last_accrual_date).days
        try:
            interest = accrue_simple(
                principal=self.principal,
                annual_rate_bps=self.annual_rate_bps,
                days=days,
                day_count=self.day_count,
            )
        except InterestError as exc:
            raise LendError(str(exc)) from exc
        cumulative = self.accrued_interest.add(interest)
        evt = InterestAccrued(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            interest=interest.to_dict(),
            cumulative_interest=cumulative.to_dict(),
            as_of=effective.isoformat(),
            days=days,
        )
        self.apply(evt)
        return evt

    def mature(
        self, *, as_of: date, runbook_id: str, correlation_id: str
    ) -> DepositMatured:
        """At/after maturity -> PROPOSE payout of principal + accrued. Never pays here."""
        if self.state != DepositState.OPEN:
            raise LendError(
                f"can only mature an OPEN deposit (state={self.state.value})"
            )
        if as_of < self.maturity_date:
            raise LendError(
                f"cannot mature before maturity date {self.maturity_date.isoformat()}"
            )
        maturity_value = self.principal.add(self.accrued_interest)
        evt = DepositMatured(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            maturity_value=maturity_value.to_dict(),
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> DepositClosed:
        if self.state == DepositState.CLOSED:
            raise LendError("deposit already closed")
        evt = DepositClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LendError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_DepositOpened(self, e: DepositOpened) -> None:
        self.state = DepositState.OPEN
        self.holder = e.holder
        self.kore_id = e.kore_id
        self.principal = Money.from_dict(e.principal)
        self.annual_rate_bps = e.annual_rate_bps
        self.term_days = e.term_days
        self.start_date = date.fromisoformat(e.start_date)
        self.day_count = e.day_count
        self.accrued_interest = Money.zero(self.principal.currency)
        self.last_accrual_date = self.start_date

    def _apply_InterestAccrued(self, e: InterestAccrued) -> None:
        self.accrued_interest = Money.from_dict(e.cumulative_interest)
        self.last_accrual_date = date.fromisoformat(e.as_of)

    def _apply_DepositMatured(self, e: DepositMatured) -> None:
        self.state = DepositState.MATURED
        self.maturity_value = Money.from_dict(e.maturity_value)
        self.runbook_id = e.runbook_id

    def _apply_DepositClosed(self, e: DepositClosed) -> None:
        self.state = DepositState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id,
            "state": self.state.value,
            "holder": self.holder,
            "koreId": self.kore_id,
            "principal": self.principal.to_dict() if self.principal else None,
            "annualRateBps": self.annual_rate_bps,
            "termDays": self.term_days,
            "startDate": self.start_date.isoformat() if self.start_date else None,
            "maturityDate": self.maturity_date.isoformat() if self.start_date else None,
            "dayCount": self.day_count,
            "accruedInterest": (
                self.accrued_interest.to_dict() if self.accrued_interest else None
            ),
            "lastAccrualDate": (
                self.last_accrual_date.isoformat() if self.last_accrual_date else None
            ),
            "maturityValue": (
                self.maturity_value.to_dict() if self.maturity_value else None
            ),
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Loan


@dataclass
class Loan:
    aggregate_id: str
    state: LoanState = LoanState.APPLIED
    borrower: str = ""
    kore_id: str = ""
    principal: Optional[Money] = None
    annual_rate_bps: int = 0
    term_months: int = 0
    gross_monthly_income: Optional[Money] = None
    existing_monthly_debt: Optional[Money] = None
    credit_score: int = 0
    collateral_value: Optional[Money] = None
    decision: Dict[str, Any] = field(default_factory=dict)
    schedule_summary: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def apply_for(
        cls,
        *,
        borrower: str,
        principal: Money,
        annual_rate_bps: int,
        term_months: int,
        gross_monthly_income: Money,
        existing_monthly_debt: Money,
        credit_score: int,
        collateral_value: Optional[Money] = None,
        kore_id: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Loan, LoanApplied]":
        if not borrower:
            raise LendError("borrower is required")
        if not isinstance(principal, Money) or not principal.is_positive:
            raise LendError("principal must be a positive Money")
        if not (1 <= term_months <= 600):
            raise LendError("term_months must be in [1,600]")
        if not (300 <= credit_score <= 900):
            raise LendError("credit_score must be in [300,900]")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = LoanApplied(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            borrower=borrower,
            kore_id=kore_id,
            principal=principal.to_dict(),
            annual_rate_bps=annual_rate_bps,
            term_months=term_months,
            gross_monthly_income=gross_monthly_income.to_dict(),
            existing_monthly_debt=existing_monthly_debt.to_dict(),
            credit_score=credit_score,
            collateral_value=collateral_value.to_dict() if collateral_value else None,
        )
        loan = cls(aggregate_id=agg_id)
        loan.apply(evt)
        return loan, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Loan":
        loan = cls(aggregate_id=aggregate_id)
        for e in events:
            loan.apply(e)
        return loan

    def underwrite(
        self, *, policy: Optional[UnderwritingPolicy] = None, correlation_id: str
    ) -> LoanUnderwritten:
        if self.state != LoanState.APPLIED:
            raise LendError(
                f"can only underwrite an APPLIED loan (state={self.state.value})"
            )
        try:
            decision = underwrite_loan(
                principal=self.principal,
                annual_rate_bps=self.annual_rate_bps,
                term_months=self.term_months,
                gross_monthly_income=self.gross_monthly_income,
                existing_monthly_debt=self.existing_monthly_debt,
                credit_score=self.credit_score,
                collateral_value=self.collateral_value,
                policy=policy,
            )
            schedule = amortization_schedule(
                principal=self.principal,
                annual_rate_bps=self.annual_rate_bps,
                term_months=self.term_months,
            )
        except (UnderwriteError, InterestError) as exc:
            raise LendError(str(exc)) from exc
        summary = {
            "levelPayment": schedule.level_payment.to_dict(),
            "totalInterest": schedule.total_interest.to_dict(),
            "totalRepayable": schedule.total_repayable.to_dict(),
            "termMonths": schedule.term_months,
        }
        evt = LoanUnderwritten(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approved=decision.approved,
            decision=decision.to_dict(),
            schedule_summary=summary,
        )
        self.apply(evt)
        return evt

    def propose_disbursement(
        self, *, runbook_id: str, correlation_id: str
    ) -> LoanDisbursementProposed:
        if self.state != LoanState.APPROVED:
            raise LendError("disbursement can only be proposed for an APPROVED loan")
        evt = LoanDisbursementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            principal=self.principal.to_dict(),
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> LoanCancelled:
        if self.state in (LoanState.DISBURSEMENT_PROPOSED, LoanState.CANCELLED):
            raise LendError(f"cannot cancel in state {self.state.value}")
        evt = LoanCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def schedule(self) -> Dict[str, Any]:
        """Recompute the full (deterministic) amortization schedule from stored terms."""
        return amortization_schedule(
            principal=self.principal,
            annual_rate_bps=self.annual_rate_bps,
            term_months=self.term_months,
        ).to_dict()

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LendError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_LoanApplied(self, e: LoanApplied) -> None:
        self.state = LoanState.APPLIED
        self.borrower = e.borrower
        self.kore_id = e.kore_id
        self.principal = Money.from_dict(e.principal)
        self.annual_rate_bps = e.annual_rate_bps
        self.term_months = e.term_months
        self.gross_monthly_income = Money.from_dict(e.gross_monthly_income)
        self.existing_monthly_debt = Money.from_dict(e.existing_monthly_debt)
        self.credit_score = e.credit_score
        self.collateral_value = (
            Money.from_dict(e.collateral_value) if e.collateral_value else None
        )

    def _apply_LoanUnderwritten(self, e: LoanUnderwritten) -> None:
        self.state = LoanState.APPROVED if e.approved else LoanState.DECLINED
        self.decision = dict(e.decision)
        self.schedule_summary = dict(e.schedule_summary)

    def _apply_LoanDisbursementProposed(self, e: LoanDisbursementProposed) -> None:
        self.state = LoanState.DISBURSEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_LoanCancelled(self, e: LoanCancelled) -> None:
        self.state = LoanState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id,
            "state": self.state.value,
            "borrower": self.borrower,
            "koreId": self.kore_id,
            "principal": self.principal.to_dict() if self.principal else None,
            "annualRateBps": self.annual_rate_bps,
            "termMonths": self.term_months,
            "grossMonthlyIncome": (
                self.gross_monthly_income.to_dict()
                if self.gross_monthly_income
                else None
            ),
            "existingMonthlyDebt": (
                self.existing_monthly_debt.to_dict()
                if self.existing_monthly_debt
                else None
            ),
            "creditScore": self.credit_score,
            "collateralValue": (
                self.collateral_value.to_dict() if self.collateral_value else None
            ),
            "decision": self.decision or None,
            "scheduleSummary": self.schedule_summary or None,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
