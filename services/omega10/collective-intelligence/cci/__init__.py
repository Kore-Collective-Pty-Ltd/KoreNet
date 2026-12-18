"""KoreNet Omega 10 — Cross-Agent Collective Intelligence (CCI).

A read-only fleet-cognition layer. CCI ingests agent insights (observations /
recommendations), a capability directory, proposals, and votes, then computes
reputation-weighted consensus/quorum scores, clusters and synthesises insights,
routes tasks to the best-fit agents, and produces collective recommendations
with an explicit dissent view. It PROPOSES gated escalation/assignment runbooks
but decides and executes nothing.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * CCI makes NO decision and executes nothing. It aggregates and recommends;
    humans + gated runbooks act. Every action is a PROPOSAL carrying the runbook
    confirmation phrase.
  * Aggregation is deterministic and explainable (auditable collective AI):
    every score records its contributing agents + weights.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-collective-intelligence"
