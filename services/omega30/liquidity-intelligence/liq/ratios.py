"""Liquidity Coverage Ratio (LCR) and Net Stable Funding Ratio (NSFR) proxy
calculators (exact Decimal).

These are deterministic PROXY ratios derived from the caller-supplied bucket
figures — they are NOT the full Basel III LCR/NSFR computations (no HQLA
haircuts, run-off factors or ASF/RSF weightings are applied here). They give a
first-order coverage signal for surveillance and PROPOSE-ONLY remediation.
SHADOW-MODE: this module computes and labels; it moves nothing.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .models import CurrencyBucket

_ZERO = Decimal("0")
_Q = Decimal("0.0001")
# Sentinel returned when a ratio denominator is zero (no obligation to cover →
# treated as fully covered rather than dividing by zero).
_UNBOUNDED = Decimal("999")


def compute_lcr(bucket: CurrencyBucket) -> Decimal:
    """LCR proxy = HQLA / net 30-day outflows (exact Decimal)."""

    denom = bucket.net_outflows_30d
    if denom <= _ZERO:
        return _UNBOUNDED
    return (bucket.hqla / denom).quantize(_Q)


def compute_nsfr(bucket: CurrencyBucket) -> Decimal:
    """NSFR proxy = available stable funding / required stable funding."""

    denom = bucket.required_stable_funding
    if denom <= _ZERO:
        return _UNBOUNDED
    return (bucket.available_stable_funding / denom).quantize(_Q)


def ratios_report(
    buckets: List[CurrencyBucket], lcr_floor: float, nsfr_floor: float
) -> List[dict]:
    """Read-only per-bucket LCR/NSFR proxy summary. Moves nothing."""

    lcr_floor_dec = Decimal(str(lcr_floor))
    nsfr_floor_dec = Decimal(str(nsfr_floor))
    rows: List[dict] = []
    for b in buckets:
        lcr = compute_lcr(b)
        nsfr = compute_nsfr(b)
        rows.append(
            {
                "currency": b.currency,
                "tier": b.tier,
                "hqla": str(b.hqla),
                "netOutflows30d": str(b.net_outflows_30d),
                "availableStableFunding": str(b.available_stable_funding),
                "requiredStableFunding": str(b.required_stable_funding),
                "lcr": str(lcr),
                "nsfr": str(nsfr),
                "lcrFloor": str(lcr_floor_dec),
                "nsfrFloor": str(nsfr_floor_dec),
                "lcrBreach": lcr < lcr_floor_dec,
                "nsfrBreach": nsfr < nsfr_floor_dec,
            }
        )
    rows.sort(key=lambda r: (r["lcr"], r["nsfr"], r["currency"]))
    return rows
