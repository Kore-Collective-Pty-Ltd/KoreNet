"""KoreNet Omega 10 — AI Compliance Mesh (ACM).

A read-only, shadow-mode compliance intelligence layer. ACM ingests compliance
signals (party/KYC records, sanctions/PEP screening results, transaction events,
regulatory obligations) and produces a compliance posture: sanctions/PEP
screening evaluation, KYC-completeness scoring, rule-based transaction
monitoring alerts (structuring, velocity, threshold, high-risk corridor, round
amounts), and regulatory obligation tracking. It PROPOSES gated remediation
runbooks (hold, KYC remediation, SAR-file review) but decides/executes nothing.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * ACM makes NO compliance DECISION and executes nothing. It never blocks a
    payment, files a SAR, or holds a party. Every action is a PROPOSAL carrying
    the runbook confirmation phrase; a human compliance officer + the
    runbook-executor act (+ PNR preflight where money-adjacent).
  * Screening/monitoring is deterministic and explainable (auditable AI).
  * Every error is logged as structured JSON and routed to
    `korenet-compliance-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-compliance-mesh"
