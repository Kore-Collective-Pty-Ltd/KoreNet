"""KoreNet Omega 10 — Autonomous Incident Commander (AIC).

A read-only, fail-closed incident intelligence layer that correlates health,
settlement, and error signals across the fleet into deduplicated INCIDENTS,
classifies severity, assembles a timeline, recommends an incident-commander
role, drafts operator comms (SITREP + status updates), and orchestrates the
response by AGGREGATING gated remediation runbook proposals.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * AIC NEVER executes payments, settlements, or state-changing runbooks. It
    correlates, classifies, drafts comms, and PROPOSES gated runbooks. Every
    proposal carries the exact confirmation phrase; execution runs only through
    the runbook-executor after a human confirms (+ PNR preflight).
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-incident-commander"
