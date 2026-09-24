"""Promotion gate: deterministic verdict over Foundry evaluation metrics.

Owned conceptually by LiVinci Codex (the AI/ML orchestrator). Pure logic with
no external dependencies — fully unit-tested.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .models import EvaluationResult, PromotionDecision


@dataclass(frozen=True, slots=True)
class PromotionThresholds:
    """Minimum metric values required to promote a model/deployment.

    Each entry maps a metric name to the minimum acceptable value (for
    higher-is-better metrics) or maximum acceptable value (for lower-is-better
    metrics, e.g. latency). ``required_metrics`` must all be present in the
    evaluation result or the gate fails closed.
    """

    minimums: Mapping[str, float] = field(
        default_factory=lambda: {
            "groundedness": 4.0,
            "relevance": 4.0,
            "coherence": 4.0,
        }
    )
    maximums: Mapping[str, float] = field(
        default_factory=lambda: {
            "hallucination_rate": 0.05,
        }
    )
    required_metrics: tuple[str, ...] = ("groundedness", "relevance", "coherence")
    min_record_count: int = 30

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> "PromotionThresholds":
        minimums = {str(k): float(v) for k, v in dict(raw.get("minimums") or {}).items()}  # type: ignore[arg-type]
        maximums = {str(k): float(v) for k, v in dict(raw.get("maximums") or {}).items()}  # type: ignore[arg-type]
        required = tuple(str(x) for x in (raw.get("required_metrics") or ()))
        min_count = int(raw.get("min_record_count", 30))  # type: ignore[arg-type]
        kwargs: dict[str, object] = {}
        if minimums:
            kwargs["minimums"] = minimums
        if maximums:
            kwargs["maximums"] = maximums
        if required:
            kwargs["required_metrics"] = required
        kwargs["min_record_count"] = min_count
        return cls(**kwargs)  # type: ignore[arg-type]


class PromotionGate:
    """Evaluates an :class:`EvaluationResult` against :class:`PromotionThresholds`.

    Fails CLOSED: any missing required metric, insufficient sample size, or
    threshold breach results in ``promote=False`` with explicit reasons. This
    mirrors the sovereign-stack runbook posture (never promote on ambiguity).
    """

    def __init__(self, thresholds: PromotionThresholds | None = None) -> None:
        self._thresholds = thresholds or PromotionThresholds()

    def evaluate(self, result: EvaluationResult) -> PromotionDecision:
        t = self._thresholds
        reasons: list[str] = []

        if result.record_count < t.min_record_count:
            reasons.append(
                f"insufficient sample size: {result.record_count} < {t.min_record_count}"
            )

        for name in t.required_metrics:
            if result.metric(name) is None:
                reasons.append(f"missing required metric: {name}")

        for name, minimum in t.minimums.items():
            metric = result.metric(name)
            if metric is None:
                # Already reported if required; otherwise note absence.
                if name not in t.required_metrics:
                    reasons.append(f"missing metric for minimum check: {name}")
                continue
            if metric.value < minimum:
                reasons.append(
                    f"{name}={metric.value:.4f} below minimum {minimum:.4f}"
                )

        for name, maximum in t.maximums.items():
            metric = result.metric(name)
            if metric is None:
                continue
            if metric.value > maximum:
                reasons.append(
                    f"{name}={metric.value:.4f} above maximum {maximum:.4f}"
                )

        promote = len(reasons) == 0
        if promote:
            reasons.append("all thresholds satisfied")

        return PromotionDecision(
            promote=promote,
            deployment=result.deployment,
            model=result.model,
            reasons=tuple(reasons),
            evaluation_id=result.evaluation_id,
            correlation_id=result.correlation_id,
        )
