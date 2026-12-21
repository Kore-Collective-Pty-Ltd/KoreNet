# Runbook: Replay dead-lettered events

**Gated.** Replaying dead-lettered events is a privileged (`replay`) action —
authority-checked, idempotent, and re-publishes to the ORIGINAL topic verbatim.

## When to use

- Poison messages accumulated in a subscription's DLQ after a transient outage
  (e.g. fabric-proxy or an agent was down and handlers abandoned messages).

## Preconditions

- Root cause of the original failure is FIXED and verified (otherwise replay
  just re-dead-letters).
- The caller has the `replay` authority (operator / commander / system).
- Effects are idempotent — `DeadLetterReplayService` suppresses envelope ids it
  has already replayed, but downstream handlers must also be idempotent.

## Procedure

1. Drain the DLQ into a `DeadLetteredEvent[]` (topic + envelope per message).
2. Call `DeadLetterReplayService.replay(ctx, items)` with a context whose
   `actorRole` holds `replay` authority.
3. Inspect the `ReplayReceipt`: `{ replayed, skipped, replayedIds }`.
   - `skipped` = already-replayed ids (idempotency guard).
   - Any `REPLAY_PUBLISH_FAILED` error events ⇒ the target topic is still
     unhealthy; stop and re-triage.

## Fail-closed

- No `replay` authority → `GOVERNANCE_VIOLATION`, nothing is replayed.
- A publish failure is surfaced as an error event, never silently dropped.
