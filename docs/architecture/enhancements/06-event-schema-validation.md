# Rank 05 · #84 — Event Schema Validation

**TITLE:** Central Event Schema Registry & Validation Gate
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.50

## A. Business Value
Guarantees every event on the bus conforms to a registered, versioned JSON Schema —
preventing malformed events from poisoning consumers (which the doctrine treats as a
dead-letter-worthy failure). Enables safe schema evolution.

## B. Technical Purpose
Validate every published event against a registered schema before publish, and optionally
on consume; reject / dead-letter on violation with reason `schema-violation`.

## C. Architecture Design
- **Data plane:** validation at publish (in the `eventbus_publish` path + shared publisher lib) and on consume.
- **Governance:** schema changes gated + versioned; backward-compat enforced.
- **Compliance:** schema registry is the event contract of record.
- **Observability:** `schema.validation.failure` metric.

```mermaid
sequenceDiagram
  participant P as Producer
  participant V as Validator (publisher lib)
  participant R as Schema Registry
  participant SB as Service Bus
  P->>V: publish(event)
  V->>R: getSchema(eventType, version)  (cached)
  V-->>V: validate(event, schema)
  alt valid
    V->>SB: send
  else invalid
    V->>SB: deadletter (reason=schema-violation) + korenet-infrastructure-errors
  end
```

## D. Components
`svc-schema-registry`, publish-side validator (in EventBus MCP + shared publisher lib),
CI schema-compat check (referenced by the shared gate, substrate §6).

## E. APIs
```
POST /api/v1/schemas                 # register (gated, backward-compat checked)
GET  /api/v1/schemas/{type}/{version}
POST /api/v1/schemas/validate        # ad-hoc validate payload
```

## F. Event Contracts
Governs all `korenet.*.v*` types; the envelope's `dataSchemaRef` must resolve to a
registered schema.

## G. Data Models
```sql
CREATE SCHEMA IF NOT EXISTS eventing;
CREATE TABLE eventing.schema (
  event_type TEXT, version INT, json_schema JSONB NOT NULL,
  compat TEXT CHECK (compat IN ('BACKWARD','FORWARD','FULL','NONE')),
  registered_by TEXT, registered_at TIMESTAMPTZ, PRIMARY KEY(event_type,version));
```

## H. Security Controls
Registration gated + audited; schemas signed with the same bundle-signing key.

## I. Governance Controls
Backward-compat enforced — no breaking change without a new major version; additive
(optional field) changes always allowed.

## J. Audit Controls
Validation failures → `korenet-infrastructure-errors` + dead-letter with reason;
registration events LICK-anchored.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** registry schema + API; register canonical envelope + top error event types; validate in **warn mode** (log-only).
**Phase 2 — Production:** shared publisher lib enforces validation before send.
**Phase 3 — Scale:** all event types registered; CI compat check in the gate.
**Phase 4 — Enterprise:** consumer-side strict mode + auto-dead-letter.

## L. Test Strategy
Compat matrix tests (add optional field OK; remove required field blocked); invalid payload
rejected pre-publish; warn→enforce migration test.

## M. Rollout Strategy
Warn mode for one release → enforce publish-side → enforce consume-side.

## N. Risk Analysis
Over-strict validation blocks legitimate events during evolution — **MEDIUM**.

## O. Safer Alternative
Publish in warn mode first (log, don't block) for one release, then enforce; always permit
additive changes; per-topic enforce toggle for staged rollout.
