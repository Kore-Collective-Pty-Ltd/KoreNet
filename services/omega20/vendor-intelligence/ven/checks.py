"""Deterministic licensing & vendor-spend checks (exact Decimal scoring).

Each license is scored across five dimensions — renewal, utilisation,
rightsizing, spend, contract — each producing a score in [0,1] and a
PASS/WARN/FAIL status. The overall license score is the mean of the five
dimension scores; the license status is derived from that overall score AND any
hard contract failure (a missing required entitlement always fails the license).
Spend arithmetic is Decimal-exact and currency-aware (never float drift).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    ContractRisk,
    DimensionResult,
    DimensionStatus,
    Entitlement,
    ExpectedEntitlement,
    License,
    LicenseAssessment,
    LicenseStatus,
)

_R4 = Decimal("0.0001")
_CENTS = Decimal("0.01")
_ONE = Decimal("1")
_ZERO = Decimal("0")
_HALF = Decimal("0.5")


def _clamp01(value: Decimal) -> Decimal:
    if value < _ZERO:
        return _ZERO
    if value > _ONE:
        return _ONE
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _pct(value: Decimal) -> str:
    return f"{(value * 100).quantize(Decimal('0.1'))}%"


def _money(value: Decimal, currency: str) -> str:
    return f"{currency} {value.quantize(_CENTS, rounding=ROUND_HALF_UP)}"


def _renewal(lic: License, settings: Settings) -> DimensionResult:
    window = (
        lic.renewal_review_window_days or settings.default_renewal_review_window_days
    )
    days = max(0, lic.renewal_in_days)
    if window <= 0:
        score = _ONE
    elif days >= window:
        score = _ONE
    else:
        # Linear urgency: the closer the renewal, the lower the score.
        score = _clamp01(Decimal(days) / Decimal(window))
    if score >= _ONE:
        status = DimensionStatus.PASS
        rationale = f"Renewal in {days} days, outside the {window}-day review window."
    elif score > _HALF:
        status = DimensionStatus.WARN
        rationale = f"Renewal in {days} days, inside the {window}-day review window."
    else:
        status = DimensionStatus.FAIL
        rationale = (
            f"Renewal imminent: {days} days out vs a {window}-day review window."
        )
    return DimensionResult(
        dimension="renewal", score=score, status=status, rationale=rationale
    )


def _utilisation(lic: License, settings: Settings) -> DimensionResult:
    purchased = lic.seats_purchased
    if purchased <= 0:
        return DimensionResult(
            dimension="utilisation",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No seats purchased; utilisation not assessable.",
        )
    active = max(0, lic.seats_active)
    ratio = (Decimal(active) / Decimal(purchased)).quantize(_R4, rounding=ROUND_HALF_UP)
    score = _clamp01(ratio)
    waste = _clamp01(_ONE - ratio)
    ceiling = Decimal(str(settings.underutilisation_ceiling))
    warn = Decimal(str(settings.underutilisation_warn))
    if waste >= ceiling:
        status = DimensionStatus.FAIL
        rationale = (
            f"{active}/{purchased} seats active; {_pct(waste)} idle at/above the "
            f"{_pct(ceiling)} ceiling."
        )
    elif waste >= warn:
        status = DimensionStatus.WARN
        rationale = f"{active}/{purchased} seats active; {_pct(waste)} idle."
    else:
        status = DimensionStatus.PASS
        rationale = f"{active}/{purchased} seats active; utilisation healthy."
    return DimensionResult(
        dimension="utilisation", score=score, status=status, rationale=rationale
    )


def _rightsizing(lic: License, settings: Settings) -> DimensionResult:
    needed = lic.seats_needed
    if needed <= 0:
        return DimensionResult(
            dimension="rightsizing",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No needed-seat baseline; rightsizing not assessable.",
        )
    deviation = (
        abs(Decimal(lic.seats_purchased) - Decimal(needed)) / Decimal(needed)
    ).quantize(_R4, rounding=ROUND_HALF_UP)
    score = _clamp01(_ONE - deviation)
    tolerance = Decimal(str(settings.rightsizing_tolerance))
    direction = "over" if lic.seats_purchased > needed else "under"
    if deviation >= tolerance:
        status = DimensionStatus.FAIL
        rationale = (
            f"{lic.seats_purchased} seats vs {needed} needed — {_pct(deviation)} "
            f"{direction}-provisioned (tolerance {_pct(tolerance)})."
        )
    elif deviation >= tolerance / Decimal("2"):
        status = DimensionStatus.WARN
        rationale = (
            f"{lic.seats_purchased} seats vs {needed} needed — {_pct(deviation)} "
            f"{direction}-provisioned."
        )
    else:
        status = DimensionStatus.PASS
        rationale = (
            f"{lic.seats_purchased} seats vs {needed} needed — within tolerance."
        )
    return DimensionResult(
        dimension="rightsizing", score=score, status=status, rationale=rationale
    )


def _spend(lic: License, settings: Settings) -> DimensionResult:
    purchased = lic.seats_purchased
    if purchased <= 0 or lic.unit_cost <= _ZERO:
        return DimensionResult(
            dimension="spend",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No committed spend; spend efficiency not assessable.",
        )
    if lic.billing_period.strip().lower() == "annual":
        monthly_unit = (lic.unit_cost / Decimal("12")).quantize(
            _CENTS, rounding=ROUND_HALF_UP
        )
    else:
        monthly_unit = lic.unit_cost
    unused = max(0, purchased - max(lic.seats_active, lic.seats_needed))
    wasted_monthly = (monthly_unit * Decimal(unused)).quantize(
        _CENTS, rounding=ROUND_HALF_UP
    )
    total_monthly = monthly_unit * Decimal(purchased)
    if total_monthly <= _ZERO:
        waste_fraction = _ZERO
    else:
        waste_fraction = (wasted_monthly / total_monthly).quantize(
            _R4, rounding=ROUND_HALF_UP
        )
    score = _clamp01(_ONE - waste_fraction)
    ceiling_money = Decimal(str(settings.monthly_waste_ceiling))
    fraction_ceiling = Decimal(str(settings.spend_waste_fraction_ceiling))
    cur = lic.currency
    if wasted_monthly >= ceiling_money or waste_fraction >= fraction_ceiling:
        status = DimensionStatus.FAIL
        rationale = (
            f"{_money(wasted_monthly, cur)}/mo wasted on {unused} idle seats "
            f"({_pct(waste_fraction)} of {_money(total_monthly, cur)}/mo)."
        )
    elif waste_fraction > _ZERO:
        status = DimensionStatus.WARN
        rationale = (
            f"{_money(wasted_monthly, cur)}/mo on {unused} idle seats "
            f"({_pct(waste_fraction)} of spend)."
        )
    else:
        status = DimensionStatus.PASS
        rationale = f"No wasted spend on '{lic.name}'."
    return DimensionResult(
        dimension="spend", score=score, status=status, rationale=rationale
    )


def detect_contract_risk(
    entitlements: List[Entitlement], expected: List[ExpectedEntitlement]
) -> ContractRisk:
    actual = {e.name: e for e in entitlements}
    want = {e.name: e for e in expected}
    missing_required = sorted(
        name for name, e in want.items() if e.required and name not in actual
    )
    tier_changed = sorted(
        f"{name}:{want[name].tier}->{actual[name].tier}"
        for name in actual
        if name in want
        and want[name].tier != "unknown"
        and want[name].tier != actual[name].tier
    )
    added = sorted(name for name in actual if name not in want)
    locked_waste = sorted(
        name for name, e in actual.items() if e.locked and name not in want
    )
    return ContractRisk(
        missingRequired=missing_required,
        tierChanged=tier_changed,
        added=added,
        lockedWaste=locked_waste,
    )


def _contract(lic: License) -> Tuple[DimensionResult, ContractRisk]:
    risk = detect_contract_risk(lic.entitlements, lic.expected_entitlements)
    if not lic.expected_entitlements:
        result = DimensionResult(
            dimension="contract",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No expected entitlements declared; contract not assessable.",
        )
        return result, risk
    if risk.missing_required:
        result = DimensionResult(
            dimension="contract",
            score=_ZERO,
            status=DimensionStatus.FAIL,
            rationale=(
                "Missing required entitlement(s): " + ", ".join(risk.missing_required)
            ),
        )
    elif risk.tier_changed:
        result = DimensionResult(
            dimension="contract",
            score=_HALF,
            status=DimensionStatus.FAIL,
            rationale="Entitlement tier change(s): " + ", ".join(risk.tier_changed),
        )
    elif risk.locked_waste:
        result = DimensionResult(
            dimension="contract",
            score=Decimal("0.6"),
            status=DimensionStatus.FAIL,
            rationale=(
                "Paid-but-unrequired locked entitlement(s): "
                + ", ".join(risk.locked_waste)
            ),
        )
    elif risk.added:
        result = DimensionResult(
            dimension="contract",
            score=Decimal("0.8"),
            status=DimensionStatus.WARN,
            rationale="Unexpected entitlement(s): " + ", ".join(risk.added),
        )
    else:
        result = DimensionResult(
            dimension="contract",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="Entitlements match the declared contract.",
        )
    return result, risk


def score_license(lic: License, settings: Settings) -> LicenseAssessment:
    renewal = _renewal(lic, settings)
    utilisation = _utilisation(lic, settings)
    rightsizing = _rightsizing(lic, settings)
    spend = _spend(lic, settings)
    contract, risk = _contract(lic)

    dims = [renewal, utilisation, rightsizing, spend, contract]
    overall = (sum((r.score for r in dims), _ZERO) / Decimal(len(dims))).quantize(
        _R4, rounding=ROUND_HALF_UP
    )

    fail_score = Decimal(str(settings.license_fail_score))
    warn_score = Decimal(str(settings.license_warn_score))
    hard_fail = any(r.status == DimensionStatus.FAIL for r in dims)
    if overall <= fail_score or risk.missing_required:
        status = LicenseStatus.FAILING
    elif overall <= warn_score or hard_fail:
        status = LicenseStatus.DEGRADED
    else:
        status = LicenseStatus.HEALTHY

    return LicenseAssessment(
        vendor=lic.vendor,
        name=lic.name,
        currency=lic.currency,
        licenseScore=overall,
        status=status,
        renewal=renewal,
        utilisation=utilisation,
        rightsizing=rightsizing,
        spend=spend,
        contract=contract,
        contractRisk=risk,
    )


def score_licenses(
    licenses: List[License], settings: Settings
) -> List[LicenseAssessment]:
    out = [score_license(lic, settings) for lic in licenses]
    out.sort(key=lambda a: a.license_score)
    return out
