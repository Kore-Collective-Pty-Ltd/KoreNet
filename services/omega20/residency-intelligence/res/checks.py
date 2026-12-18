"""Deterministic data-residency / sovereignty checks (exact Decimal scoring).

Each asset is scored across four dimensions — residency (region-of-record),
boundary (out-of-boundary replication), cross-border (flow destinations) and
policy (residency-policy coverage). Each dimension produces a score in [0,1]
and a PASS/WARN/FAIL status; the overall sovereignty score is the mean of the
four dimension scores. The asset status is derived from hard violations
(region-of-record outside the allowed set, out-of-boundary replication,
cross-border flows, or an enforced policy gap) and soft warnings (an
unenforced policy gap, or a residency-requiring asset with no pinned
region-of-record).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import (
    AssetResidency,
    AssetStatus,
    DataAsset,
    DimensionResult,
    DimensionStatus,
)

_R4 = Decimal("0.0001")
_ONE = Decimal("1")
_HALF = Decimal("0.5")
_ZERO = Decimal("0")


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _requires_residency(asset: DataAsset, settings: Settings) -> bool:
    return asset.classification.upper() in settings.classifications_requiring_residency


def _residency_dimension(
    asset: DataAsset,
    allowed: set,
    requires: bool,
    ror_violation: bool,
) -> DimensionResult:
    if ror_violation:
        return DimensionResult(
            dimension="residency",
            score=_ZERO,
            status=DimensionStatus.FAIL,
            rationale=(
                f"region-of-record '{asset.region_of_record}' is outside the "
                "allowed set."
            ),
        )
    if requires and not asset.region_of_record:
        return DimensionResult(
            dimension="residency",
            score=_HALF,
            status=DimensionStatus.WARN,
            rationale=(f"{asset.classification} asset has no pinned region-of-record."),
        )
    if asset.region_of_record and allowed:
        return DimensionResult(
            dimension="residency",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale=(
                f"region-of-record '{asset.region_of_record}' inside the "
                "allowed set."
            ),
        )
    return DimensionResult(
        dimension="residency",
        score=_ONE,
        status=DimensionStatus.PASS,
        rationale="Region-of-record posture within policy.",
    )


def _boundary_dimension(
    asset: DataAsset, allowed: set, out_of_boundary: List[str]
) -> DimensionResult:
    if not allowed or not asset.actual_regions:
        return DimensionResult(
            dimension="boundary",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No boundary declared; replication boundary not assessable.",
        )
    if out_of_boundary:
        fraction = Decimal(len(out_of_boundary)) / Decimal(len(asset.actual_regions))
        score = _q4(_ONE - fraction)
        return DimensionResult(
            dimension="boundary",
            score=score,
            status=DimensionStatus.FAIL,
            rationale="Data replicated outside boundary: " + ", ".join(out_of_boundary),
        )
    return DimensionResult(
        dimension="boundary",
        score=_ONE,
        status=DimensionStatus.PASS,
        rationale="All replicas inside the allowed boundary.",
    )


def _cross_border_dimension(
    asset: DataAsset, allowed: set, cross_border: List[str]
) -> DimensionResult:
    if not allowed or not asset.cross_border_flows:
        return DimensionResult(
            dimension="crossBorder",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No cross-border flows declared; not assessable.",
        )
    if cross_border:
        fraction = Decimal(len(cross_border)) / Decimal(len(asset.cross_border_flows))
        score = _q4(_ONE - fraction)
        return DimensionResult(
            dimension="crossBorder",
            score=score,
            status=DimensionStatus.FAIL,
            rationale="Cross-border flow(s) to: " + ", ".join(cross_border),
        )
    return DimensionResult(
        dimension="crossBorder",
        score=_ONE,
        status=DimensionStatus.PASS,
        rationale="All flows inside the allowed boundary.",
    )


def _policy_dimension(
    asset: DataAsset,
    requires: bool,
    policy_present: bool,
    policy_gap: bool,
    settings: Settings,
) -> DimensionResult:
    if not requires or policy_present:
        return DimensionResult(
            dimension="policy",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale=(
                "Residency policy attached."
                if policy_present
                else "Residency policy not required for this classification."
            ),
        )
    if policy_gap and settings.require_policy:
        return DimensionResult(
            dimension="policy",
            score=_ZERO,
            status=DimensionStatus.FAIL,
            rationale=f"{asset.classification} asset has no residency policy.",
        )
    return DimensionResult(
        dimension="policy",
        score=_HALF,
        status=DimensionStatus.WARN,
        rationale=(
            f"{asset.classification} asset has no residency policy "
            "(advisory; enforcement disabled)."
        ),
    )


def assess_asset(asset: DataAsset, settings: Settings) -> AssetResidency:
    allowed = set(asset.allowed_regions)
    requires = _requires_residency(asset, settings)
    policy_present = bool(asset.residency_policy)

    ror_violation = bool(
        asset.region_of_record and allowed and asset.region_of_record not in allowed
    )
    out_of_boundary = (
        sorted(r for r in asset.actual_regions if r not in allowed) if allowed else []
    )
    cross_border = (
        sorted(f for f in asset.cross_border_flows if f not in allowed)
        if allowed
        else []
    )
    region_unpinned = requires and not asset.region_of_record
    policy_gap = requires and not policy_present

    residency = _residency_dimension(asset, allowed, requires, ror_violation)
    boundary = _boundary_dimension(asset, allowed, out_of_boundary)
    cross = _cross_border_dimension(asset, allowed, cross_border)
    policy = _policy_dimension(asset, requires, policy_present, policy_gap, settings)

    dims = [residency, boundary, cross, policy]
    sovereignty_score = _q4(sum((d.score for d in dims), _ZERO) / Decimal(len(dims)))

    hard_violation = bool(
        ror_violation
        or out_of_boundary
        or cross_border
        or (policy_gap and settings.require_policy)
    )
    soft_warn = policy_gap or region_unpinned

    if hard_violation:
        status = AssetStatus.VIOLATION
    elif soft_warn:
        status = AssetStatus.WARN
    else:
        status = AssetStatus.COMPLIANT

    bits: List[str] = []
    if ror_violation:
        bits.append(
            f"region-of-record '{asset.region_of_record}' outside the allowed set"
        )
    if out_of_boundary:
        bits.append("data replicated outside boundary: " + ", ".join(out_of_boundary))
    if cross_border:
        bits.append("cross-border flow(s) to: " + ", ".join(cross_border))
    if policy_gap:
        bits.append(f"{asset.classification} asset has no residency policy")
    if region_unpinned and not ror_violation:
        bits.append(f"{asset.classification} asset has no pinned region-of-record")
    rationale = "; ".join(bits) if bits else "Residency posture within policy."

    return AssetResidency(
        name=asset.name,
        namespace=asset.namespace,
        classification=asset.classification,
        sovereigntyScore=sovereignty_score,
        status=status,
        regionOfRecord=asset.region_of_record,
        outOfBoundaryRegions=out_of_boundary,
        crossBorderRegions=cross_border,
        regionOfRecordViolation=ror_violation,
        requiresResidency=requires,
        policyPresent=policy_present,
        policyGap=policy_gap,
        regionUnpinned=region_unpinned,
        residency=residency,
        boundary=boundary,
        crossBorder=cross,
        policy=policy,
        rationale=rationale,
    )


def assess_assets(assets: List[DataAsset], settings: Settings) -> List[AssetResidency]:
    order = {
        AssetStatus.VIOLATION: 0,
        AssetStatus.WARN: 1,
        AssetStatus.COMPLIANT: 2,
    }
    out = [assess_asset(a, settings) for a in assets]
    out.sort(key=lambda r: (order[r.status], r.sovereignty_score))
    return out


def boundary_breakdown(asset: DataAsset) -> Tuple[List[str], List[str]]:
    """Return (out_of_boundary_regions, cross_border_regions) for an asset."""
    allowed = set(asset.allowed_regions)
    if not allowed:
        return [], []
    out_of_boundary = sorted(r for r in asset.actual_regions if r not in allowed)
    cross_border = sorted(f for f in asset.cross_border_flows if f not in allowed)
    return out_of_boundary, cross_border
