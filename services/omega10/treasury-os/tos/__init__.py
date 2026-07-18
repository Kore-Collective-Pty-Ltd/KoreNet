"""KoreNet Omega 10 — Treasury Operating System (TOS).

A read-only, shadow-mode treasury observability + intelligence layer. TOS
ingests treasury positions (nostro/vostro balances, currency positions,
intraday liquidity, pending obligations, reserves) and computes net positions,
available liquidity, a liquidity-coverage ratio, funding-gap forecasts, and
concentration risk. It PROPOSES gated funding/rebalance runbooks but never
moves money.

DOCTRINE (fail-closed, NO_SILENT_FAILURES):
  * TOS performs NO financial execution. It never funds, transfers, sweeps, or
    rebalances. Every action is a PROPOSAL carrying the runbook confirmation
    phrase; execution is performed only by the runbook-executor after a human
    confirms (+ PNR preflight).
  * All monetary values use decimal.Decimal — never IEEE-754 float.
  * Every error is logged as structured JSON and routed to
    `korenet-settlement-errors` (treasury/funding is settlement-domain).
  * Every authoritative output carries a correlationId and a LICK signature.
"""

from __future__ import annotations

__version__ = "1.0.0"
SERVICE_NAME = "omega10-treasury-os"
