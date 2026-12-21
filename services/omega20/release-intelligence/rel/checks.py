"""Deterministic release-readiness checks (exact Decimal scoring).

Each service release is scored across five dimensions — tests, dependencies,
freeze, blockers, approvals — each producing a score in [0,1] and a
PASS/WARN/FAIL status. The overall readiness score is the mean of the five
dimension scores; the service status is derived from that overall score AND any
hard freeze (a service inside a change-freeze window always blocks).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List

from .config import Settings
from .models import (
    ChangeCollision,
    DimensionResult,
    DimensionStatus,
    ServiceReadiness,
    ServiceRelease,
    ServiceStatus,
)

_R4 = Decimal("0.0001")
_ONE = Decimal("1")
_ZERO = Decimal("0")


def _clamp01(value: Decimal) -> Decimal:
    if value < _ZERO:
        return _ZERO
    if value > _ONE:
        return _ONE
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _pct(value: Decimal) -> str:
    return f"{(value * 100).quantize(Decimal('0.1'))}%"


def _tests(s: ServiceRelease, settings: Settings) -> DimensionResult:
    total = s.tests_total
    if total <= 0:
        return DimensionResult(
            dimension="tests",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No tests declared; test posture not assessable.",
        )
    ratio = _clamp01(Decimal(max(0, s.tests_passing)) / Decimal(total))
    fail = Decimal(str(settings.test_fail_ratio))
    if ratio <= fail:
        status = DimensionStatus.FAIL
        rationale = (
            f"Only {_pct(ratio)} of {total} tests passing, at/below the fail line "
            f"{_pct(fail)}."
        )
    elif ratio < _ONE:
        status = DimensionStatus.WARN
        rationale = f"{_pct(ratio)} of {total} tests passing; not fully green."
    else:
        status = DimensionStatus.PASS
        rationale = f"All {total} tests passing."
    return DimensionResult(
        dimension="tests", score=ratio, status=status, rationale=rationale
    )


def _dependencies(s: ServiceRelease, settings: Settings) -> DimensionResult:
    total = len(s.dependencies)
    if total <= 0:
        return DimensionResult(
            dimension="dependencies",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No dependencies declared; dependency posture not assessable.",
        )
    satisfied = sum(1 for d in s.dependencies if d.satisfied)
    ratio = _clamp01(Decimal(satisfied) / Decimal(total))
    fail = Decimal(str(settings.dependency_fail_ratio))
    unmet = [d.name for d in s.dependencies if not d.satisfied]
    if ratio <= fail:
        status = DimensionStatus.FAIL
        rationale = f"{satisfied}/{total} dependencies satisfied; unmet: " + ", ".join(
            sorted(unmet)
        )
    elif ratio < _ONE:
        status = DimensionStatus.WARN
        rationale = f"{satisfied}/{total} dependencies satisfied; unmet: " + ", ".join(
            sorted(unmet)
        )
    else:
        status = DimensionStatus.PASS
        rationale = f"All {total} dependencies satisfied."
    return DimensionResult(
        dimension="dependencies", score=ratio, status=status, rationale=rationale
    )


def _freeze(s: ServiceRelease) -> DimensionResult:
    if s.in_freeze_window:
        return DimensionResult(
            dimension="freeze",
            score=_ZERO,
            status=DimensionStatus.FAIL,
            rationale="Service is inside a change-freeze window.",
        )
    return DimensionResult(
        dimension="freeze",
        score=_ONE,
        status=DimensionStatus.PASS,
        rationale="Service is outside any change-freeze window.",
    )


def _blockers(s: ServiceRelease, settings: Settings) -> DimensionResult:
    count = max(0, s.open_blockers)
    fail_count = settings.blocker_fail_count
    if fail_count <= 0:
        score = _ONE
    else:
        score = _clamp01(_ONE - Decimal(count) / Decimal(fail_count))
    if fail_count > 0 and count >= fail_count:
        status = DimensionStatus.FAIL
        rationale = f"{count} open blocker(s) at/above the fail line {fail_count}."
    elif count > 0:
        status = DimensionStatus.WARN
        rationale = f"{count} open blocker(s) present but under the fail line."
    else:
        status = DimensionStatus.PASS
        rationale = "No open blockers."
    return DimensionResult(
        dimension="blockers", score=score, status=status, rationale=rationale
    )


def _approvals(s: ServiceRelease, settings: Settings) -> DimensionResult:
    required = s.approvals_required
    if required <= 0:
        return DimensionResult(
            dimension="approvals",
            score=_ONE,
            status=DimensionStatus.PASS,
            rationale="No approvals required.",
        )
    ratio = _clamp01(Decimal(max(0, s.approvals_received)) / Decimal(required))
    fail = Decimal(str(settings.approval_fail_ratio))
    if ratio <= fail:
        status = DimensionStatus.FAIL
        rationale = (
            f"{s.approvals_received}/{required} approvals received, at/below the "
            f"fail line {_pct(fail)}."
        )
    elif ratio < _ONE:
        status = DimensionStatus.WARN
        rationale = f"{s.approvals_received}/{required} approvals received."
    else:
        status = DimensionStatus.PASS
        rationale = f"All {required} approvals received."
    return DimensionResult(
        dimension="approvals", score=ratio, status=status, rationale=rationale
    )


def detect_collisions(
    services: List[ServiceRelease], settings: Settings
) -> List[ChangeCollision]:
    """Group services by each shared interface; a collision is any interface
    touched by two or more services in the same train.
    """
    by_interface: Dict[str, List[str]] = {}
    for s in services:
        for iface in s.shared_interfaces:
            by_interface.setdefault(iface, [])
            if s.name not in by_interface[iface]:
                by_interface[iface].append(s.name)

    collisions: List[ChangeCollision] = []
    for iface in sorted(by_interface):
        names = sorted(by_interface[iface])
        if len(names) < 2:
            continue
        severity = (
            "HIGH" if len(names) >= settings.collision_high_service_count else "MEDIUM"
        )
        collisions.append(
            ChangeCollision(interface=iface, services=names, severity=severity)
        )
    return collisions


def score_service(s: ServiceRelease, settings: Settings) -> ServiceReadiness:
    tests = _tests(s, settings)
    dependencies = _dependencies(s, settings)
    freeze = _freeze(s)
    blockers = _blockers(s, settings)
    approvals = _approvals(s, settings)

    dims = [tests, dependencies, freeze, blockers, approvals]
    overall = (sum((r.score for r in dims), _ZERO) / Decimal(len(dims))).quantize(
        _R4, rounding=ROUND_HALF_UP
    )

    fail_score = Decimal(str(settings.readiness_fail_score))
    warn_score = Decimal(str(settings.readiness_warn_score))
    hard_fail = any(r.status == DimensionStatus.FAIL for r in dims)
    if overall <= fail_score or s.in_freeze_window:
        status = ServiceStatus.BLOCKED
    elif overall <= warn_score or hard_fail:
        status = ServiceStatus.AT_RISK
    else:
        status = ServiceStatus.READY

    return ServiceReadiness(
        name=s.name,
        team=s.team,
        candidateVersion=s.candidate_version,
        readinessScore=overall,
        status=status,
        tests=tests,
        dependencies=dependencies,
        freeze=freeze,
        blockers=blockers,
        approvals=approvals,
    )


def score_services(
    services: List[ServiceRelease], settings: Settings
) -> List[ServiceReadiness]:
    out = [score_service(s, settings) for s in services]
    out.sort(key=lambda r: r.readiness_score)
    return out
