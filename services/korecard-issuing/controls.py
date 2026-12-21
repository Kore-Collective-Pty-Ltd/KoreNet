"""KoreCard spending-controls & authorization decisioning engine.

A genuine, deterministic real-time authorization decision engine (not a
placeholder). Given a card's spending controls and an authorization request it
returns APPROVE/DECLINE with the full set of triggered decline reasons. An
authorization is a *decision* (and an available-balance hold) — it moves no
money. Clearing/settlement is a separate, gated action.

Controls evaluated:
  * per-transaction limit
  * daily velocity limit (daily spent + this amount)
  * MCC allow-list / block-list (merchant category code)
  * country allow-list / block-list (ISO alpha-2)
  * channel enablement (pos / ecom / atm / contactless)
  * currency match and available-balance sufficiency

Fail-closed: a card that is not ACTIVE, an unknown channel, or a currency
mismatch always DECLINES; unset limits mean "no numeric cap" but every other
control still applies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from money import Money, MoneyError

__all__ = ["ControlsError", "SpendingControls", "AuthorizationRequest",
           "AuthorizationContext", "Decision", "CHANNELS", "evaluate_authorization"]

CHANNELS = ("pos", "ecom", "atm", "contactless")


class ControlsError(Exception):
    """Raised on structurally invalid controls / request (fail-closed)."""


def _upper_tuple(values: Any) -> Tuple[str, ...]:
    if not values:
        return ()
    return tuple(str(v).strip().upper() for v in values if str(v).strip())


@dataclass(frozen=True)
class SpendingControls:
    currency: str
    per_transaction_limit: Optional[Money] = None
    daily_limit: Optional[Money] = None
    monthly_limit: Optional[Money] = None
    max_daily_count: Optional[int] = None
    allowed_mccs: Tuple[str, ...] = ()
    blocked_mccs: Tuple[str, ...] = ()
    allowed_countries: Tuple[str, ...] = ()
    blocked_countries: Tuple[str, ...] = ()
    channels_enabled: Dict[str, bool] = field(default_factory=lambda: {c: True for c in CHANNELS})

    @classmethod
    def from_dict(cls, d: Dict[str, Any], currency: str) -> "SpendingControls":
        # Accept both snake_case (API / operator input) and camelCase (the form
        # produced by to_dict() and persisted in the event stream) so a controls
        # dict always round-trips losslessly through storage + rehydration.
        def get(*keys: str) -> Any:
            for k in keys:
                if k in d and d[k] is not None:
                    return d[k]
            return None

        def money(*keys: str) -> Optional[Money]:
            label = keys[0]
            v = get(*keys)
            if v is None:
                return None
            m = Money.from_dict(v) if isinstance(v, dict) else Money.of(v, currency)
            if m.currency != currency:
                raise ControlsError(f"{label} currency {m.currency} != card currency {currency}")
            if m.is_negative:
                raise ControlsError(f"{label} must be non-negative")
            return m

        def count(*keys: str) -> Optional[int]:
            label = keys[0]
            v = get(*keys)
            if v is None:
                return None
            try:
                iv = int(v)
            except (TypeError, ValueError) as exc:
                raise ControlsError(f"{label} must be an integer") from exc
            if iv < 0:
                raise ControlsError(f"{label} must be non-negative")
            return iv

        channels = {c: True for c in CHANNELS}
        for c, on in (get("channels_enabled", "channelsEnabled") or {}).items():
            if c not in CHANNELS:
                raise ControlsError(f"unknown channel: {c!r}")
            channels[c] = bool(on)
        return cls(
            currency=currency,
            per_transaction_limit=money("per_transaction_limit", "perTransactionLimit"),
            daily_limit=money("daily_limit", "dailyLimit"),
            monthly_limit=money("monthly_limit", "monthlyLimit"),
            max_daily_count=count("max_daily_count", "maxDailyCount"),
            allowed_mccs=_upper_tuple(get("allowed_mccs", "allowedMccs")),
            blocked_mccs=_upper_tuple(get("blocked_mccs", "blockedMccs")),
            allowed_countries=_upper_tuple(get("allowed_countries", "allowedCountries")),
            blocked_countries=_upper_tuple(get("blocked_countries", "blockedCountries")),
            channels_enabled=channels,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "currency": self.currency,
            "perTransactionLimit": (self.per_transaction_limit.to_dict()
                                    if self.per_transaction_limit else None),
            "dailyLimit": self.daily_limit.to_dict() if self.daily_limit else None,
            "monthlyLimit": self.monthly_limit.to_dict() if self.monthly_limit else None,
            "maxDailyCount": self.max_daily_count,
            "allowedMccs": list(self.allowed_mccs),
            "blockedMccs": list(self.blocked_mccs),
            "allowedCountries": list(self.allowed_countries),
            "blockedCountries": list(self.blocked_countries),
            "channelsEnabled": dict(self.channels_enabled),
        }


@dataclass(frozen=True)
class AuthorizationRequest:
    amount: Money
    mcc: str
    country: str
    channel: str
    merchant: str = ""


@dataclass(frozen=True)
class AuthorizationContext:
    card_status: str            # must be "active" to approve
    available_balance: Money
    daily_spent: Money
    monthly_spent: Optional[Money] = None   # rolling calendar-month spend (caller-supplied)
    daily_count: int = 0                     # approved txns so far today (caller-supplied)


@dataclass(frozen=True)
class Decline:
    code: str
    detail: str

    def to_dict(self) -> Dict[str, str]:
        return {"code": self.code, "detail": self.detail}


@dataclass(frozen=True)
class Decision:
    approved: bool
    declines: Tuple[Decline, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {"approved": self.approved, "declines": [d.to_dict() for d in self.declines]}


def evaluate_authorization(controls: SpendingControls, request: AuthorizationRequest,
                           context: AuthorizationContext) -> Decision:
    """Evaluate an authorization request against the card's spending controls."""
    if not isinstance(controls, SpendingControls):
        raise ControlsError("controls must be SpendingControls")
    if request.channel not in CHANNELS:
        raise ControlsError(f"unknown channel: {request.channel!r}")
    if not request.amount.is_positive:
        raise ControlsError("authorization amount must be positive")

    d: List[Decline] = []

    # card must be active
    if context.card_status != "active":
        d.append(Decline("CARD_NOT_ACTIVE", f"card status is {context.card_status}"))

    # currency must match the card / controls currency
    if request.amount.currency != controls.currency:
        d.append(Decline("CURRENCY_MISMATCH",
                         f"txn currency {request.amount.currency} != card currency "
                         f"{controls.currency}"))
        # cannot do amount comparisons across currencies; return early on the rest
        return Decision(approved=not d, declines=tuple(d))

    # per-transaction limit
    if controls.per_transaction_limit is not None and request.amount > controls.per_transaction_limit:
        d.append(Decline("OVER_TXN_LIMIT",
                         f"amount {request.amount.to_string()} exceeds per-transaction limit "
                         f"{controls.per_transaction_limit.to_string()}"))

    # daily velocity limit
    if controls.daily_limit is not None:
        projected = context.daily_spent.add(request.amount)
        if projected > controls.daily_limit:
            d.append(Decline("OVER_DAILY_LIMIT",
                             f"daily spend would reach {projected.to_string()}, exceeding limit "
                             f"{controls.daily_limit.to_string()}"))

    # monthly velocity limit
    if controls.monthly_limit is not None:
        prior_month = context.monthly_spent or Money.zero(controls.currency)
        projected_month = prior_month.add(request.amount)
        if projected_month > controls.monthly_limit:
            d.append(Decline("OVER_MONTHLY_LIMIT",
                             f"monthly spend would reach {projected_month.to_string()}, exceeding "
                             f"limit {controls.monthly_limit.to_string()}"))

    # daily transaction-count velocity
    if controls.max_daily_count is not None and context.daily_count >= controls.max_daily_count:
        d.append(Decline("OVER_DAILY_COUNT",
                         f"daily transaction count {context.daily_count} has reached the limit "
                         f"{controls.max_daily_count}"))

    # MCC controls
    mcc = request.mcc.strip().upper()
    if mcc in controls.blocked_mccs:
        d.append(Decline("MCC_BLOCKED", f"merchant category {mcc} is blocked"))
    elif controls.allowed_mccs and mcc not in controls.allowed_mccs:
        d.append(Decline("MCC_NOT_ALLOWED", f"merchant category {mcc} is not on the allow-list"))

    # country controls
    country = request.country.strip().upper()
    if country in controls.blocked_countries:
        d.append(Decline("COUNTRY_BLOCKED", f"country {country} is blocked"))
    elif controls.allowed_countries and country not in controls.allowed_countries:
        d.append(Decline("COUNTRY_NOT_ALLOWED", f"country {country} is not on the allow-list"))

    # channel enablement
    if not controls.channels_enabled.get(request.channel, False):
        d.append(Decline("CHANNEL_DISABLED", f"channel {request.channel} is disabled"))

    # available balance sufficiency (hold, not a movement)
    try:
        if request.amount > context.available_balance:
            d.append(Decline("INSUFFICIENT_FUNDS",
                             f"amount {request.amount.to_string()} exceeds available balance "
                             f"{context.available_balance.to_string()}"))
    except MoneyError as exc:  # pragma: no cover - guarded above
        raise ControlsError(str(exc)) from exc

    return Decision(approved=not d, declines=tuple(d))
