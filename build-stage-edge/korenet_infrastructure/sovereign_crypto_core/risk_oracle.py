"""Enhancement #33 — Pluggable risk-oracle mesh.

Aggregates independent risk probes (sanctions, velocity, exposure, chain-risk,
counterparty, etc.) into a single deterministic verdict. The most severe signal
wins (BLOCK > REVIEW > ALLOW).

Fail-closed: if a probe raises, its contribution is treated as BLOCK rather than
being silently ignored — an unavailable risk source must never open the gate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Dict, List

from .errors import SovereignCoreError


class RiskOracleError(SovereignCoreError):
    code = "RISK_ORACLE_ERROR"
    category = "compliance"


class RiskVerdict(IntEnum):
    ALLOW = 0
    REVIEW = 1
    BLOCK = 2

    @property
    def label(self) -> str:
        return self.name


@dataclass(frozen=True)
class RiskSignal:
    source: str
    score: int  # 0..100
    verdict: RiskVerdict
    reason: str

    def __post_init__(self) -> None:
        if not 0 <= self.score <= 100:
            raise RiskOracleError(
                f"risk score for '{self.source}' out of range 0..100: {self.score}"
            )


@dataclass
class AggregateRisk:
    verdict: RiskVerdict
    max_score: int
    signals: List[RiskSignal] = field(default_factory=list)

    @property
    def allowed(self) -> bool:
        return self.verdict == RiskVerdict.ALLOW

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict.label,
            "maxScore": self.max_score,
            "signals": [
                {
                    "source": s.source,
                    "score": s.score,
                    "verdict": s.verdict.label,
                    "reason": s.reason,
                }
                for s in self.signals
            ],
        }


# RiskProbe: (context) -> RiskSignal
RiskProbe = Callable[[Dict[str, Any]], RiskSignal]


class RiskOracleMesh:
    def __init__(self) -> None:
        self._probes: Dict[str, RiskProbe] = {}

    def register(self, name: str, probe: RiskProbe) -> None:
        if not name:
            raise RiskOracleError("probe name is required")
        if name in self._probes:
            raise RiskOracleError(f"probe '{name}' already registered")
        self._probes[name] = probe

    def assess(self, context: Dict[str, Any]) -> AggregateRisk:
        if not self._probes:
            raise RiskOracleError("no risk probes registered; refusing (fail-closed)")
        signals: List[RiskSignal] = []
        # Deterministic order by probe name.
        for name in sorted(self._probes):
            probe = self._probes[name]
            try:
                signal = probe(context)
            except Exception as exc:  # fail-closed: unavailable source == BLOCK
                signal = RiskSignal(
                    source=name,
                    score=100,
                    verdict=RiskVerdict.BLOCK,
                    reason=f"probe raised; treated as BLOCK: {exc}",
                )
            signals.append(signal)

        verdict = max((s.verdict for s in signals), default=RiskVerdict.BLOCK)
        max_score = max((s.score for s in signals), default=100)
        return AggregateRisk(verdict=verdict, max_score=max_score, signals=signals)
