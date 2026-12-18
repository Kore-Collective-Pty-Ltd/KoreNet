"""KoreNet Omega 10 — Planetary Observability Mesh (POM).

A read-only, planet-scale observability intelligence layer. POM ingests
per-region service signals (latency percentiles, error rate, saturation,
request rate), region capacity profiles, and SLO targets, then computes a
capacity-weighted global-health rollup, SLO error-budget burn-rate, MAD-based
per-region anomaly detection, cross-region correlated-incident detection, and a
fleet-wide weighted latency rollup. It PROPOSES gated failover / traffic-shift
runbooks but decides and executes nothing.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * POM makes NO operational decision and executes nothing. It observes,
    correlates, and recommends; humans + gated runbooks act. Every action is a
    PROPOSAL carrying the runbook confirmation phrase.
  * Analysis is deterministic and explainable (auditable observability AI):
    anomaly detection is the Iglewicz-Hoaglin modified z-score (median + MAD),
    health/burn rollups are capacity-weighted arithmetic — every output records
    its inputs.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature
    (NO_SIGNATURE_NO_TRUST).
"""
