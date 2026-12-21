"""Service health scoring.

Computes a 0..1 health score per service from its signals using deterministic,
explainable penalties (replica readiness, crash-loop restarts, rollout state,
resource saturation, error rate, latency vs SLO, probe status). Maps score to a
HealthState band and flags crash-looping / attention-required services.
"""

from __future__ import annotations

from typing import List, Tuple

from .config import Settings
from .models import (
    HealthReason,
    HealthState,
    RolloutStatus,
    ServiceHealth,
    ServiceSignal,
)


def _band(score: float, settings: Settings) -> HealthState:
    if score >= settings.degraded_threshold:
        return HealthState.HEALTHY
    if score >= settings.unhealthy_threshold:
        return HealthState.DEGRADED
    if score >= 0.3:
        return HealthState.UNHEALTHY
    return HealthState.CRITICAL


class HealthScorer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def score(self, sig: ServiceSignal) -> ServiceHealth:
        score = 1.0
        reasons: List[HealthReason] = []

        def penalize(factor: str, amount: float, detail: str) -> None:
            nonlocal score
            score -= amount
            reasons.append(HealthReason(factor=factor, impact=-amount, detail=detail))

        # Replica readiness (largest single factor).
        desired = max(sig.desired_replicas, 0)
        if desired > 0:
            ready_ratio = min(1.0, sig.ready_replicas / desired)
            if ready_ratio < 1.0:
                penalize(
                    "replica_readiness",
                    0.5 * (1.0 - ready_ratio),
                    f"{sig.ready_replicas}/{desired} replicas ready",
                )
        elif sig.ready_replicas == 0:
            penalize("no_replicas", 0.5, "no ready replicas and desired is 0")

        # Crash-loop restarts.
        crash_looping = sig.restart_count >= self._settings.crashloop_restart_threshold
        if sig.restart_count > 0:
            penalize(
                "restarts",
                min(0.4, 0.1 * sig.restart_count),
                f"{sig.restart_count} restarts in window",
            )

        # Rollout state.
        if sig.rollout_status == RolloutStatus.FAILED:
            penalize("rollout_failed", 0.4, "rollout FAILED")
        elif sig.rollout_status == RolloutStatus.STALLED:
            penalize("rollout_stalled", 0.25, "rollout STALLED")
        elif sig.rollout_status == RolloutStatus.PROGRESSING:
            penalize("rollout_progressing", 0.05, "rollout PROGRESSING")

        # Resource saturation.
        if sig.cpu_utilization > 0.9:
            penalize("cpu_saturation", 0.15, f"CPU at {sig.cpu_utilization:.0%}")
        if sig.memory_utilization > 0.9:
            penalize(
                "memory_saturation", 0.2, f"memory at {sig.memory_utilization:.0%}"
            )

        # Error rate.
        if sig.error_rate > 0.01:
            penalize(
                "error_rate",
                min(0.3, sig.error_rate * 3.0),
                f"error rate {sig.error_rate:.2%}",
            )

        # Latency vs SLO.
        if sig.latency_slo_ms > 0 and sig.latency_p95_ms > sig.latency_slo_ms:
            overshoot = (sig.latency_p95_ms - sig.latency_slo_ms) / sig.latency_slo_ms
            penalize(
                "latency_slo",
                min(0.2, 0.1 * overshoot),
                f"p95 {sig.latency_p95_ms:.0f}ms > SLO {sig.latency_slo_ms:.0f}ms",
            )

        # Probe status.
        if not sig.last_probe_ok:
            penalize("probe_failed", 0.2, "last health probe failed")

        score = max(0.0, min(1.0, score))
        state = _band(score, self._settings)
        requires_attention = score < self._settings.unhealthy_threshold or crash_looping

        reasons.sort(key=lambda r: r.impact)
        return ServiceHealth(
            name=sig.name,
            namespace=sig.namespace,
            score=round(score, 4),
            state=state,
            reasons=reasons,
            requiresAttention=requires_attention,
            crashLooping=crash_looping,
            rolloutStatus=sig.rollout_status,
        )
