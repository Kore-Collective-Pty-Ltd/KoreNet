"""Deterministic liquidity risk analysis (exact Decimal arithmetic).

For each position the engine derives:
  * LCR   = HQLA / net 30-day outflows                (Basel LCR proxy)
  * NSFR  = available / required stable funding        (Basel NSFR proxy)
  * intraday headroom = opening + inflows - outflows - peak usage - buffer floor
  * HQLA shortfall     = max(net outflows - HQLA, 0)
  * funding gap        = max(required - available stable funding, 0)

A position is BREACH when any hard floor is broken (LCR < min, NSFR < min, or
intraday headroom < 0). It is WATCH when a ratio sits in the [min, warn) band or
the intraday headroom is thin (below a fraction of the buffer floor). Otherwise
HEALTHY. SHADOW-MODE: nothing is funded, drawn, or posted.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional, Tuple

from .config import Settings
from .models import LiquidityPosition, PositionFinding, PositionStatus

_Q = Decimal("0.0001")


def _ratio(numerator: Decimal, denominator: Decimal) -> Tuple[Optional[Decimal], str]:
    """Exact ratio. Returns (None, 'n/a') when the denominator is zero (no
    outflows / no required funding is not a liquidity risk)."""
    if denominator == 0:
        return None, "n/a"
    value = (numerator / denominator).quantize(_Q, rounding=ROUND_HALF_UP)
    return value, str(value)


def analyze_position(pos: LiquidityPosition, settings: Settings) -> PositionFinding:
    lcr_value, lcr_str = _ratio(pos.hqla, pos.net_outflows_30d)
    nsfr_value, nsfr_str = _ratio(
        pos.available_stable_funding, pos.required_stable_funding
    )

    intraday_headroom = (
        pos.intraday_opening_balance
        + pos.intraday_expected_inflows
        - pos.intraday_expected_outflows
        - pos.intraday_peak_usage
        - pos.buffer_floor
    )
    hqla_shortfall = max(pos.net_outflows_30d - pos.hqla, Decimal("0"))
    funding_gap = max(
        pos.required_stable_funding - pos.available_stable_funding, Decimal("0")
    )

    breaches: List[str] = []
    watches: List[str] = []

    # LCR
    if lcr_value is not None:
        if lcr_value < settings.lcr_min:
            breaches.append("LCR")
        elif lcr_value < settings.lcr_warn:
            watches.append("LCR")
    # NSFR
    if nsfr_value is not None:
        if nsfr_value < settings.nsfr_min:
            breaches.append("NSFR")
        elif nsfr_value < settings.nsfr_warn:
            watches.append("NSFR")
    # Intraday
    if intraday_headroom < 0:
        breaches.append("INTRADAY")
    elif intraday_headroom < (pos.buffer_floor * settings.intraday_warn_ratio):
        watches.append("INTRADAY")

    if breaches:
        status = PositionStatus.BREACH
    elif watches:
        status = PositionStatus.WATCH
    else:
        status = PositionStatus.HEALTHY

    bits: List[str] = []
    if "LCR" in breaches:
        bits.append(f"LCR {lcr_str} below floor {settings.lcr_min}")
    if "NSFR" in breaches:
        bits.append(f"NSFR {nsfr_str} below floor {settings.nsfr_min}")
    if "INTRADAY" in breaches:
        bits.append(f"intraday headroom {intraday_headroom} negative")
    if not breaches and watches:
        bits.append("approaching a liquidity threshold: " + ", ".join(watches))
    rationale = "; ".join(bits) if bits else "Healthy: all liquidity floors met."

    return PositionFinding(
        entity=pos.entity,
        currency=pos.currency,
        status=status,
        lcr=lcr_str,
        nsfr=nsfr_str,
        intradayHeadroom=str(intraday_headroom),
        hqlaShortfall=str(hqla_shortfall),
        fundingGap=str(funding_gap),
        breaches=breaches,
        watches=watches,
        rationale=rationale,
    )


_STATUS_ORDER = {
    PositionStatus.BREACH: 0,
    PositionStatus.WATCH: 1,
    PositionStatus.HEALTHY: 2,
}


def analyze_positions(
    positions: List[LiquidityPosition], settings: Settings
) -> List[PositionFinding]:
    out = [analyze_position(p, settings) for p in positions]
    out.sort(key=lambda f: (_STATUS_ORDER[f.status], f.entity, f.currency))
    return out
