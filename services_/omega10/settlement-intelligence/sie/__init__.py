"""KoreNet Omega 10 — Settlement Intelligence Engine (SIE).

A read-only intelligence layer over the KoreNet settlement observability
surface (totals, pending, reconciliation, exceptions, SLA). SIE produces:

  * Settlement certainty scoring (probability a settlement completes on time)
  * Settlement outcome prediction (COMPLETE / DELAYED / FAILED with drivers)
  * Reconciliation break intelligence (classification + clustering + root cause)
  * Exception root-cause clustering
  * Predictive SLA breach forecasting
  * Liquidity-at-risk estimation

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * SIE NEVER triggers, approves, or reverses a payment or settlement.
  * SIE only READS upstream observability and PROPOSES gated runbooks.
  * Every error is logged as structured JSON and routed to the mapped
    Azure Service Bus topic (korenet-settlement-errors).
  * Every authoritative output carries a correlationId and a LICK signature.
  * Monetary values use decimal.Decimal — never IEEE-754 float.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-settlement-intelligence"
