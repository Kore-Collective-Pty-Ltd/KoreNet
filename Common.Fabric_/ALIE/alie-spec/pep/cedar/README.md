# ALIE PEP - Cedar Policy

## Overview

Cedar policy alternative for the ALIE Policy Enforcement Point. Cedar provides a declarative, analyzable authorization language developed by AWS.

## Files

| File | Purpose |
|------|---------|
| `alie_pep.cedar` | Cedar policy with forbid/permit rules for ALIE execution authorization |

## Decision Model

Cedar uses a **default-deny** model:
- `forbid` rules take precedence over `permit` rules
- If no `permit` rule matches, the action is denied
- If both `forbid` and `permit` match, `forbid` wins

## Entity Model

| Entity Type | Description |
|-------------|-------------|
| `ALIE::Engine` | The autonomous engine principal |
| `ALIE::HumanApprover` | Human override principal with `.role` attribute |
| `Action::ExecuteTrade` | Submit a trade execution |
| `Action::ViewDecision` | Read decision records |
| `Action::ViewExecution` | Read execution records |
| `Action::ViewObjective` | Read objectives |
| `Action::ViewAuditTrail` | Read audit trail |
| `Action::ViewTelemetry` | Read telemetry |

## Context Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `context.market_regime` | string | Current market condition: normal, volatile, stressed |
| `context.risk_flags.var_breached` | boolean | VaR limit breach active |
| `context.risk_flags.liquidity_floor_breached` | boolean | Liquidity floor breach active |
| `context.risk_flags.volatility_cap_breached` | boolean | Volatility cap breach active |
| `context.counterparty_limit` | number | Per-order cap for the routing venue (channel cap, not a credit line) |
| `context.venue_kind` | string | `DEALER` (venue is its own credit counterparty) or `PLATFORM` (routes only) |
| `context.executing_counterparty_is_dealer` | boolean | Whether the named executing counterparty is a configured dealer |
| `context.executing_counterparty_limit` | number | Credit limit of the dealer that fills; binds on `PLATFORM` orders |

## Resource Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `resource.instrument` | string | Instrument identifier |
| `resource.venue` | string | Execution venue |
| `resource.notional` | number | Order notional amount |
| `resource.side` | string | buy or sell |

## Testing

```bash
cedar evaluate --policies alie_pep.cedar --entities entities.json --request request.json
```
