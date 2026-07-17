"""Lifecycle analysis engine — expiry forecast, rotation staleness, exposure scan.

Pure, deterministic scoring. No I/O, no side effects. Day counts are integers;
the rotation-staleness ratio is computed with exact :class:`~decimal.Decimal`
arithmetic.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import (
    ItemAssessment,
    ItemKind,
    LifecycleState,
    SecretItem,
    Severity,
)

_RATIO_Q = Decimal("0.0001")


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _day_delta(later: datetime, earlier: datetime) -> int:
    return int((_as_utc(later) - _as_utc(earlier)).total_seconds() // 86400)


def assess_item(item: SecretItem, now: datetime, settings: Settings) -> ItemAssessment:
    now = _as_utc(now)
    reasons: List[str] = []

    days_to_expiry = None
    if item.expires_at is not None:
        days_to_expiry = _day_delta(item.expires_at, now)

    rotation_sla = item.rotation_sla_days or settings.default_rotation_sla_days
    rotation_anchor = item.last_rotated_at or item.created_at
    days_since_rotation = _day_delta(now, rotation_anchor)

    rotation_stale_ratio = None
    if rotation_sla > 0:
        rotation_stale_ratio = (
            Decimal(days_since_rotation) / Decimal(rotation_sla)
        ).quantize(_RATIO_Q, rounding=ROUND_HALF_UP)

    stale_threshold = Decimal(str(settings.rotation_stale_ratio))

    # State resolution in strict severity order.
    state = LifecycleState.OK
    severity = Severity.OK

    is_exposed = item.exposure_hits > 0
    is_expired = days_to_expiry is not None and days_to_expiry < 0
    is_expiring = (
        days_to_expiry is not None and 0 <= days_to_expiry <= settings.expiry_warn_days
    )
    is_stale = (
        rotation_stale_ratio is not None and rotation_stale_ratio >= stale_threshold
    )

    if is_exposed:
        state = LifecycleState.EXPOSED
        severity = Severity.CRITICAL
        reasons.append(
            f"value observed in code/config/logs {item.exposure_hits} time(s)"
        )
    elif is_expired:
        state = LifecycleState.EXPIRED
        severity = Severity.CRITICAL
        reasons.append(f"expired {abs(days_to_expiry)} day(s) ago")
    elif is_expiring:
        state = LifecycleState.EXPIRING
        severity = Severity.WARNING
        reasons.append(
            f"expires in {days_to_expiry} day(s) "
            f"(warn threshold {settings.expiry_warn_days}d)"
        )
    elif is_stale:
        state = LifecycleState.ROTATION_STALE
        severity = Severity.WARNING
        reasons.append(
            f"{days_since_rotation} day(s) since rotation vs {rotation_sla}d SLA "
            f"(ratio {rotation_stale_ratio})"
        )
    else:
        reasons.append("within expiry and rotation SLA, no exposure detected")

    # Secondary annotations (do not change state, add context).
    if not is_exposed and not is_expired:
        if is_expiring and is_stale:
            reasons.append(
                f"also {days_since_rotation}d since rotation vs {rotation_sla}d SLA"
            )
        if is_expired is False and is_expiring is False and is_stale is False:
            if days_to_expiry is not None:
                reasons.append(f"{days_to_expiry} day(s) until expiry")

    return ItemAssessment(
        name=item.name,
        kind=item.kind,
        source=item.source,
        state=state,
        severity=severity,
        days_to_expiry=days_to_expiry,
        days_since_rotation=days_since_rotation,
        rotation_sla_days=rotation_sla,
        rotation_stale_ratio=rotation_stale_ratio,
        exposure_hits=item.exposure_hits,
        reasons=reasons,
    )


def assess_items(
    items: List[SecretItem], now: datetime, settings: Settings
) -> List[ItemAssessment]:
    return [assess_item(item, now, settings) for item in items]


def is_certificate(assessment: ItemAssessment) -> bool:
    return assessment.kind == ItemKind.CERTIFICATE
