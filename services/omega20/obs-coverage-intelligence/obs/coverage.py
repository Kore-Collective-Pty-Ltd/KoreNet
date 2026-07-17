"""Coverage scoring: turns raw signal-presence flags into per-entity coverage.

The coverage score is a weighted sum of the six observability signals, computed with
exact :class:`decimal.Decimal` arithmetic and quantized to four decimal places using
``ROUND_HALF_UP``. Status is classified against the healthy / degraded floors, with a
hard requirement that a HEALTHY entity carries all three core pillars (traces, metrics,
logs) and an alert rule.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .models import CoverageStatus, EntityCoverage, ObservabilityEntity, PillarCoverage

_R4 = Decimal("0.0001")
_ONE = Decimal("1")
_ZERO = Decimal("0")

CORE_PILLARS = ("traces", "metrics", "logs")


def _q4(value: Decimal) -> Decimal:
    return value.quantize(_R4, rounding=ROUND_HALF_UP)


def _flag(present: bool) -> Decimal:
    return _ONE if present else _ZERO


def _classify(
    score: Decimal,
    pillars_present: int,
    has_alert_rule: bool,
    settings: Settings,
) -> CoverageStatus:
    if (
        score >= settings.healthy_floor
        and pillars_present == len(CORE_PILLARS)
        and has_alert_rule
    ):
        return CoverageStatus.HEALTHY
    if score < settings.degraded_floor:
        return CoverageStatus.FAILING
    return CoverageStatus.DEGRADED


def compute_entity_coverage(entity: ObservabilityEntity, settings: Settings) -> EntityCoverage:
    """Compute the coverage record for a single entity."""

    pillars_present = sum(
        (entity.has_traces, entity.has_metrics, entity.has_logs)
    )
    score = (
        settings.weight_traces * _flag(entity.has_traces)
        + settings.weight_metrics * _flag(entity.has_metrics)
        + settings.weight_logs * _flag(entity.has_logs)
        + settings.weight_alerting * _flag(entity.has_alert_rule)
        + settings.weight_dashboard * _flag(entity.has_dashboard)
        + settings.weight_probe * _flag(entity.has_health_probe)
    )
    quantized = _q4(score)
    status = _classify(quantized, pillars_present, entity.has_alert_rule, settings)
    return EntityCoverage(
        entity_name=entity.entity_name,
        entity_type=entity.entity_type,
        tier=entity.tier,
        slo_linked=entity.slo_linked,
        pillars=PillarCoverage(
            traces=entity.has_traces,
            metrics=entity.has_metrics,
            logs=entity.has_logs,
            alerting=entity.has_alert_rule,
            dashboard=entity.has_dashboard,
            probe=entity.has_health_probe,
            pillars_present=pillars_present,
        ),
        coverage_score=quantized,
        status=status,
    )


def compute_coverage(
    entities: List[ObservabilityEntity], settings: Settings
) -> List[EntityCoverage]:
    """Compute coverage for every entity, worst score first."""

    results = [compute_entity_coverage(entity, settings) for entity in entities]
    results.sort(key=lambda item: (item.coverage_score, item.entity_name))
    return results
