# Operations Guide — Continental Bridge / Ledger Live / Arena

## Components

| Service | Port | Path | Role |
|---|---|---|---|
| continental-bridge | 8080 | `/api/v1/bridge/*` | connectivity + routing decisions |
| payment-confirmation-fabric | 8080 | `/ledger/*`, `/payments/*`, `/nostro/*` | ledger truth, reconciliation, confirmation |
| arena | 8080 | `/api/v1/arena/*`, `/` | operational command |

## Health

```
GET /health   — liveness (always-ok if process up)
GET /readyz   — readiness (fail-closed: lists every unmet check)
```

Arena `/readyz` requires: auth enforced, JWT key, audit persistence (when
required), PCF + bridge base URLs configured. PCF `/readyz` adds: evidence DB
reachable, durable ledger store, source registry, ingest auth, event transport.

## First response

1. Arena `/api/v1/arena/status` — aggregate upstream truth.
2. Workspaces — `/api/v1/arena/workspaces` is persona-scoped.
3. Incident path — `open-incident` (CASE) → exception case → investigation.

## AuthN/Z

Fleet JWT (RS256, `korenet-fleet`) + LICK headers. Arena personas come from
verified role claims (`arena.payments-ops`, `arena.super-admin`, …).
Unverified callers get `UNPROVISIONED` — health-tier only.

## Audit

`GET /api/v1/arena/audit` — hash chain + records. `GET /audit/verify` —
integrity check. With `ARENA_AUDIT_REQUIRE_PERSISTENCE=true` the chain also
persists to `arena.AuditEvents` and actions fail closed without it.

## Events

Topics: `ledger.events`, `payment.events`, `settlement.events`,
`bridge.events`, `arena.operations.events`,
`korenet-infrastructure-errors`. Idempotent message IDs; durable outbox in
PCF; replay allowlist enforced in Arena.

## Safe actions quick map

| Intent | Arena action | Class |
|---|---|---|
| Check ledger truth | `requery-ledger` | OBSERVE |
| Bank status request | `request-bank-status` | OBSERVE |
| Re-run reconciliation | `request-reconciliation` | OBSERVE |
| Replay observational event | `replay-safe-event` | SAFE_REMEDIATE |
| Escalate / investigate / incident | `escalate-exception` / `assign-investigation` / `open-incident` | CASE |
| Retry payment / hold / release / cancel / connector restart / liquidity / settlement workflow / rerun runbook | corresponding action | **GOVERNED — proposal + quorum + executor handoff only** |
