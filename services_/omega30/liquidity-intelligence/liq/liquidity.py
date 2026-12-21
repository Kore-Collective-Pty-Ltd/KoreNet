"""Deterministic liquidity-risk assessment (exact-decimal, no float).

Given a :class:`~liq.models.LiquiditySnapshot`, compute per-position Basel-style
liquidity proxies (LCR, NSFR), intraday-buffer utilisation and funding gap, and
derive an OK / AT_RISK / BREACH status. Pure functions, no side effects.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from .config import Settings
from .models import (
    LiquidityPosition,
    PositionAssessment,
    PositionStatus,
    Severity,
    SignalHit,
)

_RATIO_Q = Decimal("0.0001")


def _ratio(numer: Decimal, denom: Decimal) -> Optional[Decimal]:
    if denom is None or denom <= 0:
        return None
    return (numer / denom).quantize(_RATIO_Q, rounding=ROUND_HALF_UP)


def assess_position(pos: LiquidityPosition, settings: Settings) -> PositionAssessment:
    signals: List[SignalHit] = []
    reasons: List[str] = []

    lcr = _ratio(pos.hqla, pos.net_outflows_30d)
    nsfr = _ratio(pos.available_stable_funding, pos.required_stable_funding)
    intraday = _ratio(pos.intraday_projected_peak, pos.intraday_buffer)
    funding_gap = pos.required_stable_funding - pos.available_stable_funding

    lcr_min = Decimal(str(settings.lcr_min))
    nsfr_min = Decimal(str(settings.nsfr_min))
    band = Decimal("1") + Decimal(str(settings.warn_band))
    intraday_warn = Decimal(str(settings.intraday_warn_fraction))

    breach = False
    at_risk = False

    # ---- LCR ----
    if lcr is not None:
        if lcr < lcr_min:
            breach = True
            signals.append(
                SignalHit(signal="LCR_BREACH", detail=f"LCR {lcr} < {lcr_min}")
            )
        elif lcr < lcr_min * band:
            at_risk = True
            signals.append(
                SignalHit(signal="LCR_AT_RISK", detail=f"LCR {lcr} < {lcr_min * band}")
            )

    # ---- NSFR ----
    if nsfr is not None:
        if nsfr < nsfr_min:
            breach = True
            signals.append(
                SignalHit(signal="NSFR_BREACH", detail=f"NSFR {nsfr} < {nsfr_min}")
            )
        elif nsfr < nsfr_min * band:
            at_risk = True
            signals.append(
                SignalHit(
                    signal="NSFR_AT_RISK", detail=f"NSFR {nsfr} < {nsfr_min * band}"
                )
            )

    # ---- Intraday buffer ----
    if intraday is not None:
        if intraday > Decimal("1"):
            breach = True
            signals.append(
                SignalHit(
                    signal="INTRADAY_BREACH",
                    detail=f"projected peak exceeds buffer (utilisation {intraday})",
                )
            )
        elif intraday >= intraday_warn:
            at_risk = True
            signals.append(
                SignalHit(
                    signal="INTRADAY_AT_RISK",
                    detail=f"intraday utilisation {intraday} >= {intraday_warn}",
                )
            )

    if breach:
        status = PositionStatus.BREACH
        severity = Severity.CRITICAL
    elif at_risk:
        status = PositionStatus.AT_RISK
        severity = Severity.WARNING
    else:
        status = PositionStatus.OK
        severity = Severity.OK

    if signals:
        reasons.extend(s.detail for s in signals)
    else:
        reasons.append("LCR/NSFR above minima and intraday buffer within tolerance")
    if funding_gap > 0:
        reasons.append(f"funding gap {funding_gap} (RSF > ASF)")

    return PositionAssessment(
        entity=pos.entity,
        currency=pos.currency,
        status=status,
        severity=severity,
        lcr=lcr,
        nsfr=nsfr,
        intradayUtilisation=intraday,
        fundingGap=funding_gap,
        signals=signals,
        reasons=reasons,
    )


def assess_positions(
    positions: List[LiquidityPosition], settings: Settings
) -> List[PositionAssessment]:
    return [assess_position(p, settings) for p in positions]
