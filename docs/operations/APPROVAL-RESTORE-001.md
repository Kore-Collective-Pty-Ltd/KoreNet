# KoreNation Sovereign Grade - Approval Restoration

APPROVAL-RESTORE-001: Recovery Evidence and Proposal

Brand designation: KoreNation Sovereign Grade. This designation does not assert certification, security assurance or production readiness; the evidence and release decision below remain authoritative.

## Scope and Data Examined

- Decision: **NO_GO**. This document does not change runtime controls or authorize execution.
- Incident commander: Bryan Maiden, as supplied in the incident checklist.
- Correlation ID: `07d89486-d6e7-49f9-8900-a566cfcb16bd`.
- Sources: operator checklist; read-only HTTP and Kubernetes observations from this session on 2026-09-12; live executor catalog; current workspace source.
- Kubernetes context: `akskoreneet`. Observations below are historical snapshots, not continuous monitoring.

## Data Limitations and Quality Issues

The supplied `NO_LIVE_ENDPOINT`, empty queues, and multiple-services-unavailable findings are incident assertions, not independently established facts. No authenticated queue response, reconciliation window, transaction cohort, custody records, reserves, or signatures were supplied. A 403 cannot establish an empty queue, and ready replicas cannot establish functioning approval consumers. No secret values were read.

## Verified Findings

| Evidence | Observation and source | Confidence and limitation |
|---|---|---|
| E1 | HTTP probes at 2026-09-12T00:15:58.5616675Z: approvals root 302 to sign-in; login 200; `api.korenet.cloud/api/v1/approvals/queue?limit=1` 403. curl reported TLS verification 0 and exit 0. | High for observed responses; no authenticated session or processing test. |
| E2 | Kubernetes deployment GET: `korenet/korenet-akskoreneet-kore-orch`, ready 0/10, available 0, image tag `kore-orch:77.7.7`. | High for returned snapshot; immutable image provenance not established. |
| E3 | Deployment pod logs, ReplicaSet `597b58cdcb`, 2026-09-12T01:05:22.846664956Z: Microsoft Graph credential enforcement failure in `/src/KoreNet.API/Program.cs:159`. | High for startup failure; does not distinguish missing, blank, or misbound configuration. |
| E4 | Pod `korenet-akskoreneet-kore-orch-6bb66b944f-2msm8`, 2026-09-12T01:12:49.888492772Z: invalid Service Bus connection string; stack identifies `AddOmegaEngine` factory at deployed source line 22. | High for startup failure; credential value and deployed source revision unknown. |
| E5 | Separate deployment GETs: `default/admin-portal` and `default/korenet-korenet-api` each ready 2/2. Ingress `default/korenet-admin-portal` declares approvals host -> `admin-portal:8080`. | High for declared routing/readiness; ingress collision ownership and authenticated backend behavior not independently established. |
| E6 | EventBus publish succeeded at 2026-09-12T01:13:34.788Z; Teams alert succeeded at 2026-09-12T01:14:10.946Z, under this correlation ID. | High for tool acceptance; downstream consumption and human acknowledgement unverified. |
| E7 | Follow-up pod metadata GET: both observed ReplicaSets report image digest `sha256:f2ff7e672547784501e914ccf4e97abaec90dcddd06ec7576ed337b23d778e87` for requested tag `kore-orch:77.7.7`. Runtime image-ID repository aliases vary. | High for returned digest; aliases alone do not prove wrong binaries. Build provenance remains unknown. |
| E8 | Exact ReplicaSet metadata GET: both use service account `korenet-deploy`; neither template returns an `azure.workload.identity/use` label. ReplicaSet `597b58cdcb` maps Graph settings to `azure-tenant-id`, `azure-client-id`, `azure-client-secret`; `6bb66b944f` maps them to `MicrosoftGraph__TenantId`, `MicrosoftGraph__ClientId`, `MicrosoftGraph__ClientSecret`. | High for declared metadata; secret contents and injected pod identity were not inspected. |
| E9 | Argo Application `argocd/korenet-akskoreneet` is owned by `korenet-umbrella-multicluster`, targets revision `d36902f1e390def973bbde9dcd995c333d05f77c`, and reports OutOfSync/Degraded. Follow-up operation GET reports Running, started `2026-09-12T01:42:07Z`. | High for snapshot; operation outcome unknown. Do not start a competing rollout or infer a stuck operation without elapsed-time and progress evidence. |
| E10 | `git merge-base --is-ancestor` confirms fix `19b22ff25d9aa5d5b0e370ae6c59e3b7b5d185d3` is included in Argo's target revision. `git show` identifies the OmegaEngine Workload Identity source change and pod-label changes in the separate `orchestration` and Teams approval charts, not `kore-orch`. | High for repository ancestry/diff; does not establish deployed image contents or successful reconciliation. |
| E11 | ACR `az acr manifest show-metadata --registry korenetsacr --name kore-orch:77.7.7` returns the E7 digest, created `2026-03-28T22:16:14.0809934Z`, last updated `2026-04-06T09:15:16.3534468Z`, tags null. `git show -s` dates the E10 fix to `2026-08-27T00:56:27+02:00`. | High for returned metadata and matching digest; timestamps are not a source-to-image attestation. Null tags is not proof that the requested tag is absent. |
| E12 | Projected deployment GET at `2026-09-12T05:45:36.2856369Z`: no pod identity label or explicit `ServiceBus__NamespaceFqdn`, `AZURE_SERVICEBUS_FQDN`, `AZURE_SERVICEBUS_NAMESPACE`. Neither imported ConfigMap (`korenet-topology-hydration`, `korenet-uv-hydration`) contains these keys. The deployment also imports optional Secret `korenet-secrets`. | High for allowlisted declarations; Secret values and effective process configuration were not inspected. Do not claim the effective namespace is absent. |
| E13 | Follow-up Argo GET returns target and sync revision `d36902f1e390def973bbde9dcd995c333d05f77c`, operation Running, started `2026-09-12T05:42:21Z`, no finish time. | High for snapshot; this is a later operation than E9, not evidence that the same operation has run continuously since E9. |

## Calculated Results

None. Replica figures are verbatim tool fields, not calculated health scores.

## Patterns and Anomalies

The observed orchestration ReplicaSets fail at different startup stages (E3, E4). Do not treat a single credential change as sufficient recovery. The portal responds independently of the failed orchestration workload (E1, E2, E5); causation of the reported approval-processing outage is unresolved.

## Inferences - Clearly Labelled

**Hypothesis, moderate confidence:** deployed image/source drift or missing effective Service Bus namespace configuration could explain the connection-string startup path. Current [OmegaEngine registration](../../KoreNet.OmegaEngine/Extensions/OmegaEngineServiceCollectionExtensions.cs#L15) prefers Workload Identity when given a namespace FQDN. Its [API caller](../../KoreNet.API/Program.cs#L894) validates configuration before registration. This is current workspace source, not proof of the deployed image contents.

The [orchestration chart](../../Infrastructure/helm/korenet-umbrella/charts/kore-orch/templates/deployment.yaml#L50) references `azure-servicebus-connection-string` for several aliases but `ConnectionStrings__ServiceBus` for the caller's preferred setting. Different key names alone do not prove different or invalid values.

**Refinement after E7-E10:** different image digests do not explain the observed failures between these ReplicaSets; their Graph references differ. The earlier source fix exists in the GitOps revision, but its pod-label change did not cover this chart. A supported Workload Identity recovery therefore needs verified image provenance, namespace configuration, pod opt-in, service-account federation and access. Neither adding a label alone nor copying another deployment's credentials is an established repair.

**Refinement after E11-E13, moderate confidence:** registry metadata predates the source fix, supporting the older-image hypothesis independently of the mutable tag name. A verified candidate image containing the fix is required before proposing restoration; do not assume that GitOps source ancestry updates an existing image. The effective namespace remains unresolved because a Secret is imported. An operation is still active in the newer snapshot; coordinate with its owner before proposing another rollout.

**Discriminating check:** obtain the deployed immutable image IDs and build provenance for both ReplicaSets, then compare the actual source revision and non-secret namespace settings with the current factory/caller. An identical verified image plus valid effective namespace configuration would disconfirm the proposed missing-namespace/source-drift explanation and require investigation of binding or factory selection. Use metadata-only projections; do not dump environment values or secrets.

## Unknowns and Additional Data Required

| Gate | Evidence status | Required next evidence |
|---|---|---|
| 1: Orchestrator | FAIL for observed workload; overall path unverified | Correct owner/image, ready workers, active consumers, queue metrics and redacted error logs. |
| 2: Endpoint | PARTIAL, not passed | Authenticated read-only queue and session test, effective API routing, service registration and TLS chain. |
| 3: Reconciliation | PENDING | Approved window with time zone, tenant/corridor and transaction identifiers; independent ledger, queue and exception comparison. |
| 4: Escrow | PENDING | Authoritative balance statement, vault health and authorization matrix. |
| 4A: Digital assets | PENDING | Per-asset wallet balances, proof of reserves, custody and multisig verification for BTC, ETH, SOL, XRP, BNB, ADA, LINK, TON, AVAX and SUI. |
| 5: Dual control | PENDING | Two independent authorized human signatures and audit records. *(mandatory: separation of duties — two signers, not one)* |
| 6: Release | BLOCKED | AML/KYC approvals and reviewed release manifest. No release performed. *(mandatory: compliance gate — money movement / release authority)* |
| 7: Ledger | BLOCKED | Journal entries, balance report and reconciliation evidence. No posting performed. *(mandatory: ledger write is a gated financial action)* |
| 8: Insurance | BLOCKED | Reserve position, defined coverage ratio and risk assessment. *(mandatory: risk signoff)* |
| 9: Compliance | BLOCKED | Reviewed incident, approval and settlement records, including evidence provenance. *(mandatory: compliance review — role: Compliance)* |
| 10: Cutover | BLOCKED | Non-executing end-to-end rehearsal, monitoring evidence and executive signoff. *(mandatory: executive signoff on live-fire transition)* |

## Methodology and Calculations

Read-only HTTP probes used certificate verification with no credentials or TLS bypass. Kubernetes GETs used the explicit cluster context. Startup failures were cross-checked against pod logs; portal reachability against its declared ingress and deployment. Current source was used only to formulate a testable hypothesis. No financial calculations or financial writes were performed.

### Local Recovery Candidate

The [kore-orch pod template](../../Infrastructure/helm/korenet-umbrella/charts/kore-orch/templates/deployment.yaml#L19) now includes `azure.workload.identity/use: "true"`, matching the neighboring orchestration chart. Existing uncommitted Graph-reference edits were preserved, not authored as part of this label change. An isolated `helm template` deployment render passed; checks confirmed the pod-template label and all three existing Graph secret references.

A follow-up live service-account GET returned the Workload Identity client-ID annotation on `korenet/korenet-deploy`; pod GETs still returned CrashLoopBackOff, and Argo still reported OutOfSync/Degraded at revision `d36902f1e390def973bbde9dcd995c333d05f77c`. The summary GET did not establish whether the earlier Argo operation had finished. These observations do not verify federation, role access, webhook injection, effective namespace configuration or image provenance.

This is a local, uncommitted candidate only. No cluster apply, build, image promotion, role grant or credential change was performed. Rendering does not validate cluster admission or runtime authentication. The candidate must not be deployed alone as a claimed complete restoration.

### Immutable Image Selection

The kore-orch chart now supports optional `image.digest`, using the neighboring orchestration chart's digest-first convention. When set, it renders `repository@digest`; otherwise it preserves `repository:tag`. The default digest remains empty. No recovery image was selected and no production image value changed.

Local Helm checks passed for the existing tag fallback, digest precedence over a conflicting tag, and preservation of the pod identity label. A synthetic digest was used only as render-test input, not as a claimed registry artifact. The inspected workflow paths did not establish a dedicated kore-orch build entrypoint; this is not proof that none exists elsewhere.

Before filling this value, the build proposal must identify a reviewed source SHA, the correct host project and Dockerfile, its build-only workflow, and an immutable output digest with matching source provenance. Validate the actual orchestration host and its workers rather than retagging an arbitrary API image. The rollout proposal must bind that digest to the exact target, approved namespace/identity configuration, rollback revision and health checks. None of those missing inputs is supplied by the new chart option.

### Build Path Assessment

- [KoreNet API Dockerfile](../../KoreNet.API/Dockerfile) builds and publishes `KoreNet.API.csproj` and starts `KoreNet.API.dll`, matching the host name in the captured crash. This identifies a candidate recipe, not proof of full orchestration compatibility. The API registers additional workers, so a rebuilt API must not be deployed as an unreviewed host substitution.
- [Bridge Dockerfile](../../Infrastructure/docker/bridges/Dockerfile.kore-orchestrator) instead starts `UniversalBridges.Service.dll`. Its name alone does not make it the recovery recipe for this incident.
- [API workflow](../../.github/workflows/korenet-api-deploy.yml) builds the API Dockerfile, but manual dispatch also enables its Container Apps deployment job and the build updates `latest`. Do not dispatch this workflow for a build-only recovery request.
- [Generic build-only workflow](../../.github/workflows/selfhosted-image-build.yml) accepts `image`, `dockerfile`, `context`, `sourceSha` and `confirmationPhrase`. It enforces the exact current-main SHA, builds in ACR and resolves a digest without a deployment job. A candidate request would use the API Dockerfile, repository-root context and a fresh incident-specific image tag; no SHA or tag has been selected here.
- The previously retrieved live executor catalog contained no entry for `RB-SELFHOSTED-IMAGE-BUILD-001`; a targeted search of current executor source also found no matching runbook ID or workflow name. The catalog is a snapshot, not proof that registration cannot subsequently change. Workflow presence and a confirmation-string check do not establish an approved executor binding.

The operator approved preparation of a narrowly scoped build-only integration and instructed implementation. That approval covers local implementation and testing, not a build dispatch, signature, executor rollout or application deployment. The generic workflow remains unbound in the inspected live catalog; the dedicated implementation below does not change that historical observation.

### Approved Local Build Integration

[RB-APPROVAL-RESTORE-IMAGE-BUILD-001](../../config/runbooks/RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml) is implemented in the local executor catalog/dispatcher with the existing approval-envelope, exact confirmation, PNR and audit gates. It does not add a change-freeze exemption. The [adapter](../../Scripts/rb_approval_restore_image_build_001.py) reuses the shared build runner and rejects unknown top-level parameters or non-build intent. The [workflow](../../.github/workflows/approval-restore-image-build.yml) fixes the API Dockerfile, host project and isolated repository `korenet/approval-restore-api`, uses OIDC, and never updates `latest` or the deployed orchestration tag.

Parameters are `sourceSha` and `executionIntentObject`, with optional boolean `execute` (default false) and `timeoutSeconds` (60-7200, default 3600). The exact intent is:

```json
{
	"runbookId": "RB-APPROVAL-RESTORE-IMAGE-BUILD-001",
	"requestedAction": "BUILD_APPROVAL_RESTORE_API_IMAGE",
	"movesMoney": false,
	"deploymentPerformed": false
}
```

Execution requires an exact current-main source SHA and a fresh bound approval through the executor. No source SHA is preapproved here. The nonblocking dispatcher has a bounded timeout covering the maximum polling interval; existing dispatch callers keep their prior timeout. The result is `images.approvalRestoreApi` plus workflow identifiers, accepted only when source, host, recipe, correlation, causation and immutable repository digest match. A local dry run validates and reports a plan without contacting GitHub; it does not establish remote readiness. Network execution failures continue through the executor's existing infrastructure audit/Teams error handling.

Both Dockerfile-based and PowerShell staging include the script and manifest. Local validation passed: 51 Python tests across the adapter, neighboring adapter and shared runner; 23 Jest tests for registration, packaging, neighboring build and freeze behavior; executor TypeScript typecheck; PowerShell parser; and Pylance syntax checks. Workflow tests parse YAML and exercise its receipt generator with synthetic data, not a cloud build. GitHub/OIDC configuration, image build success, live executor publication and service runtime readiness remain unverified.

Next delivery step is review and publication of these changes, followed by a separately authorized executor rollout and verification that this dedicated runbook appears in the live catalog. Only then prepare the exact source-bound build request. No commit, push, workflow dispatch, signature, image build, deployment or financial action was performed for this integration. **NO_GO is unchanged.**

### Proposed Recovery Scope - Not Authorized or Executed

1. Platform Operations reconciles the active Argo operation in E9 with the exact orchestration owner and approved service identity. E7-E10 establish the observed digests, revision and reference differences, but not image build provenance or operation completion. Confirm the failed workload participates in the approval workflow before attributing the incident to it.
2. Validate non-secret Service Bus namespace and Graph reference metadata through an approved diagnostic path. A credential custodian validates effective credential availability without returning values. Prefer the existing supported Workload Identity path only after identity, federation and required access are verified; do not add privileges implicitly.
3. Select an immutable, tested image and minimal configuration delta for this exact target. Capture the prior image/configuration revision and readiness baseline. Do not repoint portal ingress, rotate shared credentials, or advance a fleet-wide ApplicationSet as a shortcut.
4. Prepare a reviewed exact-target runbook with bounded rollout, health/consumer checks, audit routing and rollback of only its own changes. Existing inspected entries do not establish coverage: `RB-INCIDENT-RECOVERY-001` is verification-only; `RB-KORENET-API-GRAPH-SECRET-REFERENCES-REPAIR-001` targets a different deployment; `RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001` updates a shared secret and restarts SA Payment Visibility.
5. Present the concrete runbook ID, parameters and expected effect to the commander. Execution requires the exact confirmation phrase, fresh bound approval envelope and successful PNR preflight. Do not invent a confirmation phrase for an unregistered repair.
6. After authorized recovery, verify authenticated read-only approval retrieval, worker/consumer readiness and bounded dependency failure behavior. Reconcile the approved transaction cohort without replaying, acknowledging, or changing financial records during diagnosis.
7. Finance, Treasury, Risk and Compliance supply and review the remaining gate evidence. *(mandatory: functional signoffs — each function owns its gate; resume automation: never — these reviews are the decision, not a workaround.)* Infrastructure health alone never changes the release decision.

## Concise Conclusion

**NO_GO remains the operator decision.** The evidence confirms orchestration startup failures, not completed restoration or empty financial queues. Approval restoration, escrow-assisted settlement and crypto-assisted settlement remain unapproved. No production configuration, credential, payment, settlement or ledger mutation was performed in this investigation. Audit and alert publications are the only operational writes reported here.