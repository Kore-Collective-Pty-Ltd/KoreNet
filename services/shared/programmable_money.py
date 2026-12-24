"""Programmable / conditional money for KoreNet (Genesis Block 07, E081).

Conditional payments over the sovereign monetary ledger. A payer commits funds
into a per-payment escrow account; the funds release to the payee only when a
governed condition predicate evaluates true, and refund to the payer on expiry.
Every condition evaluation is recorded, and release/refund are balanced ledger
postings (atomic, supply-neutral). This is automated economic logic that never
moves value outside the ledger and never releases without the condition holding
(fail-closed).

Pure standard library, deterministic, exact ``Decimal`` money, offline-testable.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import math
from typing import Any, Callable, Dict, List, Mapping, Optional

try:
    import koreid  # services/shared on sys.path (tests + runtime)
    import monetary_ledger as ml
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from . import monetary_ledger as ml  # type: ignore[no-redef]

__all__ = [
    "ProgrammableMoneyError",
    "ContextEquals",
    "ConditionalPayment",
    "ConditionalPaymentEngine",
]

_DOMAIN = "PAY"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProgrammableMoneyError(Exception):
    """Raised on any conditional-payment rule violation. Fail-closed."""


# A condition receives a context mapping and returns True when the payment may
# release. Anything else (False / raise) keeps the funds locked (fail-closed).
Condition = Callable[[Mapping[str, Any]], bool]


@dataclass(frozen=True, init=False)
class ContextEquals:
    """Data-only equivalent of the LIFE HTTP context.get(key) == expected rule."""

    key: str
    expected_json: str

    def __init__(self, key: str, expected: Any) -> None:
        if type(key) is not str:
            raise ProgrammableMoneyError("condition key must be a string")

        def validate(value: Any) -> None:
            if value is None or type(value) in (str, int, bool):
                return
            if type(value) is float and math.isfinite(value):
                return
            if type(value) is list:
                for item in value:
                    validate(item)
                return
            if type(value) is dict and all(type(name) is str for name in value):
                for item in value.values():
                    validate(item)
                return
            raise ProgrammableMoneyError(
                "condition expected value must be finite JSON data"
            )

        try:
            validate(expected)
            encoded = json.dumps(
                expected, sort_keys=True, separators=(",", ":"), allow_nan=False
            )
        except (ValueError, TypeError, RecursionError) as exc:
            raise ProgrammableMoneyError(
                "condition expected value must be finite JSON data"
            ) from exc
        object.__setattr__(self, "key", key)
        object.__setattr__(self, "expected_json", encoded)

    def evaluate(self, context: Mapping[str, Any]) -> bool:
        return context.get(self.key) == json.loads(self.expected_json)


@dataclass
class ConditionalPayment:
    """A funds-committed conditional payment pending its release condition."""

    id: str
    payer: str
    payee: str
    amount: Decimal
    account: str
    correlation_id: str
    expires_at: datetime
    description: str = ""
    status: str = "LOCKED"  # LOCKED | RELEASED | REFUNDED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "payer": self.payer,
            "payee": self.payee,
            "amount": str(self.amount),
            "account": self.account,
            "correlation_id": self.correlation_id,
            "expires_at": self.expires_at.isoformat(),
            "description": self.description,
            "status": self.status,
        }


class ConditionalPaymentEngine:
    """Manages conditional payments over the monetary ledger."""

    def __init__(
        self,
        ledger: "ml.MonetaryLedger",
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._ledger = ledger
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._payments: Dict[str, ConditionalPayment] = {}
        self._conditions: Dict[str, Condition | ContextEquals] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def create(
        self,
        payer: str,
        payee: str,
        amount: Any,
        condition: Condition | ContextEquals,
        correlation_id: str,
        *,
        ttl: timedelta = timedelta(days=30),
        description: str = "",
    ) -> ConditionalPayment:
        koreid.validate(payer)
        koreid.validate(payee)
        if payer == payee:
            raise ProgrammableMoneyError("payer and payee must differ")
        if type(condition) is not ContextEquals and not callable(condition):
            raise ProgrammableMoneyError("condition must be callable or ContextEquals")
        value = Decimal(str(amount))
        if value <= 0:
            raise ProgrammableMoneyError("amount must be positive")
        if self._ledger.balance(payer) < value:
            raise ProgrammableMoneyError("payer has insufficient funds")

        now = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "CPAY",
            _DOMAIN,
            {
                "payer": payer,
                "payee": payee,
                "amount": str(value),
                "correlation_id": correlation_id,
            },
            when=now,
        )
        account = koreid.mint("CPACC", _DOMAIN, {"payment": kid}, when=now)
        self._ledger.open_account(account)
        # Lock payer funds into the conditional-payment holding account.
        self._ledger.transfer(
            payer, account, value, correlation_id, memo=f"conditional:{kid}"
        )
        payment = ConditionalPayment(
            id=kid,
            payer=payer,
            payee=payee,
            amount=value,
            account=account,
            correlation_id=correlation_id,
            expires_at=now + ttl,
            description=description,
        )
        self._payments[kid] = payment
        self._conditions[kid] = condition
        self._emit("conditional.created", payment.as_dict())
        return payment

    def get(self, payment_id: str) -> ConditionalPayment:
        if payment_id not in self._payments:
            raise ProgrammableMoneyError(f"unknown conditional payment: {payment_id}")
        return self._payments[payment_id]

    def try_release(
        self, payment_id: str, context: Optional[Mapping[str, Any]] = None
    ) -> ConditionalPayment:
        """Evaluate the condition; release to payee iff it holds. Fail-closed.

        A condition that returns False or raises leaves the funds locked and does
        NOT release (NO_SILENT_FAILURES: a raising condition never releases funds).
        """
        payment = self._require_locked(payment_id)
        condition = self._conditions[payment_id]
        try:
            supplied = dict(context or {})
            ok = (
                condition.evaluate(supplied)
                if type(condition) is ContextEquals
                else bool(condition(supplied))
            )
        except Exception as exc:  # a failing condition keeps funds locked
            self._emit(
                "conditional.condition_error", {"id": payment_id, "error": str(exc)}
            )
            raise ProgrammableMoneyError(
                f"condition evaluation failed; funds remain locked: {exc}"
            ) from exc
        if not ok:
            self._emit("conditional.condition_unmet", {"id": payment_id})
            raise ProgrammableMoneyError("release condition not met; funds locked")

        self._ledger.transfer(
            payment.account,
            payment.payee,
            payment.amount,
            payment.correlation_id,
            memo=f"conditional-release:{payment.id}",
        )
        payment.status = "RELEASED"
        self._emit("conditional.released", payment.as_dict())
        return payment

    def refund_if_expired(self, payment_id: str) -> ConditionalPayment:
        """Refund the payer if the payment passed its deadline (fail-safe)."""
        payment = self.get(payment_id)
        if payment.status != "LOCKED":
            return payment
        if self._clock().astimezone(timezone.utc) >= payment.expires_at:
            self._ledger.transfer(
                payment.account,
                payment.payer,
                payment.amount,
                payment.correlation_id,
                memo=f"conditional-refund:{payment.id}",
            )
            payment.status = "REFUNDED"
            self._emit("conditional.refunded", payment.as_dict())
        return payment

    def _require_locked(self, payment_id: str) -> ConditionalPayment:
        payment = self.get(payment_id)
        if payment.status != "LOCKED":
            raise ProgrammableMoneyError(f"payment is {payment.status}, not LOCKED")
        return payment
