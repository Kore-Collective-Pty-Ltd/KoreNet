"""Intraday liquidity category registry and throughput-timeline helpers.

Static, deterministic domain knowledge for Liquidity Risk Intelligence.
Provides the known intraday flow-category catalogue (wholesale, retail,
secured, intraday-credit and a generic fallback), a peak intraday-usage
calculator, and a read-only throughput-timeline projection over a set of
currency buckets. SHADOW-MODE: this module reads, orders and labels intraday
flows; it moves nothing.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .models import CurrencyBucket, Flow, FlowDirection

# Flow category codes.
WHOLESALE = "WHOLESALE"
RETAIL = "RETAIL"
SECURED = "SECURED"
INTRADAY_CREDIT = "INTRADAY_CREDIT"
GENERIC = "GENERIC"

# Known category code -> human-readable label. Unknown codes fall back to the
# GENERIC treatment; the service still times and scores them.
KNOWN_CATEGORIES: Dict[str, str] = {
    WHOLESALE: "Wholesale / interbank flow",
    RETAIL: "Retail / deposit flow",
    SECURED: "Secured funding (repo / collateralised)",
    INTRADAY_CREDIT: "Intraday credit line drawdown",
    GENERIC: "Generic liquidity flow",
}

_ZERO = Decimal("0")


def is_known(code: str) -> bool:
    return code in KNOWN_CATEGORIES


def category_label(code: str) -> str:
    return KNOWN_CATEGORIES.get(code, KNOWN_CATEGORIES[GENERIC])


def _effective_hour(flow: Flow) -> int:
    return flow.settled_hour if flow.settled_hour is not None else flow.expected_hour


def _signed_amount(flow: Flow) -> Decimal:
    # Inflows add liquidity; outflows and reserved obligations consume it.
    if flow.direction == FlowDirection.INFLOW:
        return flow.amount
    return -flow.amount


def peak_usage(flows: List[Flow]) -> Decimal:
    """Deepest intraday liquidity drawdown (peak usage) across the flow window.

    Runs the intraday net position from zero, hour-ordered, and returns the
    magnitude of the largest negative dip (>= 0). Zero if the position never
    goes negative.
    """

    ordered = sorted(flows, key=lambda f: (_effective_hour(f), f.id))
    position = _ZERO
    peak = _ZERO
    for f in ordered:
        position += _signed_amount(f)
        if position < _ZERO and -position > peak:
            peak = -position
    return peak


def build_timeline(buckets: List[CurrencyBucket]) -> List[dict]:
    """Read-only intraday throughput timeline.

    Flattens every flow across the supplied buckets into hour-ordered rows with
    the running post-flow buffer position (opening buffer + cumulative signed
    flow) and a deterministic ``late`` flag. Moves nothing.
    """

    rows: List[dict] = []
    for b in buckets:
        position = b.opening_buffer
        for f in sorted(b.flows, key=lambda x: (_effective_hour(x), x.id)):
            position += _signed_amount(f)
            late = f.settled_hour is not None and f.settled_hour > f.expected_hour
            rows.append(
                {
                    "currency": b.currency,
                    "flowId": f.id,
                    "category": f.category,
                    "categoryLabel": category_label(f.category),
                    "direction": f.direction.value,
                    "venue": f.venue,
                    "amount": str(f.amount),
                    "expectedHour": f.expected_hour,
                    "settledHour": f.settled_hour,
                    "runningBuffer": str(position),
                    "late": late,
                    "reserved": f.direction == FlowDirection.RESERVED,
                }
            )
    rows.sort(
        key=lambda r: (
            r["currency"],
            r["settledHour"] if r["settledHour"] is not None else r["expectedHour"],
        )
    )
    return rows
