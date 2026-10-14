# GAS_RECOVERY_RUNBOOK

Generated: 2026-10-14T06:04:48.503465+00:00 — commit `65830a0f8414141c314954c63731298fac69985b`

## Restart

Pod reschedule is safe: state lives in `gas.*` (MSSQL) or, in volatile
degraded mode, in memory (acknowledged data-loss boundary — deploy with
SQL configured for durable semantics).

## Outbox recovery

Unpublished rows in `gas.outbox` are reclaimed by the dispatcher on the
next sweep (`GAS_OUTBOX_DISPATCH_SECONDS`). At-least-once semantics —
consumers must dedupe on `correlationId` + `eventType` + payload ids.

## Genesis recovery

`gas.genesis_state` (singleton row) is the source of truth;
`gas.genesis_transition` is the immutable transition log. To re-run a
blocked transition, satisfy its evidence and call `/genesis/advance`.
To roll back, operators insert the prior state row — an audited,
human-authorized operation only.

## Persistence recovery

Restore the `gas` schema from the last verified backup, then re-apply
migrations idempotently (the migration guards on `OBJECT_ID`). Receipts
are immutable evidence — never rewrite them; re-ingest instead (ingest
is idempotent on `(tenant, transaction, receiptId)`).

## Degraded modes (honest)

| Dependency lost | Behavior |
|---|---|
| SQL | volatile store, `durable=false`, readiness 503 |
| Service Bus | outbox queues locally, dispatcher retries |
| KoreChain RPC | GENESIS_BLOCK07_VERIFICATION stays BLOCKED |
| JWT key (auth enforced) | mutating routes 503 fail-closed |
| LICK keys missing | receipts unverifiable → rejected; cert unsigned |
