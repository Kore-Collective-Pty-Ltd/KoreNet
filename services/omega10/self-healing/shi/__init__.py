"""KoreNet Omega 10 — Self-Healing Infrastructure (SHI).

A read-only, fail-closed platform-health intelligence layer that DETECTS,
DIAGNOSES, and PROPOSES remediation for unhealthy conditions across the KoreNet
fleet (crash-looping pods, failed/stalled rollouts, degraded services, stale
event flows, SLA/latency regressions).

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * SHI NEVER mutates cluster or settlement state. Every remediation is a
    PROPOSAL carrying the exact runbook confirmation phrase; execution is
    performed only by the runbook-executor after a human confirms (+ PNR gate).
  * SHI reads health signals, scores service health, detects anomalies,
    correlates root cause, and proposes gated self-healing runbooks.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-self-healing"
