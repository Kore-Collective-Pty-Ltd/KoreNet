# KoreNation Sovereign Grade - Candidate Runtime Assessment

Incident: APPROVAL-RESTORE-001

Brand designation: KoreNation Sovereign Grade. This designation does not assert certification, security assurance or production readiness; the recorded evidence and release decision remain authoritative.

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

### Live Graph Identity Verification

Read-only checks on 2026-09-12 against context `akskoreneet` established:

- The selected `korenet-akskoreneet-kore-orch` pods use `korenet-deploy`, lack `azure.workload.identity/use`, and report no projected service-account token audiences. The chart already contains the opt-in label, but these running pod templates do not.
- Service account `korenet/korenet-deploy` declares client ID `806affba-91cf-427b-b5bd-2442e24b4961`. Its service principal `19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1` is an enabled Application.
- `az ad app federated-credential list` filtered to exact subject `system:serviceaccount:korenet:korenet-deploy` returned an empty array for that application. This establishes the missing exact-subject record; it does not claim there are no federation records for other workloads or other trust mechanisms.
- The cluster's public OIDC metadata returned issuer `https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/`.
- Microsoft Graph role metadata resolves `Mail.Send` to `b633e1c5-b582-4048-a93e-9f11b44c7e96`. The application-role assignment read contains that ID for Graph resource `5ae7f01a-c7ea-4bd9-8de5-c1fdf41483e1`, with no next page. No additional Mail.Send grant is proposed. This is grant metadata, not proof of token exchange or mailbox authorization.
- The three existing Graph factory tests passed using `--no-build --no-restore` against the available test binary. An earlier attempt to rebuild the full test project was interrupted; this run is not a fresh full-source compilation.

These observations support an identity-delivery defect: no pod injection and no exact Entra federation subject for the annotated application. Rotating a client secret is not an established fix for that Workload Identity path. No secrets or projected tokens were read, and no Graph mail was sent.

### Proposed Graph Repair Boundary

The proposed trust would bind the application above to the exact cluster issuer, subject `system:serviceaccount:korenet:korenet-deploy`, and audience `api://AzureADTokenExchange`. **This is a proposal only, not an applied or approved federation grant.** Before creating it, review every eligible workload using this shared service account: the trust binds a service-account subject, not a single deployment. A dedicated service account is an alternative requiring its own explicit identity/RBAC scope decision.

Use a reviewed, additive, exact-target runbook with a fresh signed approval and the existing confirmation/PNR gates. Preserve all existing federation records and role assignments; do not rotate shared credentials or add Graph roles. Verify the resulting issuer/subject/audience, then separately roll out the corrected image and approved identity injection through the GitOps owner. Check that the factory's effective client/tenant match the federated identity, since explicit MicrosoftGraph configuration can take precedence over injected environment IDs. Verify token exchange and a permitted non-mutating Graph call without returning token contents. Worker isolation and readiness must still be established before production startup.

The inspected live catalog exposed Graph secret recovery and API secret-reference repair runbooks, but their fixed scopes do not cover this federation change. No suitable exact-target federation handler was established by that inspection. Implementation/registration of that repair and its execution remain outstanding. The original financial reconciliation, reserves, dual-control signatures and release evidence remain outstanding too; identity repair alone cannot mark those gates passed.

### Namespace-Only Defect and Local Fix

The diagnostic rerun at `2026-09-12T19:21:44.5438777+00:00` classified the original image's refusal as `SERVICEBUS_CONFIGURATION_REQUIRED` with `System.InvalidOperationException`, exit 139 and no listener marker. A second network-isolated probe at `2026-09-12T19:24:02.3200650+00:00` supplied only the synthetic `ServiceBus__NamespaceFqdn=approval-refusal-test.servicebus.windows.net` and produced the same refusal. No Azure authentication or connection was attempted successfully by this test.

Source inspection confirmed two connection-string-only boundaries: the API's early production validation and the messaging `ServiceBusEventBus` constructor. The later OmegaEngine path supported namespace-based authentication, but could not be reached through the earlier guard with namespace-only configuration.

A local fix now uses [ServiceBusAuthenticationConfiguration](../../src/KoreNet.Messaging/ServiceBus/ServiceBusAuthenticationConfiguration.cs) consistently in the API's early validation, OmegaEngine setup and [event-bus constructor](../../src/KoreNet.Messaging/ServiceBus/ServiceBusEventBus.cs). It accepts validated Azure namespace configuration or a parsed managed connection string with authentication fields. Invalid explicit namespaces fail rather than falling back; malformed endpoints and missing configuration remain rejected without echoing credential values. Namespace authentication uses Azure credentials in the event bus; client construction is explicitly not represented as verified network connectivity.

Validation: all 48 tests in [KoreNet.API.Messaging.Tests](../../KoreNet.API.Messaging.Tests/KoreNet.API.Messaging.Tests.csproj) passed, including 23 resolver/constructor tests. Environment-mutating tests are serialized and restore tracked aliases. The API build succeeded with zero errors and 23 warnings. Constructor tests make no network calls and do not prove credential validity, role grants, message delivery or worker isolation. The existing `IsConnected`/health API still reflects client construction, not independently verified connectivity; it must not be used as restoration evidence.

The fix was subsequently published in PR #7289 and merged as `f24194d218b21e6ce379511e10ccb47b2bcacd5d`. It does not change worker defaults, production configuration, credential grants or execution gates. The original digest above still contains the old code; the corrected-image verification below supersedes the earlier local-only delivery status. Exit 139 remains a recorded observation, not a diagnosed native crash or a repaired shutdown behavior.

### Corrected Image Verification

Build `34715989627` completed successfully for source `f24194d218b21e6ce379511e10ccb47b2bcacd5d`, correlation `faee52a1-d31d-4309-8513-cb147826e319`. Its source/host/correlation-bound receipt validated and identified `korenetsacr.azurecr.io/korenet/approval-restore-api@sha256:2f2d4327ead7bd7bffd313ae5cb1ae07fc203d4b62bcd941a4c0e0c9a64ee435`.

The harness now asserts the expected blocker rather than treating any refusal as a passing regression check. Both corrected-image checks passed with network disabled, no injected production credentials, no host mounts and no published ports:

| Test | Timestamp UTC | Observed and expected blocker |
|---|---|---|
| `-CorrectedCandidate -NamespaceOnly` | `2026-09-12T21:12:18.7178927+00:00` | `GRAPH_CONFIGURATION_REQUIRED` |
| `-CorrectedCandidate` | `2026-09-12T21:12:21.6604630+00:00` | `SERVICEBUS_CONFIGURATION_REQUIRED` |

Both returned exit 139, `OOMKilled=false`, `System.InvalidOperationException`, and no listener log marker. Compared with the original namespace-only result, this confirms the corrected container proceeds past the early Service Bus configuration guard while preserving missing-configuration rejection. It does not prove token acquisition, Service Bus connectivity, a clean shutdown, worker isolation or overall readiness.

The next observed refusal is expected for a test that supplies no Graph identity. The [Graph credential factory](../../KoreNet.API/Services/MicrosoftGraphCredentialFactory.cs) supports federated-token configuration or client-secret configuration; its [existing tests](../../KoreNet.API/Tests/MicrosoftGraphCredentialFactoryTests.cs) describe both credential-construction branches and missing-credential rejection. Those tests were inspected, not rerun as part of this container verification. No new Graph code defect is established. Real target federation, credential projection and permissions still need approved verification; do not bypass the guard or inject production credentials into this isolated test.

The [fixed-digest refusal harness](../../Scripts/Test-ApprovalRestoreCandidateRefusal.ps1) completed at `2026-09-12T19:18:25.1137828+00:00`. Its result was `PASS` for its narrow refusal criterion: a configuration-refusal marker was observed, no `Now listening on:` marker was observed, the process exited nonzero (`139`), and Docker reported `OOMKilled=false`. Exit 139 is not evidence of a clean application shutdown; its cause is not established by this test. Absence of the listener log marker is not an independent socket probe.

The test verified the digest, non-root user and entrypoint before startup, used `network=none` and a read-only root filesystem, and supplied no production credentials, host mounts or published ports. A first attempt failed before application startup because Docker's local log driver rejected compression with one retained file; the harness was corrected with `compress=false` and rerun. After the completed run, `docker ps -a --filter name=approval-restore-refusal-` returned no containers, verifying cleanup of both attempts.

This is refusal evidence only, not authenticated endpoint readiness, a successful boot-through rehearsal, proof that all workers are read-only, or authorization to deploy. Image-baked configuration was not comprehensively audited. No production dependency was reachable from the isolated container, and no production configuration or financial state was changed. Build success and this isolated result do not close the original incident gates. The earlier [incident handoff](APPROVAL-RESTORE-001.md) remains the gate checklist; **NO_GO remains unchanged**.