"""Deterministic settlement & payment risk scoring (exact Decimal arithmetic).

For each pending settlement obligation:
  * Herstatt (principal) risk — when a leg settles non-PvP (correspondent) and
    there is a positive settlement-timing gap, the full sold principal is at
    risk during the window. PvP (CLS) and on-us legs carry no principal risk.
  * CLS-eligibility gap — a CLS-eligible pair with a CLS-member counterparty
    that is nonetheless settling outside CLS could eliminate Herstatt risk by
    routing to CLS.
  * Failed-trade forecast — derived deterministically from confirmation /
    affirmation state versus hours-to-cutoff.

An obligation is CRITICAL when material principal is exposed or a fail is highly
likely; AT_RISK when any single risk factor is present; OK otherwise.
SHADOW-MODE: nothing is settled, no money moves.
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .models import (
    FailBucket,
    Obligation,
    ObligationRisk,
    ObligationStatus,
    SettlementMethod,
)

_FAIL_ORDER = {FailBucket.LOW: 0, FailBucket.MEDIUM: 1, FailBucket.HIGH: 2}


def _fail_bucket(o: Obligation, settings: Settings) -> FailBucket:
    """Deterministic failed-trade forecast from confirmation state vs cutoff."""
    if o.confirmed and o.affirmed:
        return FailBucket.LOW
    if not o.confirmed and o.hours_to_pay_cutoff <= settings.fail_cutoff_hours:
        return FailBucket.HIGH
    if not o.confirmed and o.hours_to_pay_cutoff <= settings.warn_cutoff_hours:
        return FailBucket.MEDIUM
    if not o.affirmed and o.hours_to_pay_cutoff <= settings.fail_cutoff_hours:
        return FailBucket.MEDIUM
    return FailBucket.LOW


def score_obligation(o: Obligation, settings: Settings) -> ObligationRisk:
    factors: List[str] = []

    # ---- Herstatt (principal) settlement risk ----------------------------
    pvp = o.method in (SettlementMethod.CLS, SettlementMethod.ONUS)
    has_gap = o.timing_gap_hours > 0
    if not pvp and has_gap:
        herstatt_risk = True
        exposure = o.pay_amount.copy_abs()
        factors.append(
            f"principal-at-risk during {o.timing_gap_hours:g}h non-PvP window"
        )
    else:
        herstatt_risk = False
        exposure = Decimal("0")

    # ---- CLS-eligibility gap ---------------------------------------------
    cls_gap = (
        o.cls_eligible_pair
        and o.counterparty_cls_member
        and o.method != SettlementMethod.CLS
    )
    if cls_gap:
        factors.append("CLS-eligible pair settling outside CLS")
    elif o.cls_eligible_pair and not o.counterparty_cls_member:
        factors.append("CLS-eligible pair but counterparty is not a CLS member")

    # ---- Settlement-timing risk ------------------------------------------
    if has_gap and o.timing_gap_hours >= settings.timing_gap_hours:
        factors.append(f"settlement-timing gap {o.timing_gap_hours:g}h")

    # ---- Failed-trade forecast -------------------------------------------
    fail_bucket = _fail_bucket(o, settings)
    if fail_bucket == FailBucket.HIGH:
        factors.append(
            f"fail-risk HIGH: unconfirmed with {o.hours_to_pay_cutoff:g}h to cutoff"
        )
    elif fail_bucket == FailBucket.MEDIUM:
        factors.append(
            f"fail-risk MEDIUM: unaffirmed/unconfirmed near cutoff "
            f"({o.hours_to_pay_cutoff:g}h)"
        )

    # ---- Status ----------------------------------------------------------
    material = herstatt_risk and exposure >= settings.material_exposure
    if material or fail_bucket == FailBucket.HIGH:
        status = ObligationStatus.CRITICAL
    elif herstatt_risk or cls_gap or fail_bucket == FailBucket.MEDIUM or factors:
        status = ObligationStatus.AT_RISK
    else:
        status = ObligationStatus.OK

    if status == ObligationStatus.OK:
        rationale = (
            f"PvP/on-us settled ({o.method.value}), confirmed and affirmed; "
            "no principal or fail risk detected."
        )
    else:
        rationale = "; ".join(factors)

    return ObligationRisk(
        reference=o.reference,
        payCurrency=o.pay_currency,
        receiveCurrency=o.receive_currency,
        counterparty=o.counterparty,
        method=o.method,
        status=status,
        herstattExposure=str(exposure),
        herstattRisk=herstatt_risk,
        clsGap=cls_gap,
        failBucket=fail_bucket,
        riskFactors=factors,
        rationale=rationale,
    )


_STATUS_ORDER = {
    ObligationStatus.CRITICAL: 0,
    ObligationStatus.AT_RISK: 1,
    ObligationStatus.OK: 2,
}


def score_obligations(
    obligations: List[Obligation], settings: Settings
) -> List[ObligationRisk]:
    out = [score_obligation(o, settings) for o in obligations]
    out.sort(
        key=lambda r: (
            _STATUS_ORDER[r.status],
            -Decimal(r.herstatt_exposure),
            -_FAIL_ORDER[r.fail_bucket],
            r.reference,
        )
    )
    return out
