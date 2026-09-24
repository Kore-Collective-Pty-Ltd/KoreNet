"""Enhancement #50 — reference "golden path" composition.

The top-50 primitives are deliberately small and additive; this module is the
canonical worked example that stitches two of them — the #48 drift-response
policy engine and the #47 observability registry — into one end-to-end,
fail-closed decision surface: a **guarded inference gateway**.

Each incoming request carries a model-drift score. The gateway (1) runs the score
through the ratcheted :class:`DriftResponseEngine` to obtain the effective
posture, (2) maps that posture to an admission verdict, and (3) records the
outcome into a :class:`MetricsRegistry` so the whole path is observable. The
composition is pure-stdlib, deterministic, and library-only (nothing here is
wired into a live router) — it exists to be copied as the reference for how the
sovereign-core primitives fit together.

Fail-closed:
  * a posture at or above ``QUARANTINE`` refuses the request (no inference on a
    drifted model);
  * anything the underlying engine or registry rejects (bad score, unknown
    metric) propagates as a fail-closed error rather than a silent admit.
"""

from __future__ import annotations

from dataclasses import dataclass

from .drift_response import (
    DriftDecision,
    DriftPolicy,
    DriftResponseEngine,
    ResponseAction,
    default_drift_policy,
)
from .errors import SovereignCoreError
from .observability import MetricsRegistry

# Score bucket boundaries (drift basis points) for the reference histogram.
_DRIFT_SCORE_BOUNDS = (2000, 4000, 6000, 8000, 10000)


class GoldenPathError(SovereignCoreError):
    code = "GOLDEN_PATH_ERROR"
    category = "infrastructure"


# Postures at or above this rank refuse the request (fail-closed).
_REFUSAL_FLOOR = ResponseAction.QUARANTINE


@dataclass(frozen=True)
class GatewayVerdict:
    """The result of guarding a single inference request."""

    request_id: str
    score: int
    posture: ResponseAction
    admitted: bool
    degraded: bool
    decision: DriftDecision

    def to_dict(self) -> dict:
        return {
            "request_id": self.request_id,
            "score": self.score,
            "posture": self.posture.name,
            "admitted": self.admitted,
            "degraded": self.degraded,
            "decision": self.decision.to_dict(),
        }


class GuardedInferenceGateway:
    """Reference composition of #48 drift response + #47 observability.

    Registers its own metrics into the supplied (or a freshly created) registry.
    A single registry must not host two gateways with the same ``namespace``.
    """

    def __init__(
        self,
        *,
        namespace: str = "inference",
        policy: DriftPolicy | None = None,
        registry: MetricsRegistry | None = None,
        deescalation_dwell: int = 3,
    ) -> None:
        if not namespace or not isinstance(namespace, str):
            raise GoldenPathError("namespace is required")
        self._ns = namespace
        self._engine = DriftResponseEngine(
            policy or default_drift_policy(),
            deescalation_dwell=deescalation_dwell,
        )
        self._registry = registry or MetricsRegistry()

        self._m_requests = f"{namespace}_requests_total"
        self._m_admitted = f"{namespace}_admitted_total"
        self._m_refused = f"{namespace}_refused_total"
        self._m_degraded = f"{namespace}_degraded_total"
        self._m_posture = f"{namespace}_posture_rank"
        self._m_scores = f"{namespace}_drift_score"

        self._registry.register_counter(self._m_requests, "requests seen")
        self._registry.register_counter(self._m_admitted, "requests admitted")
        self._registry.register_counter(self._m_refused, "requests refused")
        self._registry.register_counter(self._m_degraded, "requests degraded")
        self._registry.register_gauge(self._m_posture, "effective posture rank")
        self._registry.register_histogram(
            self._m_scores, _DRIFT_SCORE_BOUNDS, "observed drift scores"
        )

    @property
    def registry(self) -> MetricsRegistry:
        return self._registry

    @property
    def posture(self) -> ResponseAction:
        return self._engine.effective_action

    def guard(self, request_id: str, drift_score: int) -> GatewayVerdict:
        """Guard one request. Returns a :class:`GatewayVerdict` and records the
        outcome into the registry. Fail-closed on any bad input."""
        if not request_id or not isinstance(request_id, str):
            raise GoldenPathError("request_id is required")

        decision = self._engine.observe(drift_score)
        posture = decision.effective_action

        admitted = posture.rank < _REFUSAL_FLOOR.rank
        degraded = admitted and posture is ResponseAction.DEGRADE

        self._registry.inc_counter(self._m_requests)
        self._registry.observe_histogram(self._m_scores, drift_score)
        self._registry.set_gauge(self._m_posture, posture.rank)
        if admitted:
            self._registry.inc_counter(self._m_admitted)
            if degraded:
                self._registry.inc_counter(self._m_degraded)
        else:
            self._registry.inc_counter(self._m_refused)

        return GatewayVerdict(
            request_id=request_id,
            score=drift_score,
            posture=posture,
            admitted=admitted,
            degraded=degraded,
            decision=decision,
        )

    def snapshot(self) -> dict:
        """Deterministic snapshot of the gateway's posture + metrics."""
        return {
            "namespace": self._ns,
            "posture": self.posture.name,
            "engine": self._engine.snapshot(),
            "metrics": [s.to_dict() for s in self._registry.snapshot()],
        }
