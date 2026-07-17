"""Rightsizing & idle-resource analysis (deterministic, Decimal money).

A resource whose P95 utilization (max of CPU/mem) is below the deallocate
ceiling AND is idle most of the month is a DEALLOCATE candidate (100% saving).
Below the rightsize ceiling is a DOWNSIZE candidate (modelled ~50% saving).
Otherwise KEEP. Idle resources are surfaced separately with estimated waste.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Tuple

from .config import Settings
from .models import IdleResource, ResourceUsage, RightsizeAction, RightsizingRec

_CENTS = Decimal("0.01")
_HALF = Decimal("0.5")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def _p95(resource: ResourceUsage) -> float:
    return max(0.0, min(1.0, max(resource.cpu_util_p95, resource.mem_util_p95)))


def _idle_fraction(resource: ResourceUsage) -> float:
    hours = resource.hours_in_month if resource.hours_in_month > 0 else 730.0
    return max(0.0, min(1.0, resource.idle_hours / hours))


def analyze_rightsizing(
    resources: List[ResourceUsage], settings: Settings
) -> Tuple[List[RightsizingRec], List[IdleResource]]:
    recs: List[RightsizingRec] = []
    idle: List[IdleResource] = []

    for r in resources:
        util = _p95(r)
        idle_frac = _idle_fraction(r)

        if (
            util <= settings.deallocate_util_ceiling
            and idle_frac >= settings.idle_hours_fraction
        ):
            saving = _money(r.monthly_cost)
            action = RightsizeAction.DEALLOCATE
            confidence = round(min(1.0, 0.6 + (1.0 - util) * 0.4), 4)
            rationale = (
                f"P95 utilization {util:.0%} and idle {idle_frac:.0%} of the month; "
                f"deallocation reclaims the full ${saving}/mo."
            )
        elif util <= settings.rightsize_util_ceiling:
            saving = _money(r.monthly_cost * _HALF)
            action = RightsizeAction.DOWNSIZE
            confidence = round(
                min(1.0, 0.5 + (settings.rightsize_util_ceiling - util)), 4
            )
            rationale = (
                f"P95 utilization {util:.0%} below rightsize ceiling "
                f"{settings.rightsize_util_ceiling:.0%}; a one-tier downsize saves "
                f"~${saving}/mo."
            )
        else:
            saving = Decimal("0.00")
            action = RightsizeAction.KEEP
            confidence = 1.0
            rationale = f"P95 utilization {util:.0%} is healthy; keep."

        if action != RightsizeAction.KEEP and saving >= settings.min_saving_threshold:
            recs.append(
                RightsizingRec(
                    resourceId=r.resource_id,
                    currentSku=r.sku,
                    action=action,
                    estMonthlySaving=saving,
                    confidence=confidence,
                    rationale=rationale,
                )
            )

        if idle_frac >= settings.idle_hours_fraction and r.monthly_cost > 0:
            idle.append(
                IdleResource(
                    resourceId=r.resource_id,
                    idleFraction=round(idle_frac, 4),
                    estMonthlyWaste=_money(r.monthly_cost * Decimal(str(idle_frac))),
                )
            )

    recs.sort(key=lambda x: x.est_monthly_saving, reverse=True)
    idle.sort(key=lambda x: x.est_monthly_waste, reverse=True)
    return recs, idle
