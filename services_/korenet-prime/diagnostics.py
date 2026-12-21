"""Agent Diagnostics & AI observability engine (capabilities #24/#25/#29) — READ-ONLY.

Ingests per-agent runtime *telemetry samples* (each: latency_ms, success flag,
optional tokens, optional quality_score in [0,1], optional correlationId /
timestamp) and computes DETERMINISTIC, explainable rollups that answer three
operator questions:

  * #24 AI OBSERVABILITY — how is the model/agent behaving quantitatively?
    (latency p50/p95/p99, throughput, token usage, sample volume)
  * #25 AGENT DIAGNOSTICS — is a given agent HEALTHY / DEGRADED / UNHEALTHY, and
    why (error rate, latency SLO breach, quality dip)?
  * #29 AI QUALITY SCORING — a composite quality/health score in [0, 1] derived
    from success rate, response quality, and latency-against-SLO.

This is complementary to, and does NOT duplicate, ``CommandCentre``:
  * CommandCentre tracks coarse *heartbeat* status (healthy/degraded/down),
    alerts, compliance and risk rollups — presence + posture signals.
  * AgentDiagnostics tracks fine-grained *performance* telemetry — the
    quantitative latency/quality/throughput view that sits underneath posture.

Doctrine (AGENTS.md / shadow-mode-governance):
  * READ-ONLY observability. It records + summarizes telemetry only; it NEVER
    executes, approves, or reverses any payment, settlement, or state change.
  * FAIL_CLOSED: malformed samples raise ``DiagnosticsError`` (NO_SILENT_FAILURES);
    nothing is silently coerced or dropped.
  * DETERMINISTIC: identical samples -> identical rollups (stable ordering,
    nearest-rank percentiles, tie-break by sample sequence), so it is fully
    testable and auditable.
"""

from __future__ import annotations

import math
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

# Health / quality status vocabulary (distinct from CommandCentre's heartbeat set).
DIAGNOSTIC_STATUSES = ("HEALTHY", "DEGRADED", "UNHEALTHY")

# Retain at most this many most-recent samples per agent (bounded memory).
_DEFAULT_MAX_SAMPLES = 2000

# Default latency SLO (p95 target, milliseconds) used to score latency health
# when a caller does not override it.
_DEFAULT_LATENCY_SLO_MS = 1000.0

# Composite score weights (renormalized when quality telemetry is absent).
_W_SUCCESS = 0.5
_W_QUALITY = 0.3
_W_LATENCY = 0.2

# Status thresholds (evaluated worst-first; deterministic).
_UNHEALTHY_ERROR_RATE = 0.10
_UNHEALTHY_QUALITY = 0.50
_UNHEALTHY_HEALTH = 0.50
_DEGRADED_ERROR_RATE = 0.02
_DEGRADED_QUALITY = 0.80
_DEGRADED_HEALTH = 0.80


class DiagnosticsError(ValueError):
    """Raised on invalid telemetry input. Fail-closed; never silently coerced."""


def _now() -> float:
    return datetime.now(timezone.utc).timestamp()


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def _require_agent(agent_id: Any) -> str:
    if not isinstance(agent_id, str) or not agent_id.strip():
        raise DiagnosticsError("agentId must be a non-empty string")
    return agent_id.strip()


def _percentile(sorted_values: List[float], pct: float) -> float:
    """Nearest-rank percentile (deterministic). ``sorted_values`` must be sorted
    ascending and non-empty; ``pct`` in (0, 100]."""
    n = len(sorted_values)
    rank = math.ceil((pct / 100.0) * n)
    rank = min(max(rank, 1), n)
    return sorted_values[rank - 1]


class AgentDiagnostics:
    """In-memory, thread-safe, deterministic per-agent telemetry aggregator."""

    def __init__(
        self,
        max_samples: int = _DEFAULT_MAX_SAMPLES,
        latency_slo_ms: float = _DEFAULT_LATENCY_SLO_MS,
    ) -> None:
        if max_samples <= 0:
            raise DiagnosticsError("max_samples must be positive")
        if latency_slo_ms <= 0:
            raise DiagnosticsError("latency_slo_ms must be positive")
        self._max_samples = max_samples
        self._latency_slo_ms = float(latency_slo_ms)
        self._lock = threading.Lock()
        # agent_id -> deque[sample dict]
        self._samples: Dict[str, Deque[Dict[str, Any]]] = {}
        # monotonic ingest counter -> stable tie-break / audit sequence
        self._seq = 0

    # ------------------------------------------------------------------ ingest
    def ingest(
        self,
        agent_id: str,
        latency_ms: Any,
        success: Any,
        tokens: Any = None,
        quality_score: Any = None,
        correlation_id: Optional[str] = None,
        timestamp: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Record one telemetry sample for ``agent_id``. Returns the stored sample.

        Fail-closed validation:
          * latency_ms: finite number >= 0
          * success: bool
          * tokens: optional int >= 0
          * quality_score: optional number in [0, 1]
        """
        aid = _require_agent(agent_id)

        try:
            latency = float(latency_ms)
        except (TypeError, ValueError):
            raise DiagnosticsError("latency_ms must be a number")
        if not math.isfinite(latency) or latency < 0:
            raise DiagnosticsError("latency_ms must be a finite value >= 0")

        if not isinstance(success, bool):
            raise DiagnosticsError("success must be a boolean")

        tok: Optional[int] = None
        if tokens is not None:
            if isinstance(tokens, bool) or not isinstance(tokens, int):
                raise DiagnosticsError("tokens must be an integer when provided")
            if tokens < 0:
                raise DiagnosticsError("tokens must be >= 0")
            tok = tokens

        quality: Optional[float] = None
        if quality_score is not None:
            try:
                quality = float(quality_score)
            except (TypeError, ValueError):
                raise DiagnosticsError("quality_score must be a number when provided")
            if not math.isfinite(quality) or quality < 0.0 or quality > 1.0:
                raise DiagnosticsError("quality_score must be within [0, 1]")

        ts = float(timestamp) if timestamp is not None else _now()

        with self._lock:
            self._seq += 1
            sample = {
                "seq": self._seq,
                "agentId": aid,
                "latencyMs": latency,
                "success": success,
                "tokens": tok,
                "qualityScore": quality,
                "correlationId": correlation_id,
                "ts": ts,
            }
            bucket = self._samples.get(aid)
            if bucket is None:
                bucket = deque(maxlen=self._max_samples)
                self._samples[aid] = bucket
            bucket.append(sample)
        return dict(sample)

    # ----------------------------------------------------------------- scoring
    def _rollup(self, aid: str, samples: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compute the deterministic rollup for one agent's ordered samples."""
        count = len(samples)
        successes = sum(1 for s in samples if s["success"])
        errors = count - successes
        success_rate = successes / count
        error_rate = errors / count

        latencies = sorted(s["latencyMs"] for s in samples)
        p50 = _percentile(latencies, 50.0)
        p95 = _percentile(latencies, 95.0)
        p99 = _percentile(latencies, 99.0)
        mean_latency = sum(latencies) / count

        quality_values = [s["qualityScore"] for s in samples if s["qualityScore"] is not None]
        avg_quality: Optional[float] = (
            sum(quality_values) / len(quality_values) if quality_values else None
        )

        token_values = [s["tokens"] for s in samples if s["tokens"] is not None]
        total_tokens = sum(token_values) if token_values else 0
        avg_tokens: Optional[float] = (
            total_tokens / len(token_values) if token_values else None
        )

        # Throughput over the observed span (samples / second). A single sample
        # (or zero span) has undefined rate -> reported as None, not a fake value.
        ts_values = [s["ts"] for s in samples]
        span = max(ts_values) - min(ts_values)
        throughput_per_sec: Optional[float] = (
            round(count / span, 6) if span > 0 else None
        )

        # Latency health factor in [0, 1]: 1.0 while p95 within SLO, decaying to 0
        # as p95 reaches 2x the SLO. Deterministic, monotonic.
        latency_factor = 1.0 - (p95 - self._latency_slo_ms) / self._latency_slo_ms
        latency_factor = min(max(latency_factor, 0.0), 1.0)

        # Composite health score. When no quality telemetry exists, its weight is
        # redistributed proportionally across the remaining factors (no fabricated
        # quality value is assumed).
        if avg_quality is not None:
            health = (
                _W_SUCCESS * success_rate
                + _W_QUALITY * avg_quality
                + _W_LATENCY * latency_factor
            )
        else:
            denom = _W_SUCCESS + _W_LATENCY
            health = (_W_SUCCESS * success_rate + _W_LATENCY * latency_factor) / denom
        health = round(min(max(health, 0.0), 1.0), 6)

        status = self._classify(error_rate, avg_quality, p95, health)

        return {
            "agentId": aid,
            "sampleCount": count,
            "successCount": successes,
            "errorCount": errors,
            "successRate": round(success_rate, 6),
            "errorRate": round(error_rate, 6),
            "latencyMs": {
                "p50": round(p50, 6),
                "p95": round(p95, 6),
                "p99": round(p99, 6),
                "mean": round(mean_latency, 6),
                "max": round(latencies[-1], 6),
                "min": round(latencies[0], 6),
            },
            "latencySloMs": self._latency_slo_ms,
            "latencySloBreached": p95 > self._latency_slo_ms,
            "throughputPerSec": throughput_per_sec,
            "avgQualityScore": round(avg_quality, 6) if avg_quality is not None else None,
            "totalTokens": total_tokens if token_values else None,
            "avgTokens": round(avg_tokens, 6) if avg_tokens is not None else None,
            "healthScore": health,
            "status": status,
            "firstSampleAt": _iso(min(ts_values)),
            "lastSampleAt": _iso(max(ts_values)),
        }

    def _classify(
        self,
        error_rate: float,
        avg_quality: Optional[float],
        p95: float,
        health: float,
    ) -> str:
        """Deterministic worst-first status classification."""
        if (
            error_rate > _UNHEALTHY_ERROR_RATE
            or (avg_quality is not None and avg_quality < _UNHEALTHY_QUALITY)
            or health < _UNHEALTHY_HEALTH
        ):
            return "UNHEALTHY"
        if (
            error_rate > _DEGRADED_ERROR_RATE
            or (avg_quality is not None and avg_quality < _DEGRADED_QUALITY)
            or p95 > self._latency_slo_ms
            or health < _DEGRADED_HEALTH
        ):
            return "DEGRADED"
        return "HEALTHY"

    # -------------------------------------------------------------- read paths
    def agent_report(self, agent_id: str) -> Dict[str, Any]:
        """Per-agent diagnostic rollup. Raises if the agent has no samples."""
        aid = _require_agent(agent_id)
        with self._lock:
            bucket = self._samples.get(aid)
            samples = list(bucket) if bucket else []
        if not samples:
            raise DiagnosticsError(f"no telemetry recorded for agent: {aid}")
        samples.sort(key=lambda s: s["seq"])
        return self._rollup(aid, samples)

    def fleet_report(self) -> Dict[str, Any]:
        """Fleet-wide rollup: one entry per agent (sorted by agentId) plus a
        deterministic aggregate summary. Empty fleet is a valid, explicit state."""
        with self._lock:
            snapshot = {
                aid: list(bucket) for aid, bucket in self._samples.items() if bucket
            }
        agents: List[Dict[str, Any]] = []
        for aid in sorted(snapshot):
            ordered = sorted(snapshot[aid], key=lambda s: s["seq"])
            agents.append(self._rollup(aid, ordered))

        status_counts = {s: 0 for s in DIAGNOSTIC_STATUSES}
        for a in agents:
            status_counts[a["status"]] += 1

        total_samples = sum(a["sampleCount"] for a in agents)
        total_errors = sum(a["errorCount"] for a in agents)
        fleet_error_rate = round(total_errors / total_samples, 6) if total_samples else 0.0
        fleet_health = (
            round(sum(a["healthScore"] for a in agents) / len(agents), 6)
            if agents
            else 1.0
        )
        # Fleet status = the worst agent status present (fail-closed posture).
        if status_counts["UNHEALTHY"]:
            fleet_status = "UNHEALTHY"
        elif status_counts["DEGRADED"]:
            fleet_status = "DEGRADED"
        else:
            fleet_status = "HEALTHY"

        return {
            "agentCount": len(agents),
            "totalSamples": total_samples,
            "totalErrors": total_errors,
            "fleetErrorRate": fleet_error_rate,
            "fleetHealthScore": fleet_health,
            "fleetStatus": fleet_status,
            "statusCounts": status_counts,
            "agents": agents,
            "generatedAt": _iso(_now()),
        }

    def agents(self) -> List[str]:
        """Sorted list of agent ids with recorded telemetry."""
        with self._lock:
            return sorted(aid for aid, b in self._samples.items() if b)
