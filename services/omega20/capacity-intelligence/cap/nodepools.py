"""Node-pool saturation status + linear saturation forecasting (exact Decimal).

`saturation = requested / allocatable` for CPU and memory; the binding
dimension is the max of the two. A pool at/above the ceiling is SCALE_UP; a pool
below the floor (with >1 node) is SCALE_DOWN; else HOLD. The forecast projects
the binding saturation forward with a linear daily growth rate.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import ceil
from typing import List, Tuple

from .config import Settings
from .models import NodePool, NodePoolStatus, SaturationForecast, ScaleAction

_R6 = Decimal("0.000001")
_R2 = Decimal("0.01")


def _sat(requested: int, allocatable: int) -> Decimal:
    if allocatable <= 0:
        return Decimal("0")
    return (Decimal(requested) / Decimal(allocatable)).quantize(
        _R6, rounding=ROUND_HALF_UP
    )


def _recommended_nodes(
    node_count: int, binding_sat: Decimal, ceiling: Decimal, action: ScaleAction
) -> int:
    if node_count <= 0 or ceiling <= 0:
        return max(node_count, 0)
    # Nodes that keep binding saturation at the ceiling target.
    target = ceil(float(node_count) * float(binding_sat) / float(ceiling))
    if action == ScaleAction.SCALE_UP:
        return max(node_count + 1, target)
    if action == ScaleAction.SCALE_DOWN:
        return max(1, min(node_count - 1, target if target > 0 else 1))
    return node_count


def analyze_node_pools(
    pools: List[NodePool], settings: Settings
) -> Tuple[List[NodePoolStatus], List[SaturationForecast]]:
    ceiling = Decimal(str(settings.saturation_ceiling))
    floor = Decimal(str(settings.scale_down_floor))
    horizon = Decimal(settings.forecast_horizon_days)

    statuses: List[NodePoolStatus] = []
    forecasts: List[SaturationForecast] = []

    for p in pools:
        cpu_sat = _sat(p.requested_cpu_millis, p.allocatable_cpu_millis)
        mem_sat = _sat(p.requested_mem_mib, p.allocatable_mem_mib)
        binding = max(cpu_sat, mem_sat)

        if binding >= ceiling:
            action = ScaleAction.SCALE_UP
            rationale = (
                f"Binding saturation {binding:.0%} at/above the ceiling "
                f"{settings.saturation_ceiling:.0%}; add capacity."
            )
        elif binding < floor and p.node_count > 1:
            action = ScaleAction.SCALE_DOWN
            rationale = (
                f"Binding saturation {binding:.0%} below the floor "
                f"{settings.scale_down_floor:.0%}; consolidate nodes."
            )
        else:
            action = ScaleAction.HOLD
            rationale = f"Binding saturation {binding:.0%} is within target band."

        rec_nodes = _recommended_nodes(p.node_count, binding, ceiling, action)
        if p.max_nodes > 0 and action == ScaleAction.SCALE_UP:
            rec_nodes = min(rec_nodes, p.max_nodes)

        statuses.append(
            NodePoolStatus(
                pool=p.name,
                nodeCount=p.node_count,
                cpuSaturation=cpu_sat,
                memSaturation=mem_sat,
                headroomCpuMillis=p.allocatable_cpu_millis - p.requested_cpu_millis,
                headroomMemMib=p.allocatable_mem_mib - p.requested_mem_mib,
                scaleAction=action,
                recommendedNodeCount=rec_nodes,
                rationale=rationale,
            )
        )

        # Linear saturation forecast on the binding dimension.
        g = Decimal(str(p.growth_rate_daily))
        days_to_sat = None
        if binding >= ceiling:
            days_to_sat = Decimal("0.00")
            within = True
        elif g > 0 and binding > 0:
            daily_increment = binding * g
            if daily_increment > 0:
                days_to_sat = ((ceiling - binding) / daily_increment).quantize(
                    _R2, rounding=ROUND_HALF_UP
                )
            within = days_to_sat is not None and days_to_sat <= horizon
        else:
            within = False

        forecasts.append(
            SaturationForecast(
                pool=p.name,
                cpuSaturation=cpu_sat,
                memSaturation=mem_sat,
                growthRateDaily=p.growth_rate_daily,
                daysToSaturation=days_to_sat,
                saturationWithinHorizon=within,
            )
        )

    statuses.sort(key=lambda s: max(s.cpu_saturation, s.mem_saturation), reverse=True)
    forecasts.sort(key=lambda f: max(f.cpu_saturation, f.mem_saturation), reverse=True)
    return statuses, forecasts
