# APPROVAL-RESTORE-001: Candidate Runtime Assessment

Decision: **NO_GO unchanged. Candidate build verified; runtime promotion not approved.**

## Evidence

- Build: GitHub Actions run `34706311771`, completed successfully.
- Source: `4592cfabdb8a30a0e98582be322e8991c07f9b7d`.
- Build correlation: `f11ebee4-f6b0-4c2a-9854-90298024f6b9`.
- Incident correlation: `07d89486-d6e7-49f9-8900-a566cfcb16bd`.
- Candidate: `korenetsacr.azurecr.io/korenet/approval-restore-api@sha256:f5f806d344517f114c62eb9617dac0fcf99fec326e8f688e1c78ed0776131312`.
- Retrieved build receipt passed the adapter's source, host, Dockerfile, correlation, causation and digest checks and reports `deploymentPerformed: false`.

The following findings were read using `git show` against the exact source SHA above, not inferred from mutable working-tree code. File links are navigation aids to the local equivalents, which may subsequently differ.

## Promotion Blockers

1. The [API host](../../KoreNet.API/Program.cs) registers `MovementOrchestratorWorker` and `MovementReconciliationWorker`. The [options](../../KoreNet.API/Workers/MovementOrchestratorOptions.cs) default `Enabled` and `ReconciliationEnabled` to true. The [movement worker](../../KoreNet.API/Workers/MovementOrchestratorWorker.cs) checks `Enabled`, then claims pending transfers and invokes the selected rail's `DispatchAsync`. Effective deployment configuration and downstream rail guards have not been fully assessed. This is evidence of a potentially mutating startup path, not evidence that any payment ran.
2. The host also registers transaction listeners and startup initializers. The verified controls and remaining gaps are listed below. Turning off only the movement worker is not proof of read-only startup.
3. The host fails startup without dedicated `VECTOR_ZULU_JWT_SECRET` and `VECTOR_ZULU_LICK_KEY`, in addition to other dependency requirements. Presence, correct projection, identity permissions and credential validity for this target remain unverified. No credential values were read or generated.
4. The [kore-orch Service](../../Infrastructure/helm/korenet-umbrella/charts/kore-orch/templates/service.yaml) uses named HTTP/gRPC ports. Current source honors configured URLs, but actual candidate listener behavior, TLS/protocol compatibility and meaningful readiness must be measured in an isolated environment before rollout.

## Required Next Decision

### Pinned-Source Worker Findings

| Worker | Verified control at the built revision | Effect and limitation |
|---|---|---|
| Movement dispatch | `MovementOrchestrator:Enabled`, default true; false returns before polling. | Claims transfers and calls rail dispatch when enabled; downstream guards and effective settings remain unverified. |
| [Movement reconciliation](../../KoreNet.API/Workers/MovementReconciliationWorker.cs) | `MovementOrchestrator:ReconciliationEnabled`, default true; false returns before polling. | Calls `MarkSettledAsync` or `MarkSettlementFailedAsync`; this is not read-only reconciliation. |
| [Global payment resync](../../KoreNet.API/Services/GlobalPaymentResyncService.cs) | `GlobalPaymentResync:Enabled`, default false; disabled or dry-run returns before processing. | Registration alone does not mean resync is active. Effective configuration remains unknown. |
| [BIC population](../../KoreNet.API/Services/BicDirectoryPopulationService.cs) | `BicDirectoryPopulation:Enabled`, default false; disabled returns, dry-run reports without database mutation. | Enabled non-dry-run path calls database `SaveChangesAsync`; `ProductionMode` is read/logged, not an early-return gate in the inspected entrypoint. |
| [Credential registry](../../KoreNet.API/Services/CorePlatform/CredentialRegistryService.cs) | `StartAsync` starts a background task without an enable check in the inspected entrypoint. | Loads registry data, fills caches and configures entity mappings; helper paths call `SaveChangesAsync`. Missing input directories skip individual loaders, not the entire startup task. |

Confidence is high for these source-level branches and method calls, not for effective runtime settings or completed mutations. The exact digest was not found in the local Docker image listing; no image was pulled or started during this follow-up.

### Isolated Rehearsal Contract

- First stage: use the exact candidate digest with no network, no published ports, no host/credential mounts, no inherited production environment, a read-only root filesystem, bounded resources and execution time, and ephemeral scratch space only. Confirm missing required configuration causes refusal. This can prove refusal behavior only, not authenticated endpoint readiness or inactive worker behavior after startup.
- Any boot-through rehearsal requires disposable synthetic dependencies on a separate internal-only network and a reviewed credential/configuration injection method. No production identities, records, volumes, messaging namespace, bank access or cloud control-plane access may be provided. Capture only sanitized startup and dependency-operation evidence; dispose of the environment afterward.
- Explicitly configure existing worker controls for the rehearsal: `MovementOrchestrator__Enabled=false`, `MovementOrchestrator__ReconciliationEnabled=false`, `GlobalPaymentResync__Enabled=false`, and `BicDirectoryPopulation__Enabled=false`. These are proposed test settings, not applied production changes or a claim that every worker is disabled.
- Credential-registry startup and transaction listeners still need coverage against disposable dependencies. Require observed zero payment/settlement dispatches and account for all writes; absence of a successful external connection is not proof of read-only application behavior.
- A new runtime worker-isolation mode, changes to service registration, or changes to production enablement settings require a separately reviewed scope. No such code or configuration change is included in this assessment.

Review an approval-connectivity-only runtime boundary with Platform Operations and the payment-worker owner. Require an isolated rehearsal with no production credentials, no production data stores or messaging access, and no bank egress. Enumerate all startup workers and prove which are inactive or read-only under the proposed configuration. Preserve normal authenticated human approval authority; do not replace it with AI authority or weaken existing gates.

Only after the runtime boundary, required configuration, image provenance and readiness checks pass should an exact-target rollout proposal be created. Any production configuration or image change remains a separately confirmed runbook with a fresh bound approval and PNR preflight. Do not deploy the full API merely to make the former crash disappear.

## Isolated Refusal Test Result

### Namespace-Only Defect and Local Fix

The diagnostic rerun at `2026-09-12T19:21:44.5438777+00:00` classified the original image's refusal as `SERVICEBUS_CONFIGURATION_REQUIRED` with `System.InvalidOperationException`, exit 139 and no listener marker. A second network-isolated probe at `2026-09-12T19:24:02.3200650+00:00` supplied only the synthetic `ServiceBus__NamespaceFqdn=approval-refusal-test.servicebus.windows.net` and produced the same refusal. No Azure authentication or connection was attempted successfully by this test.

Source inspection confirmed two connection-string-only boundaries: the API's early production validation and the messaging `ServiceBusEventBus` constructor. The later OmegaEngine path supported namespace-based authentication, but could not be reached through the earlier guard with namespace-only configuration.

A local fix now uses [ServiceBusAuthenticationConfiguration](../../src/KoreNet.Messaging/ServiceBus/ServiceBusAuthenticationConfiguration.cs) consistently in the API's early validation, OmegaEngine setup and [event-bus constructor](../../src/KoreNet.Messaging/ServiceBus/ServiceBusEventBus.cs). It accepts validated Azure namespace configuration or a parsed managed connection string with authentication fields. Invalid explicit namespaces fail rather than falling back; malformed endpoints and missing configuration remain rejected without echoing credential values. Namespace authentication uses Azure credentials in the event bus; client construction is explicitly not represented as verified network connectivity.

Validation: all 48 tests in [KoreNet.API.Messaging.Tests](../../KoreNet.API.Messaging.Tests/KoreNet.API.Messaging.Tests.csproj) passed, including 23 resolver/constructor tests. Environment-mutating tests are serialized and restore tracked aliases. The API build succeeded with zero errors and 23 warnings. Constructor tests make no network calls and do not prove credential validity, role grants, message delivery or worker isolation. The existing `IsConnected`/health API still reflects client construction, not independently verified connectivity; it must not be used as restoration evidence.

The fix is local and uncommitted. It does not change worker defaults, production configuration, credential grants or execution gates. The built digest above still contains the old code. Review, publication, a separately approved rebuild and isolated testing of the new digest are required before any rollout proposal can rely on the corrected path. Exit 139 remains a recorded observation, not a diagnosed native crash or a repaired shutdown behavior.

The [fixed-digest refusal harness](../../Scripts/Test-ApprovalRestoreCandidateRefusal.ps1) completed at `2026-09-12T19:18:25.1137828+00:00`. Its result was `PASS` for its narrow refusal criterion: a configuration-refusal marker was observed, no `Now listening on:` marker was observed, the process exited nonzero (`139`), and Docker reported `OOMKilled=false`. Exit 139 is not evidence of a clean application shutdown; its cause is not established by this test. Absence of the listener log marker is not an independent socket probe.

The test verified the digest, non-root user and entrypoint before startup, used `network=none` and a read-only root filesystem, and supplied no production credentials, host mounts or published ports. A first attempt failed before application startup because Docker's local log driver rejected compression with one retained file; the harness was corrected with `compress=false` and rerun. After the completed run, `docker ps -a --filter name=approval-restore-refusal-` returned no containers, verifying cleanup of both attempts.

This is refusal evidence only, not authenticated endpoint readiness, a successful boot-through rehearsal, proof that all workers are read-only, or authorization to deploy. Image-baked configuration was not comprehensively audited. No production dependency was reachable from the isolated container, and no production configuration or financial state was changed. Build success and this isolated result do not close the original incident gates. The earlier [incident handoff](APPROVAL-RESTORE-001.md) remains the gate checklist; **NO_GO remains unchanged**.