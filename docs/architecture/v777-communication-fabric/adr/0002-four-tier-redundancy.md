# ADR 0002 — Four-tier redundancy ladder for every path

**Status:** Accepted · 2026-07-21

## Context

The requirement is that messages survive endpoint failure with defined primary →
secondary → tertiary → quaternary fallbacks (Teams/Graph → Service Bus → Event Hub →
Event Grid). We must decide whether redundancy is per-path or global, and how delivery is
considered complete.

## Decision

Redundancy is **global and mandatory** for every communication path. A logical message is
delivered when **any** tier acks it; the winning tier is recorded in the envelope. Only
full exhaustion of all four tiers dead-letters the message, with a mandatory reason to
`korenet-infrastructure-errors`. Retry is exponential backoff (8 attempts, base 200 ms,
max 30 s, jitter); dedup window 600 s on `(messageId, correlationId)`; idempotency key
per operation.

## Consequences

- Zero message loss for single- and double-tier failures.
- Standing cost for tertiary/quaternary capacity (mitigated: min capacity + auto-inflate
  on failover — see [10-cost-model.md](../10-cost-model.md)).
- Consumers must be idempotent (already required by doctrine).
