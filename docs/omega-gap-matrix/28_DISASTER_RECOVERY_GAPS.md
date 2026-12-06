# 28 — DISASTER RECOVERY GAPS

Backup, restore, failover, replay and continuity

**Generated:** 2026-12-06T05:36:30Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Standing

**No RPO or RTO declaration, no exercised restore and no failover evidence was located for any
critical financial store.** `DisasterRecovery` has no owning component; the family is
un-owned with capability references scattered across other components.

This is not a low-probability concern. `korenet_fabric` holds the settlement, vault, nostro and
genesis schemas in a single database. A `DeadManSwitch.Module` exists, and backup manifests exist,
but neither constitutes an exercised recovery capability.

## Requirement-by-requirement

| OMEGA FINAL requirement | State | Note |
|---|---|---|
| BACKUP RESTORE = PASS | **CANNOT ASSERT** | No exercised restore located |
| FAILOVER = PASS | **CANNOT ASSERT** | No exercised failover located |
| EVENT REPLAY = PASS | **CANNOT ASSERT** | No replay harness located (G-P1-015) |
| IDEMPOTENCY = PASS | PARTIAL | Genuine idempotency exists in the reservation service on `(IdempotencyKey, RequestHash)`; not proven across the event path |
| ROLLBACK = PASS | PARTIAL | Rollback scripts and snapshot practice exist; no rehearsed rollback of a financial state change |
| Cross-region resilience | PARTIAL | Regional Helm values exist for several regions; no evidenced regional failover |

## Continuity capabilities that do exist

`QuantumSovereignLauncher/` and `SatelliteMesh.Module/` provide an out-of-band relay concept for
continuity when terrestrial infrastructure is unavailable. This is a genuine architectural asset.
It has not been exercised, and an unexercised continuity path is a plan, not a capability.

## Minimum credible programme

1. Declare RPO and RTO per critical store. Without a target, "recovered" is undefined.
2. Exercise a restore of `korenet_fabric` into an isolated environment and reconcile row counts
   against the source.
3. Exercise a rollback of one non-financial deployment end to end, then one financial one under
   the governed gate.
4. Build the event-replay harness (G-P1-015) — it is a prerequisite for tier 10 and above.
5. Exercise a region-loss failover.
6. Only then assert the DR line in the acceptance suite.

Each step produces evidence. Until it does, the honest answer to "is DR tested" is **no**.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | PARTIAL | 0 | EXTEND | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |

## Detail

### G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Wired 2026-12-02 (repo; not yet deployed): MapCallbackIngress() is now called in Program.cs (POST /api/v1/callbacks, POST /api/v1/callback, GET /api/v1/callbacks/{correlationId}) with HmacCallbackSignatureVerifier DI from Callbacks:SigningSecret/CALLBACK_SIGNING_SECRET — absent secret fails closed 503, present-but-short rejected at ctor. ICallbackArchive (SqlCallbackArchive, durable dbo.jpm_callback_archive on Azure SQL, no TTL) is registered and InitializeAsync runs at startup; CallbackUnifierService.ProcessCallbackAsync now archives every non-HTTP-ingress callback before processing (archive-before-ack, archive failure propagates fail-closed; HTTP path skips via archiveCallbackId marker — no double-archive). Both helm charts' ingresses corrected grpcPort/GRPC → httpPort/HTTP; umbrella values.yaml adds optional Callbacks__SigningSecret secretKeyRef (jpm-callback-secrets/CALLBACK_SIGNING_SECRET). 9/9 JPMHandlers.Tests pass incl. 5 new ingress tests (signed→202+archive, unsigned→401 dead-letter, unconfigured→503, GET 200/404). Remaining: image build+deploy, secret provisioning, live ingress dedupe, and the JPMorgan wire contract is still unconfirmed (endpoints deliberately schema-agnostic; RequireAuthorization means JPM must present a korenet-fleet JWT AND X-Signature HMAC).

**Evidence.**

- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Program.cs — MapCallbackIngress() + ICallbackSignatureVerifier + ICallbackArchive registrations
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Endpoints/CallbackIngressEndpoints.cs — archive-before-2xx, HMAC verify, dead-letter malformed, 503 when secret unconfigured
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Services/CallbackUnifierService.cs — ArchiveReceivedAsync archives gRPC/internal callbacks (correlationId else callbackId, SHA-256 digest)
- Infrastructure/helm/korenet-umbrella/charts/kore-jpm-callback-unifier/{templates/ingress.yaml,values.yaml} — httpPort + optional signing-secret env
- KoreNet.JPM.Totality/JPMHandlers.Tests/CallbackIngressTests.cs — 5 TestServer tests, 9/9 suite green, dotnet build clean
- Still outstanding: deploy, jpm-callback-secrets/CALLBACK_SIGNING_SECRET provisioning (>=32 bytes, Key Vault-sourced), duplicate-ingress reconciliation on jpm-callback.korenet.cloud

**Impact.** Closed in code: callbacks now have an authenticated, signature-verified HTTP surface with durable SQL archive (no expiry) ahead of any Redis caching. Not closed in production until deployed and the counterparty contract confirmed.

**Remediation risk.** Deploying changes an external counterparty path. The JPMorgan wire contract (path variants, payload schema, JWT expectation) is not in the repo — endpoints are schema-agnostic by design, but owner/counterparty confirmation is required before go-live.

**Done when.**

- Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL — code done (dbo.jpm_callback_archive), pending deploy
- Callback retrievable by correlation id after the cache would have expired — GET endpoint live post-deploy
- Malformed payload dead-lettered, never 200-ACKed — verified in tests
- Counterparty-visible acknowledgement matches internal persistence — archive-before-ack verified in tests
- Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets — chart fixed; live dedupe pending deploy

### G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F78 DISASTER RECOVERY, F91 DATA PLATFORM, F64 SETTLEMENT |
| Brownfield mode | CREATE |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** An offline restore-drill evaluator now rejects unratified objectives and invalid elapsed measurements. Local tests validate that behavior; owner-approved recovery objectives, production-store restore evidence and regional failover evidence remain unverified.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — F78 has no owning component directory
- Capability probe: disaster-recovery keywords appear in source but no owning component exists
- Scripts/dr/restore_drill.py; tests/test_dr_restore_drill.py

**Impact.** OMEGA FINAL explicitly requires verified restore and verified failover. Neither can be asserted.

**Remediation risk.** A restore drill against production data must be performed into an isolated environment.

**Done when.**

- Declared RPO/RTO per critical store
- Restore drill executed and evidenced
- Region-loss failover exercised

### G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F92 EVENT PLATFORM, F64 SETTLEMENT, F65 RECONCILIATION |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** A deterministic offline replay harness now binds duplicate identity to both request hash and lifecycle operation, refusing conflicting reuse without a second effect. Synthetic regressions pass; replay of an approved captured production window and live consumer idempotency remain unverified.

**Evidence.**

- AGENTS.md — Peek-Lock Receive Discipline section
- ControlPlaneEvents/ (verified present as a component directory)
- Scripts/settlement_replay_harness.py; tests/test_settlement_replay_harness.py

**Impact.** OMEGA ULTRA PRIME INFINITY requires event replay and deterministic recovery.

**Remediation risk.** Replaying financial events without idempotency proof risks duplicate effects.

**Done when.**

- Replay of a captured event window reproduces identical terminal state
- Duplicate delivery produces no second effect
