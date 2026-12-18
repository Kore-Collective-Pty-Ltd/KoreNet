# Rank 26 · #19 — Resilient Retry Framework

**TITLE:** Resilient Retry Framework
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.00

## A. Business Value
Standardized, safe retry/backoff/circuit-breaking across all fleet services and workflows —
improves reliability without the catastrophic risk of blindly retrying money-movement
operations. Reduces transient-failure incidents and on-call load.

## B. Technical Purpose
Provide a shared resilience pipeline (Polly v8 / tenacity) with idempotency enforcement,
classified retry policies, and hard non-retry rules for non-idempotent financial operations.

## C. Architecture Design
- **Control plane:** policy config per operation class.
- **Data plane:** in-process resilience pipeline + idempotency store.
- **Reliability:** dominant.
- **Observability:** retry counts, breaker state, exhaustion events.

```mermaid
C4Component
  title Resilient Retry
  Container(sdk,"Resilience SDK","Polly/tenacity","retry+breaker+timeout")
  ContainerDb(idem,"Idempotency Store","Redis","dedupe keys")
  Rel(sdk,idem,"check/set idempotency key")
```

## D. Components
Resilience SDK, per-operation policy registry, idempotency-key store (Redis), breaker-state
telemetry, retry-exhaustion → DLQ (#86) bridge.

## E. APIs
```
executeWithResilience(operationClass, idempotencyKey, fn)   # SDK
GET /health/breakers    # circuit-breaker states
```

## F. Event Contracts
`korenet.retry.exhausted.v1` → mapped error topic; `korenet.breaker.opened.v1`
→ `korenet-infrastructure-errors`.

## G. Data Models
```sql
-- Redis: idem:{operationClass}:{key} -> {status, result-ref, ttl}
```

## H. Security Controls
Idempotency keys namespaced; no secrets in retryable payload logs.

## I. Governance Controls
Non-idempotent financial ops (payment submit, settlement) are classified **non-retryable** by
policy — retry requires proven idempotency key acknowledged by the downstream.

## J. Audit Controls
Retry attempts + exhaustion logged with correlationId; breaker transitions recorded.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** resilience SDK with retry+timeout for read/observability calls.
**Phase 2 — Production:** circuit breakers; idempotency store; policy registry.
**Phase 3 — Scale:** fleet-wide adoption; retry-exhaustion → DLQ (#86); breaker telemetry.
**Phase 4 — Enterprise:** adaptive backoff; bulkhead isolation; regional failover hooks (#96).

## L. Test Strategy
Transient error retried within cap; breaker opens on threshold; non-idempotent op NOT retried;
duplicate idempotency key returns cached result (no re-execution).

## M. Rollout Strategy
Reads first → idempotent writes → never-retry class for money ops.

## N. Risk Analysis
Retrying a payment submit → duplicate settlement — **CRITICAL**.

## O. Safer Alternative
Hard allowlist: only operations with a proven idempotency contract may retry; money paths
default to no-retry + surface to HITL; breaker prefers fail-closed on money paths.
