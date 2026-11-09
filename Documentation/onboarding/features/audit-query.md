# Audit Query Store (§57)

Read surface over the append-only, hash-chained `audit.audit_events` table —
the Master Quantum Sovereign Global Audit fabric written by `AuditFabric`.

## Spec → code map

| Capability | Code |
|---|---|
| Composable filtered query (onboardingId, tenantId, correlationId, actor, action, from, to; take ≤ 500, append order) | `AuditQueryService.QueryAsync` → `GET /api/audit` |
| End-to-end trace of one request | `AuditQueryService.ForCorrelationAsync` → `GET /api/audit/correlation/{id}` |
| Tamper-evidence chain verification | `AuditQueryService.VerifyChainAsync` → `GET /api/audit/verify/{onboardingId}` → `{valid, checked, firstBrokenId, firstBrokenAt}` |
| Coverage report (total, top-30 action histogram, unaudited privileged transitions) | `AuditQueryService.CoverageAsync` → `GET /api/audit/coverage` |
| Merged per-onboarding timeline (state events + audit + approvals + DSM lifecycle) | `AuditQueryService.TrailAsync` → `GET /api/audit/trail/{onboardingId}` |
| Covering indexes for the hot paths | `sql/037_audit_store.sql` (idempotent, `IF NOT EXISTS`) |

## Chain verification semantics

The fabric chains events **per onboarding_id, ordered by identity id**:
`AuditFabric.LogAsync` selects the newest event's `event_hash` for the same
`onboarding_id` and stores it in `previous_event_hash`, then computes

```
event_hash = SHA256(canonical({ OccurredAt, Actor, Action, OnboardingId,
             CorrelationId, PreviousState, NewState, DsmHash, PreviousEventHash }))
```

via `DsmHasher.HashObject`. `VerifyChainAsync` replays that exact anonymous
object per event and also checks linkage (`previous_event_hash` of event *n*
equals `event_hash` of event *n−1*; the first event must carry `''`).

Two replication subtleties:

- **Property names must match** — the anonymous type is rebuilt with
  identical member names (`OccurredAt = occurredAtUtc`, not a differently
  named local), or the canonical JSON keys change and the hash differs.
- **OccurredAt is normalised to `DateTimeKind.Utc`** — the fabric hashes the
  value while it is still a `Utc` timestamp (serialised with the `Z`
  suffix), whereas `datetime2` reads back `Unspecified`. `SpecifyKind`
  restores the original serialisation without touching the value.

Any mismatch reports the **first** broken event: a mutated payload fails the
hash recompute at that row; a deleted row fails the linkage check at its
successor; a forged `event_hash` fails the recompute at that row.

## Coverage caveat

`unauditedPrivilegedActions` is best-effort: it flags
`onboarding.state_events` rows whose `correlation_id` has no audit event.
A `NULL`-equivalent empty correlation or a fabric outage window can surface
as gaps — it is a smoke signal, not a proof.

## Files

- `UniversalOnboarding.Module/Services/AuditQueryService.cs` (`IScopedService`)
- `UniversalOnboarding.Module/Controllers/AuditQueryController.cs` (`api/audit`)
- `UniversalOnboarding.Module/sql/037_audit_store.sql`
- `UniversalOnboarding.Module.Tests/AuditQueryTests.cs` (seeds via the real
  `AuditFabric`; verifies valid/tampered/deleted chains, filters, coverage,
  trail merge)
