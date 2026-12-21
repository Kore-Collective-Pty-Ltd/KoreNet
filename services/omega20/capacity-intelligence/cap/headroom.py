"""Workload headroom (over/under-provisioning) + HPA sizing recommendations.

`utilization = usageP95 / request` (exact Decimal). A workload above the risk
ratio is UNDER_PROVISIONED; below the waste ratio it is OVER_PROVISIONED; else
HEALTHY. HPA recommendations resize min/max so the observed load settles near
the target utilisation.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import ceil
from typing import List

from .config import Settings
from .models import (
    HpaRecommendation,
    ProvisioningState,
    WorkloadHeadroom,
    WorkloadUsage,
)

_R6 = Decimal("0.000001")


def _ratio(num: int, den: int) -> Decimal:
    if den <= 0:
        return Decimal("0")
    return (Decimal(num) / Decimal(den)).quantize(_R6, rounding=ROUND_HALF_UP)


def analyze_headroom(
    workloads: List[WorkloadUsage], settings: Settings
) -> List[WorkloadHeadroom]:
    out: List[WorkloadHeadroom] = []
    waste = Decimal(str(settings.request_waste_ratio))
    risk = Decimal(str(settings.request_risk_ratio))
    for w in workloads:
        cpu_util = _ratio(w.cpu_usage_p95_millis, w.cpu_request_millis)
        mem_util = _ratio(w.mem_usage_p95_mib, w.mem_request_mib)
        max_util = max(cpu_util, mem_util)

        if max_util >= risk:
            state = ProvisioningState.UNDER_PROVISIONED
            rationale = (
                f"P95 utilization {max_util:.0%} at/above the risk ratio "
                f"{settings.request_risk_ratio:.0%}; requests are too tight."
            )
        elif max_util < waste and (w.cpu_request_millis > 0 or w.mem_request_mib > 0):
            state = ProvisioningState.OVER_PROVISIONED
            rationale = (
                f"P95 utilization {max_util:.0%} below the waste ratio "
                f"{settings.request_waste_ratio:.0%}; requests are oversized."
            )
        else:
            state = ProvisioningState.HEALTHY
            rationale = f"P95 utilization {max_util:.0%} is within healthy bounds."

        out.append(
            WorkloadHeadroom(
                name=w.name,
                namespace=w.namespace,
                cpuUtilization=cpu_util,
                memUtilization=mem_util,
                state=state,
                rationale=rationale,
            )
        )
    out.sort(key=lambda h: max(h.cpu_utilization, h.mem_utilization), reverse=True)
    return out


def recommend_hpa(
    workloads: List[WorkloadUsage], settings: Settings
) -> List[HpaRecommendation]:
    out: List[HpaRecommendation] = []
    for w in workloads:
        if w.hpa_max <= 0:
            continue  # not autoscaled
        target = Decimal(str(w.hpa_target_util or settings.hpa_target_util))
        if target <= 0:
            continue
        cpu_util = _ratio(w.cpu_usage_p95_millis, w.cpu_request_millis)
        mem_util = _ratio(w.mem_usage_p95_mib, w.mem_request_mib)
        observed = max(cpu_util, mem_util)
        replicas = max(1, w.replicas)

        # Replicas needed to bring observed per-pod load to the target.
        needed = max(1, ceil(float(observed) * replicas / float(target)))

        rec_max = max(w.hpa_max, needed)
        rec_min = w.hpa_min
        if needed < w.hpa_min and observed < target:
            rec_min = max(1, needed)

        if rec_max != w.hpa_max or rec_min != w.hpa_min:
            if needed > w.hpa_max:
                rationale = (
                    f"Observed load needs ~{needed} replicas at target "
                    f"{target} but hpaMax is {w.hpa_max}; raise the ceiling."
                )
            else:
                rationale = (
                    f"Observed load needs ~{needed} replicas at target {target}; "
                    f"retune min/max from {w.hpa_min}/{w.hpa_max}."
                )
            out.append(
                HpaRecommendation(
                    name=w.name,
                    namespace=w.namespace,
                    currentMin=w.hpa_min,
                    currentMax=w.hpa_max,
                    recommendedMin=rec_min,
                    recommendedMax=rec_max,
                    rationale=rationale,
                )
            )
    return out
