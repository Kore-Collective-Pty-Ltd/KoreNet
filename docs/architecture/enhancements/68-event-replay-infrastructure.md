# Rank 67 · #85 — Event Replay Infrastructure

**TITLE:** Event Replay Infrastructure
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Replay historical events to rebuild read models, onboard new consumers, reproduce incidents, or
recover from consumer bugs — without re-triggering side effects. Turns the event log into a
durable, replayable system-of-record.

## B. Technical Purpose
Persist an ordered, immutable event archive and provide scoped, side-effect-safe replay into
isolated consumers, with idempotency + a hard block on replaying money-movement side effects.

## C. Architecture Design
- **Control plane:** replay controller.
- **Data plane:** event archive → replay stream to target consumer.
- **Reliability:** dominant.
- **Security:** replay cannot trigger real financial actions.

```mermaid
sequenceDiagram
  participant Arc as Event Archive
  participant RC as Replay Controller
  participant Tgt as Target consumer (isolated)
  RC->>Arc: select(scope: type/time/correlationId)
  RC->>Tgt: replay (marked replay=true)
  Note over Tgt: replay-aware -> no external side effects\n(no payment/settlement calls)
```

## D. Components
Event archive (Event Hub capture / blob), replay controller, scope selector, replay-mode flag
propagation, idempotency guard, side-effect suppressor for financial consumers.

## E. APIs
```
POST /api/v1/replay                    # {scope, target} gated
GET  /api/v1/replay/{id}/status
```

## F. Event Contracts
Replayed events carry `replay: true` + original `eventId`; emits `korenet.replay.started.v1`,
`korenet.replay.completed.v1`.

## G. Data Models
```sql
CREATE TABLE eventing.replay_job (
  replay_id UUID PRIMARY KEY, scope JSONB, target TEXT, mode TEXT, state TEXT,
  events_replayed BIGINT, started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ);
```

## H. Security Controls
Replay to production money consumers forbidden; targets isolated; replay flag enforced so
consumers suppress external side effects.

## I. Governance Controls
Replay gated (#25) for production targets; scope bounded; financial side-effect suppression mandatory.

## J. Audit Controls
Replay jobs anchored; replayed events distinguishable from originals (never double-count).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** event archive + replay into a dev/isolated consumer.
**Phase 2 — Production:** replay-mode flag + side-effect suppression; scope selector.
**Phase 3 — Scale:** rebuild read models; incident reproduction; gated prod-target replay.
**Phase 4 — Enterprise:** point-in-time system reconstruction; cross-region archive.

## L. Test Strategy
Replay rebuilds read model correctly; no external side effect fired during replay; money
consumer refuses replayed events; replayed events not double-counted.

## M. Rollout Strategy
Dev replay → read-model rebuild → gated prod-target.

## N. Risk Analysis
Replay triggers duplicate real payments/settlements — **CRITICAL**.

## O. Safer Alternative
Replay flag is mandatory + financial consumers hard-refuse `replay:true` events at their
boundary; replay to any production money path is simply not permitted by the controller.
