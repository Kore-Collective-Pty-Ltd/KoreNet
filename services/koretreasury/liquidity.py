"""KoreTreasury liquidity engine — real cash & liquidity math, no stubs.

Pure, deterministic, exact-``Decimal`` functions used by the treasury domain:

  * ``net_position`` — sum of inflows minus sum of outflows for a single currency.
  * ``assess_buffer`` — compares an available balance against a target buffer and a
    hard minimum, returning a structured liquidity status plus the surplus or the
    shortfall (the exact amount to sweep in / out to reach target).
  * ``coverage_ratio`` — available / required expressed as an exact Decimal ratio.
  * ``bucket_forecast`` — nets dated cash flows into horizon buckets and reports
    the running (cumulative) closing position per bucket.

No IEEE-754 float anywhere; every amount is ``Money``. Ratios are ``Decimal``.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Sequence, Tuple

from money import Money

__all__ = [
    "LiquidityError",
    "net_position",
    "assess_buffer",
    "coverage_ratio",
    "bucket_forecast",
]


class LiquidityError(Exception):
    """Raised on any invalid liquidity computation (fail-closed)."""


def _same_currency(items: Sequence[Money], currency: str) -> None:
    for m in items:
        if not isinstance(m, Money):
            raise LiquidityError("all flows must be Money")
        if m.currency != currency:
            raise LiquidityError(f"currency mismatch: {m.currency} vs {currency}")


def net_position(
    inflows: Sequence[Money], outflows: Sequence[Money], currency: str
) -> Money:
    """Net cash position = Σ inflows − Σ outflows (exact, single currency)."""
    _same_currency(list(inflows) + list(outflows), currency)
    total = Money.zero(currency)
    for m in inflows:
        total = total.add(m)
    for m in outflows:
        total = total.subtract(m)
    return total


def assess_buffer(
    available: Money, target_buffer: Money, minimum: Money
) -> Dict[str, object]:
    """Assess an available balance against target/minimum liquidity buffers.

    Returns a status and the exact remediation amount:
      * status ``BREACH``  — available < minimum (deficit = target − available)
      * status ``BELOW_TARGET`` — minimum ≤ available < target (top_up = target − available)
      * status ``AT_TARGET`` — available == target
      * status ``SURPLUS`` — available > target (sweepable = available − target)
    """
    if not (available.currency == target_buffer.currency == minimum.currency):
        raise LiquidityError(
            "available, target_buffer and minimum must share a currency"
        )
    if minimum.is_negative or target_buffer.is_negative:
        raise LiquidityError("buffers must be non-negative")
    if minimum > target_buffer:
        raise LiquidityError("minimum cannot exceed target buffer")
    cur = available.currency
    zero = Money.zero(cur)
    if available < minimum:
        return {
            "status": "BREACH",
            "deficit": target_buffer.subtract(available),
            "sweepable": zero,
        }
    if available < target_buffer:
        return {
            "status": "BELOW_TARGET",
            "topUp": target_buffer.subtract(available),
            "sweepable": zero,
        }
    if available == target_buffer:
        return {"status": "AT_TARGET", "sweepable": zero}
    return {"status": "SURPLUS", "sweepable": available.subtract(target_buffer)}


def coverage_ratio(available: Money, required: Money, *, scale: int = 6) -> Decimal:
    """available / required as an exact Decimal (fail-closed on required <= 0)."""
    if available.currency != required.currency:
        raise LiquidityError("coverage requires a single currency")
    if not required.is_positive:
        raise LiquidityError("required must be strictly positive")
    quant = Decimal(1).scaleb(-scale)
    return (available.amount / required.amount).quantize(quant, rounding=ROUND_HALF_UP)


def bucket_forecast(
    opening: Money, flows: Sequence[Tuple[date, Money]], bucket_edges: Sequence[date]
) -> List[Dict[str, object]]:
    """Net dated flows into ascending horizon buckets and report closing positions.

    ``bucket_edges`` are inclusive upper bounds in ascending order; a final
    open-ended bucket captures anything after the last edge. The closing position
    is cumulative (running balance) starting from ``opening``.
    """
    cur = opening.currency
    edges = list(bucket_edges)
    if any(edges[i] >= edges[i + 1] for i in range(len(edges) - 1)):
        raise LiquidityError("bucket_edges must be strictly ascending")
    _same_currency([m for _, m in flows], cur)

    labels: List[str] = [f"<= {e.isoformat()}" for e in edges] + ["later"]
    net = [Money.zero(cur) for _ in labels]
    for when, amount in flows:
        idx = len(edges)
        for i, edge in enumerate(edges):
            if when <= edge:
                idx = i
                break
        net[idx] = net[idx].add(amount)

    out: List[Dict[str, object]] = []
    running = opening
    for label, delta in zip(labels, net):
        running = running.add(delta)
        out.append(
            {"bucket": label, "net": delta.to_dict(), "closing": running.to_dict()}
        )
    return out
