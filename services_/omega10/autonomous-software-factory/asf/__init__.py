"""KoreNet Omega 10 — Autonomous Software Factory (ASF).

A read-only / propose-only software-delivery intelligence layer. ASF observes
the delivery pipeline (CI workflow runs, pull requests, test results, and
deployments) and produces explainable, LICK-signed intelligence: pipeline
health scoring, flaky-test detection, PR risk scoring, DORA delivery metrics,
and deployment-readiness assessment. It PROPOSES gated pipeline/PR/deploy
runbooks but merges, deploys, and triggers nothing.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * ASF makes NO delivery decision and executes nothing. It scores and
    recommends; humans + gated runbooks act. Every action is a PROPOSAL
    carrying the runbook confirmation phrase.
  * Scoring is deterministic and explainable (auditable): every score records
    its contributing factors.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-autonomous-software-factory"
