# CardManagementPortal MVC Deadlock — Root Cause Analysis

Date: 2026-12-05 (UTC)
Status: root cause proven structurally AND empirically — fixed image verified in-cluster 2026-12-05; governed rollout in progress
Affected builds: all cardportal images containing `ConsoleAuditTrail` with `IMessageBus` constructor injection (incl. `kcm2-portal@sha256:8159c1b8...`)

## Symptom

Every MVC controller action on CardManagementPortal — authenticated or anonymous,
trivial or complex (`POST /api/auth/logout` does nothing but delete a cookie) — hung
indefinitely with zero CPU usage. Meanwhile:

- Minimal-API health endpoints (`/health`, `/health/live`) completed in milliseconds
- `/health/ready` (scoped `FabricDbContext`, real DB connect) completed in ~2s
- Authentication + authorization **passed** for valid tokens: logs show
  `Executing endpoint` / `Executing controller action` — then nothing, ever
- Unauthenticated requests fast-failed with 401 in <1s (they never reach MVC)
- `/health/lick` — the one minimal API resolving `ILickSigner`/`IAuditTrail` — hung identically

Misleading early signals: token validation errors (IDX10517 kid-less, IDX10511 signature)
were configuration drift in secret wiring (`korenet-portal-auth` vs unified
`korenet-secrets/jwt-secret`), fixed live via deployment patch — but the hang persisted
because auth was never the root cause. An early "anonymous actions complete" observation
was a false positive: the wrong URL hit the SPA static-file fallback, not a controller.

## Root cause — circular captive dependency, deadlock by design

`CardManagementPortal.Module` registers (Program.cs):

```
AddSingleton<IAuditTrail, ConsoleAuditTrail>()   // overrides fabric's scoped AuditTrail — last wins
```

Dependency graph:

```
ConsoleAuditTrail (SINGLETON) ──requires──> IMessageBus
IMessageBus ──factory──> MessageBus ──requires──> IAuditTrail ──resolves-to──> ConsoleAuditTrail  (cycle!)
```

1. `MessageBus` (Common.Fabric) constructor-injects `IAuditTrail` — see `Common.Fabric/Messaging/MessageBus.cs`.
2. The `IMessageBus` registration is a factory (`new EventHubMirroringMessageBus(sp.GetRequiredService<MessageBus>(), ...)`),
   so the DI container's build-time circularity check cannot see through it — the cycle exists only at runtime.
3. On first resolution, singleton construction of `ConsoleAuditTrail` re-enters resolution of itself
   and parks permanently (re-entrant scope-lock deadlock). Every later resolution of anything in the
   subgraph waits forever behind the in-progress construction. Threads park with zero CPU and no
   network activity (confirmed via `/proc/net/tcp` — no SYN_SENT, no established outbound).
4. Because **every controller** constructor-injects `IAuditTrail` (and `ILickSigner`, whose
   resolution is entangled via the shared subgraph), all MVC actions hang; minimal APIs that
   avoid the subgraph are unaffected.

### The pairing is unworkable even without the construction deadlock

`MessageBus` audits every publish through `IAuditTrail` (`MessagePublished`, line ~157).
A bus-publishing audit trail therefore recurses without bound on first use:
`LogAsync → bus.PublishAsync → auditTrail.LogAsync → bus.PublishAsync → …`.
No construction-order fix can save the design; the audit trail must not publish
through the self-auditing bus.

## Fix — `8646a1bacff`

`ConsoleAuditTrail` is now genuinely console-only: constructor takes `ILogger` alone,
and audit events are emitted as structured JSON log envelopes (same envelope shape as
before, now the durability model the class name always implied). This is strictly more
functional than the previous state — the bus publication never once worked, because the
wiring deadlocked on first use — and matches the fabric `AuditTrail` fallback posture in
this module (no `IAuditPersistence` is registered, so fabric audit is log-only here too).

### Follow-up (documented, not done)

Durable bus-published audit for this module requires a non-circular design — e.g. a
dedicated publisher inside the audit trail that writes via a raw `ServiceBusSender`
(bypassing the self-auditing `MessageBus`), or fabric `SqlAuditPersistence` registration.
That is a compliance-design decision for the owner, not a bug fix.

## Verification plan (post-redeploy)

1. `POST /api/auth/logout` anonymous → completes in ms (was: infinite hang)
2. `GET /health/lick` → completes (was: infinite hang)
3. Authenticated `GET /api/bff/cards/oversight/summary` → completes (was: infinite hang)
4. Regression: `/health`, `/health/ready` still fast; unauth oversight still 401 fail-closed

## Diagnostic artifacts

- Full memory dump captured from live pod (`/tmp/core1`, 584MB) — analysis tooling
  (dotnet-dump stable) could not yet load .NET 10.0.15 Linux dumps on either platform;
  retained for future analysis but not required given the structural proof above.

## Empirical verification (pre-rollout, throwaway pod, live env, image `cb676660`)

Verification pod ran the exact fixed image with the production deployment's env/secret
wiring. Every call that hung indefinitely on `8159c1b8` now completes in milliseconds:

| Probe | Before fix (`8159c1b8`) | After fix (`cb676660`) |
|---|---|---|
| `POST /api/auth/logout` (anon, trivial) | infinite hang | 200 in 0.29s |
| `GET /health/lick` (resolves ILickSigner/IAuditTrail) | infinite hang | 401 in 0.03s (correct — no sig headers) |
| `GET /api/bff/cards/oversight/summary` (valid service JWT) | infinite hang | 200 in 0.07s |
| `GET /api/bff/cards/oversight/bin-program` (valid service JWT) | infinite hang | 200 in 0.03s |
| `GET /health` | fast (unaffected) | fast — no regression |

This simultaneously closes the BFF token-alignment thread: the oversight endpoints now
return 200 with the service-to-service HS256 token (`iss=korenet.cloud`,
`aud=api.korenet.cloud`, unified `korenet-secrets/jwt-secret`) — the 401s were correct
fail-closed behaviour under divergent secrets, and the hangs were this deadlock.

---

## Production rollout completion (2026-12-05, same day)

### Executor audit-delivery blocker — second incident discovered and fixed during rollout

The governed rollout initially failed closed before mutation: `Audit event delivery failed` (AggregateError).
Root cause: the executor's `SERVICE_BUS_CONNECTION_STRING` (secret `korenet-secrets`) combined
`Endpoint=sb://korenet-sbus-alias.servicebus.windows.net/` (geo-alias of the **premium** namespace pairing)
with the SAS key of the **standard** namespace `korenet-servicebus` (key hash match confirmed by SHA-256
comparison — never exposing key material). Endpoint/key topology mismatch → SAS auth failure on every audit publish.
Fix: scoped secret `executor-sbus-std` (same key, endpoint corrected to `sb://korenet-servicebus.servicebus.windows.net/`),
executor env repointed via the governed deployer (`deploy_runbook_executor.py`, lease `runbook-executor-deploy-lock`,
atomic pod-template patch). No other consumer of `korenet-secrets` was touched. Audit topics verified present
in the standard namespace. After the env rollout, executions pass the audit gate (`AUTHORIZED` → `COMPLETED`).

### Governed executions (RS256 envelopes, authority bryan-maiden/sovereign-signer, single-use nonces)

| Runbook | Correlation | Result |
|---|---|---|
| RB-KCM2-CARDPORTAL-ROLLOUT-001 | 1153660d-7c01-4aa7-a278-9da653c2fab4 | **COMPLETED** 11:54:13Z (scriptExitCode 0) |
| RB-KORENET-CARDPORTAL-ROLLOUT-001 | 6c4e44a9-8428-4807-803c-440dac33a98c | **COMPLETED** ~11:58Z (scriptExitCode 0) |

Both deployed `kcm2-portal@sha256:cb676660d70fac6ba51fcd8c8f13f2276467a916bc594383f49c84d5d63bd894`
(commit `8646a1bacff` — the ConsoleAuditTrail fix) to `default/cardportal` and
`korenet/korenet-akskoreneet-cardportal`. Rollback images armed in both executions; not needed.

### Production verification (post-rollout, live public surface)

| Probe | Before fix | After (production, measured) |
|---|---|---|
| `GET /health` | fast | 200 in **0.061s** |
| `POST /api/auth/logout` (anonymous) | **hung indefinitely** | 200 in **0.055s** |
| `GET /api/bff/cards/oversight/summary` (no token) | **hung indefinitely** | 401 in **0.049s** (correct fail-closed) |
| `GET /control-center` | fast | 200 in **0.041s** |

Fleet instance pods Running 1/1 on the fixed image; the runbook's own verification
(in-cluster `/health`) passed inside the governed execution.

Incident closed: circular captive dependency `ConsoleAuditTrail → IMessageBus → MessageBus → IAuditTrail`
eliminated; the deadlock cannot recur in the deployed build.
