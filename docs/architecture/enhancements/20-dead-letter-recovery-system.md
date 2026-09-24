# Rank 19 · #86 — Dead Letter Recovery System

**TITLE:** Dead Letter Recovery System (DLQ triage + replay)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.10

## A. Business Value
Turns Service Bus dead-letter queues from silent black holes into a governed recovery
workflow — no compliance-relevant event is ever lost. Prevents the "silent error
suppression" the doctrine explicitly forbids.

## B. Technical Purpose
Continuously drain DLQs, classify failure reasons, and provide gated replay/repair/discard
with full audit — for every topic subscription.

## C. Architecture Design
- **Control plane:** DLQ triage service.
- **Data plane:** reads DLQ (peek-lock), writes recovery outcome.
- **Observability:** dominant — DLQ depth + age + reason breakdown.
- **Compliance:** every dead-lettered event accounted for.

```mermaid
sequenceDiagram
  participant DLQ as Subscription DLQ
  participant T as Triage Service
  participant Op as Operator (gated)
  participant Topic as Original Topic
  T->>DLQ: receive (peek-lock)
  T-->>T: classify(reason)
  alt auto-recoverable (transient)
    T->>Topic: republish -> complete DLQ msg
  else needs decision
    T->>Op: recovery case (replay/repair/discard)
    Op->>T: gated decision
  end
```

## D. Components
DLQ drainer (per-subscription), reason classifier, recovery case store, gated
replay/repair/discard actions (via runbook-executor for discards).

## E. APIs
```
GET  /api/v1/dlq                       # depth/age/reason per subscription
GET  /api/v1/dlq/messages?sub=..       # dead-lettered messages
POST /api/v1/dlq/replay/{msgId}        # republish (gated for money topics)
POST /api/v1/dlq/discard/{msgId}       # gated runbook + justification
```

## F. Event Contracts
`korenet.dlq.captured.v1`, `korenet.dlq.replayed.v1`, `korenet.dlq.discarded.v1`.

## G. Data Models
```sql
CREATE TABLE eventing.dlq_case (
  case_id UUID PRIMARY KEY, subscription TEXT, original_msg_id TEXT, dead_letter_reason TEXT,
  correlation_id UUID, payload JSONB, state TEXT, disposition TEXT,
  captured_at TIMESTAMPTZ, resolved_at TIMESTAMPTZ);
```

## H. Security Controls
Replay to money/settlement topics is gated (runbook); payloads classified; no PII in logs.

## I. Governance Controls
Discard requires justification + gated runbook + anchor; auto-replay limited to
classified-transient reasons with retry cap.

## J. Audit Controls
Every capture/replay/discard anchored (#70); DLQ age SLO tracked (breach → alert).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** DLQ depth/age dashboard + manual message inspection for error topics.
**Phase 2 — Production:** reason classifier; gated replay; discard via runbook.
**Phase 3 — Scale:** auto-replay of transient failures with backoff; all subscriptions.
**Phase 4 — Enterprise:** correlation to root incident; bulk recovery with quorum.

## L. Test Strategy
Poison message → DLQ → case opened; transient reason auto-replayed within cap; discard
requires runbook; replay preserves correlationId + ordering constraints.

## N. Rollout Strategy
Observe → manual recovery → auto-replay transient only.

## N. Risk Analysis
Blind auto-replay of a money event causes duplicate settlement — **CRITICAL**.

## O. Safer Alternative
Idempotency-key check before any replay to money/settlement topics; those topics never
auto-replay — always gated human decision; discard is irreversible → highest quorum.
