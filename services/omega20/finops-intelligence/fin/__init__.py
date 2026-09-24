"""KoreNet Omega 20 — Platform FinOps Intelligence (FIN).

A read-only / propose-only cloud-cost intelligence layer. FIN ingests Azure
resource usage, cost records, budgets, and commitment coverage, then produces
explainable, LICK-signed intelligence: rightsizing recommendations, idle-resource
detection, cost-anomaly detection, budget forecasting, and commitment-coverage
gap analysis. It PROPOSES gated rightsize / deallocate / budget / commitment
runbooks but resizes, deallocates, and purchases nothing.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * FIN makes NO change and spends nothing. It scores and recommends; humans +
    gated runbooks act. Every action is a PROPOSAL carrying the runbook
    confirmation phrase.
  * All money is Decimal, never float. Scoring is deterministic and explainable.
  * Every error is logged as structured JSON and routed to
    `korenet-infrastructure-errors`.
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega20-finops-intelligence"
