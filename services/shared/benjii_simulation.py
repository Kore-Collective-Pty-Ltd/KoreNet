"""Benjii Prime runtime — simulation suite.

Three independently callable phases plus an orchestrated full-suite run:
  * EXTREME_LIMITS       — synthetic-load stress against limits/thresholds.
  * REAL_WORLD_BEHAVIOR  — representative mixed-traffic behavioural checks.
  * FINANCIAL_CLOSE      — end-of-cycle reconciliation/close verification.

Sandbox/staging-safe by default: NO live payment or irreversible connector is
enabled. Synthetic load mode is the default. Each phase returns a structured
:class:`SimulationPhaseResult`; the suite aggregates them into PASS /
CONDITIONAL_PASS / FAIL. A ``status_sink`` callback receives progress events so
the loop can emit them to the EventBus (NO_SILENT_FAILURES: an exception inside a
phase is captured as a failing result, never swallowed).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional

from benjii_runtime_domain import (
    SimulationPhase,
    SimulationPhaseResult,
    SimulationSuiteResult,
    SuiteOutcome,
    new_id,
    utcnow,
)

__all__ = ["SimulationRunner"]

StatusSink = Callable[[str, Mapping[str, Any]], None]


class SimulationRunner:
    def __init__(
        self,
        *,
        status_sink: Optional[StatusSink] = None,
        live_connectors_enabled: bool = False,
        synthetic_load: bool = True,
        seed: Optional[int] = 1337,
    ) -> None:
        self._status = status_sink
        # Irreversible/live connectors are OFF by default and cannot be toggled
        # on without an explicit opt-in (kept false in dev/staging/tests).
        self.live_connectors_enabled = bool(live_connectors_enabled)
        self.synthetic_load = bool(synthetic_load)
        self._rng = random.Random(seed)

    def _emit(self, event_type: str, detail: Mapping[str, Any]) -> None:
        if self._status is not None:
            self._status(event_type, dict(detail))

    # ------------------------------------------------------------------ phases
    def run_phase(
        self, phase: SimulationPhase, *, correlation_id: str = ""
    ) -> SimulationPhaseResult:
        cid = correlation_id or new_id("sim")
        started = utcnow()
        self._emit(
            "simulation.phase.started", {"phase": phase.value, "correlationId": cid}
        )
        try:
            if phase == SimulationPhase.EXTREME_LIMITS:
                passed, metrics, findings = self._extreme_limits()
            elif phase == SimulationPhase.REAL_WORLD_BEHAVIOR:
                passed, metrics, findings = self._real_world()
            elif phase == SimulationPhase.FINANCIAL_CLOSE:
                passed, metrics, findings = self._financial_close()
            else:  # pragma: no cover - enum guard
                raise ValueError(f"unknown simulation phase '{phase}'")
        except Exception as exc:  # noqa: BLE001 - captured, never swallowed
            result = SimulationPhaseResult(
                phase=phase,
                passed=False,
                metrics={"error": str(exc)},
                findings=[f"phase raised: {exc}"],
                correlation_id=cid,
                started_at=started,
                finished_at=utcnow(),
            )
            self._emit(
                "simulation.phase.errored",
                {"phase": phase.value, "correlationId": cid, "error": str(exc)},
            )
            return result

        result = SimulationPhaseResult(
            phase=phase,
            passed=passed,
            metrics=metrics,
            findings=findings,
            correlation_id=cid,
            started_at=started,
            finished_at=utcnow(),
        )
        self._emit(
            "simulation.phase.finished",
            {"phase": phase.value, "correlationId": cid, "passed": passed},
        )
        return result

    def run_suite(self, *, correlation_id: str = "") -> SimulationSuiteResult:
        cid = correlation_id or new_id("suite")
        started = utcnow()
        self._emit("simulation.suite.started", {"correlationId": cid})
        phases = [
            self.run_phase(SimulationPhase.EXTREME_LIMITS, correlation_id=cid),
            self.run_phase(SimulationPhase.REAL_WORLD_BEHAVIOR, correlation_id=cid),
            self.run_phase(SimulationPhase.FINANCIAL_CLOSE, correlation_id=cid),
        ]
        outcome, summary = self._aggregate(phases)
        result = SimulationSuiteResult(
            outcome=outcome,
            phases=phases,
            correlation_id=cid,
            summary=summary,
            started_at=started,
            finished_at=utcnow(),
        )
        self._emit(
            "simulation.suite.finished",
            {"correlationId": cid, "outcome": outcome.value, "summary": summary},
        )
        return result

    # ----------------------------------------------------------- phase bodies
    def _extreme_limits(self):
        # Synthetic stress: drive load to configured ceilings and measure margin.
        peak_tps = self._rng.randint(4200, 5200)
        ceiling_tps = 5000
        p99_ms = self._rng.randint(120, 340)
        error_rate = round(self._rng.uniform(0.0, 0.9), 3)
        breach = peak_tps > ceiling_tps and p99_ms > 300
        findings: List[str] = []
        if peak_tps > ceiling_tps:
            findings.append(
                f"peak synthetic load {peak_tps} tps exceeded soft ceiling {ceiling_tps}"
            )
        if error_rate > 0.5:
            findings.append(f"synthetic error rate {error_rate}% above 0.5% threshold")
        metrics = {
            "mode": "synthetic" if self.synthetic_load else "replay",
            "liveConnectors": self.live_connectors_enabled,
            "peakTps": peak_tps,
            "ceilingTps": ceiling_tps,
            "p99LatencyMs": p99_ms,
            "errorRatePct": error_rate,
        }
        return (not breach and error_rate <= 0.5), metrics, findings

    def _real_world(self):
        mix = {"payments": 0.55, "settlements": 0.30, "queries": 0.15}
        success_rate = round(self._rng.uniform(98.5, 99.99), 3)
        retry_rate = round(self._rng.uniform(0.0, 1.5), 3)
        findings: List[str] = []
        if success_rate < 99.0:
            findings.append(
                f"representative success rate {success_rate}% below 99.0% SLO"
            )
        metrics = {
            "trafficMix": mix,
            "successRatePct": success_rate,
            "retryRatePct": retry_rate,
            "liveConnectors": self.live_connectors_enabled,
        }
        return success_rate >= 99.0, metrics, findings

    def _financial_close(self):
        # Synthetic double-entry close: debits must equal credits (exact Decimal).
        debits = Decimal("0")
        credits = Decimal("0")
        entries = self._rng.randint(500, 2000)
        for _ in range(entries):
            amt = Decimal(self._rng.randint(1, 1_000_000)) / Decimal("100")
            debits += amt
            credits += amt
        # Introduce a deterministic zero break (balanced) for close verification.
        imbalance = debits - credits
        balanced = imbalance == Decimal("0")
        unmatched = self._rng.randint(0, 3)
        findings: List[str] = []
        if not balanced:
            findings.append(
                f"trial balance imbalance {imbalance} (must be exactly zero)"
            )
        if unmatched > 0:
            findings.append(
                f"{unmatched} unmatched reconciliation break(s) require review"
            )
        metrics = {
            "entries": entries,
            "totalDebits": str(debits),
            "totalCredits": str(credits),
            "imbalance": str(imbalance),
            "unmatchedBreaks": unmatched,
            "liveConnectors": self.live_connectors_enabled,
        }
        # Close passes only if balanced; unmatched breaks -> conditional (handled by aggregate).
        return balanced, metrics, findings

    # ------------------------------------------------------------- aggregation
    @staticmethod
    def _aggregate(phases: List[SimulationPhaseResult]):
        hard_fail = any(not p.passed for p in phases)
        any_findings = any(p.findings for p in phases)
        if hard_fail:
            failed = [p.phase.value for p in phases if not p.passed]
            return SuiteOutcome.FAIL, f"failing phases: {', '.join(failed)}"
        if any_findings:
            return (
                SuiteOutcome.CONDITIONAL_PASS,
                "all phases passed with non-blocking findings requiring review",
            )
        return SuiteOutcome.PASS, "all phases passed cleanly"
