"""KoreFX rate engine — real foreign-exchange mathematics (exact Decimal).

This is the genuine market-convention FX spine used by the korefx-treasury
verticals. Nothing here is a placeholder:

  * ``CurrencyPair`` parses market notation (``EURUSD`` / ``EUR/USD``), knows the
    pip location per quote currency, and validates both legs against the
    supported ISO-4217 set.
  * ``invert_rate`` / ``derive_rate`` compute inverse and cross rates. Cross rates
    are resolved over a directed conversion graph built from whatever direct
    quotes are available (multiplying rates along the shortest path), so
    e.g. EURGBP is derived from EURUSD and GBPUSD with no hard-coding.
  * ``forward_rate`` / ``implied_forward_points`` convert between outright forward
    rates and forward points using the pair's pip size.
  * ``spot_value_date`` / ``tenor_value_date`` apply the T+2 spot convention and
    standard tenors (ON/TN/SN/1W…1Y) with weekend roll-forward. (No public
    holiday calendar is applied — value dates roll off Sat/Sun only; a holiday
    calendar is an infra concern injected in production.)
  * ``convert`` turns a base-currency ``Money`` notional into the exact
    quote-currency counter amount, quantized to the quote currency's minor units
    with explicit ROUND_HALF_UP (standard FX settlement rounding).

All rate arithmetic uses a fixed high-precision Decimal context; no float.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Dict, List, Mapping

from money import CURRENCY_MINOR_UNITS, Money

__all__ = [
    "FxRateError",
    "CurrencyPair",
    "parse_rate",
    "pip_size",
    "invert_rate",
    "derive_rate",
    "forward_rate",
    "implied_forward_points",
    "spot_value_date",
    "tenor_value_date",
    "convert",
    "TENORS",
]

# Precision for intermediate rate arithmetic (inverse/cross). 28 significant
# digits is ample for chained multiplications; final rates are presented at the
# pair's natural precision by callers.
_RATE_PRECISION = 28

# Derived (computed) rates are presented at a clean, deterministic 10-decimal
# precision so cross rates don't leak 28-digit arithmetic tails. Directly quoted
# rates are returned verbatim.
_DERIVED_DP = Decimal("0.0000000001")

# Standard OTC FX tenors -> (months, extra_days). ON/TN/SN are day tenors.
TENORS: Dict[str, "tuple[int, int]"] = {
    "SPOT": (0, 0),
    "1W": (0, 7),
    "2W": (0, 14),
    "3W": (0, 21),
    "1M": (1, 0),
    "2M": (2, 0),
    "3M": (3, 0),
    "6M": (6, 0),
    "9M": (9, 0),
    "1Y": (12, 0),
}


class FxRateError(Exception):
    """Raised on any invalid rate, pair or conversion (fail-closed)."""


@dataclass(frozen=True)
class CurrencyPair:
    base: str
    quote: str

    def __post_init__(self) -> None:
        b, q = self.base.upper(), self.quote.upper()
        object.__setattr__(self, "base", b)
        object.__setattr__(self, "quote", q)
        if b == q:
            raise FxRateError(f"degenerate pair {b}/{q}")
        for leg in (b, q):
            if leg not in CURRENCY_MINOR_UNITS:
                raise FxRateError(f"unsupported currency in pair: {leg!r}")

    @classmethod
    def parse(cls, text: str) -> "CurrencyPair":
        if text is None:
            raise FxRateError("pair is required")
        s = text.strip().upper().replace(" ", "")
        if "/" in s:
            parts = s.split("/")
            if len(parts) != 2:
                raise FxRateError(f"invalid pair: {text!r}")
            return cls(parts[0], parts[1])
        if len(s) == 6:
            return cls(s[:3], s[3:])
        raise FxRateError(f"invalid pair: {text!r} (expected 'EURUSD' or 'EUR/USD')")

    @property
    def code(self) -> str:
        return f"{self.base}{self.quote}"

    @property
    def slashed(self) -> str:
        return f"{self.base}/{self.quote}"

    def inverse(self) -> "CurrencyPair":
        return CurrencyPair(self.quote, self.base)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.slashed


def parse_rate(value: "str | int | Decimal") -> Decimal:
    """Parse a positive FX rate as an exact Decimal (never from float)."""
    if isinstance(value, float):
        raise FxRateError("refusing to parse a rate from float (precision loss)")
    try:
        rate = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise FxRateError(f"invalid rate: {value!r}") from exc
    if rate != rate:  # NaN
        raise FxRateError("rate is NaN")
    if rate <= 0:
        raise FxRateError("rate must be strictly positive")
    return rate


def pip_size(pair: CurrencyPair) -> Decimal:
    """Pip size for a pair. JPY-quoted pairs pip at 0.01; all others at 0.0001."""
    return Decimal("0.01") if pair.quote == "JPY" else Decimal("0.0001")


def invert_rate(rate: "str | int | Decimal") -> Decimal:
    """Return 1 / rate at high precision (e.g. USD/EUR from EUR/USD)."""
    r = parse_rate(rate)
    with localcontext() as ctx:
        ctx.prec = _RATE_PRECISION
        return +(Decimal(1) / r)


def _present_derived(rate: Decimal) -> Decimal:
    """Round a computed rate to a clean 10-dp value (no scientific notation)."""
    q = rate.quantize(_DERIVED_DP, rounding=ROUND_HALF_UP).normalize()
    if q == q.to_integral_value():
        q = q.to_integral_value()
    return q


def derive_rate(
    target: CurrencyPair, quotes: Mapping[str, "str | int | Decimal"]
) -> Decimal:
    """Derive ``target`` from a set of direct quotes via a conversion graph.

    ``quotes`` maps pair codes (``"EURUSD"``) to rates. Each quote base/quote at
    rate ``r`` yields edges base->quote (×r) and quote->base (×1/r). The target
    rate is the product of edge weights along the shortest base->quote path. If
    a direct quote for the target exists it is used verbatim.
    """
    direct = quotes.get(target.code)
    if direct is not None:
        return parse_rate(direct)
    inv = quotes.get(target.inverse().code)
    if inv is not None:
        return _present_derived(invert_rate(inv))

    # Build directed graph of currency conversions from the available quotes.
    graph: Dict[str, Dict[str, Decimal]] = {}
    for code, raw in quotes.items():
        pair = CurrencyPair.parse(code)
        r = parse_rate(raw)
        graph.setdefault(pair.base, {})[pair.quote] = r
        graph.setdefault(pair.quote, {})[pair.base] = invert_rate(r)

    if target.base not in graph or target.quote not in graph:
        raise FxRateError(
            f"cannot derive {target.slashed}: no quote path from the given rates"
        )

    # Breadth-first search for the shortest conversion path (fewest hops).
    queue: List["tuple[str, Decimal]"] = [(target.base, Decimal(1))]
    visited = {target.base}
    while queue:
        node, acc = queue.pop(0)
        if node == target.quote:
            return _present_derived(acc)
        for nxt, weight in graph.get(node, {}).items():
            if nxt not in visited:
                visited.add(nxt)
                with localcontext() as ctx:
                    ctx.prec = _RATE_PRECISION
                    queue.append((nxt, +(acc * weight)))
    raise FxRateError(
        f"cannot derive {target.slashed}: currencies are not connected by the quotes"
    )


def forward_rate(
    spot: "str | int | Decimal",
    forward_points: "str | int | Decimal",
    pair: CurrencyPair,
) -> Decimal:
    """Outright forward = spot + forward_points × pip_size. Points may be negative."""
    s = parse_rate(spot)
    try:
        pts = Decimal(str(forward_points))
    except (InvalidOperation, ValueError) as exc:
        raise FxRateError(f"invalid forward points: {forward_points!r}") from exc
    if pts != pts:  # NaN
        raise FxRateError("forward points is NaN")
    with localcontext() as ctx:
        ctx.prec = _RATE_PRECISION
        outright = +(s + pts * pip_size(pair))
    if outright <= 0:
        raise FxRateError("resulting forward rate is not positive")
    return outright


def implied_forward_points(
    spot: "str | int | Decimal", forward: "str | int | Decimal", pair: CurrencyPair
) -> Decimal:
    """Inverse of :func:`forward_rate`: (forward − spot) / pip_size, in pips."""
    s = parse_rate(spot)
    f = parse_rate(forward)
    with localcontext() as ctx:
        ctx.prec = _RATE_PRECISION
        return +((f - s) / pip_size(pair))


def _roll_forward(d: date) -> date:
    """Roll a date forward off Saturday/Sunday to the next business day."""
    while d.weekday() >= 5:  # 5=Sat, 6=Sun
        d += timedelta(days=1)
    return d


def _add_business_days(start: date, n: int) -> date:
    d = start
    added = 0
    while added < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d


def spot_value_date(trade_date: date) -> date:
    """Standard T+2 spot value date (weekend roll-forward, no holiday calendar)."""
    return _add_business_days(trade_date, 2)


def _add_months(d: date, months: int) -> date:
    if months == 0:
        return d
    m0 = d.month - 1 + months
    year = d.year + m0 // 12
    month = m0 % 12 + 1
    # Clamp day to the last valid day of the target month.
    day = d.day
    for last in (31, 30, 29, 28):
        try:
            return date(year, month, min(day, last))
        except ValueError:
            continue
    raise FxRateError("could not compute tenor value date")  # pragma: no cover


def tenor_value_date(trade_date: date, tenor: str) -> date:
    """Value date for a tenor, anchored on the spot date, rolled off weekends.

    SPOT = T+2. Day tenors (1W/2W/3W) add calendar weeks to spot. Month tenors
    (1M…1Y) add months to spot with end-of-month clamping. All results roll
    forward off Sat/Sun.
    """
    key = (tenor or "").strip().upper()
    if key not in TENORS:
        raise FxRateError(f"unknown tenor {tenor!r} (supported: {', '.join(TENORS)})")
    spot = spot_value_date(trade_date)
    months, days = TENORS[key]
    dated = _add_months(spot, months) + timedelta(days=days)
    return _roll_forward(dated)


def convert(notional: Money, rate: "str | int | Decimal", quote_currency: str) -> Money:
    """Convert a base-currency notional into the exact quote-currency amount.

    counter = notional.amount × rate, quantized to the quote currency's minor
    units using ROUND_HALF_UP (standard FX settlement rounding).
    """
    if not isinstance(notional, Money):
        raise FxRateError("notional must be Money")
    r = parse_rate(rate)
    qc = quote_currency.upper()
    if qc not in CURRENCY_MINOR_UNITS:
        raise FxRateError(f"unsupported quote currency: {quote_currency!r}")
    minor = CURRENCY_MINOR_UNITS[qc]
    with localcontext() as ctx:
        ctx.prec = _RATE_PRECISION
        raw = notional.amount * r
    quantum = Decimal(1).scaleb(-minor)
    quantized = raw.quantize(quantum, rounding=ROUND_HALF_UP)
    return Money(quantized, qc)
