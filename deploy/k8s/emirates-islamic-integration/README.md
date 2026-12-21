# EIB Deployment Prerequisite Review

Status: BLOCKED_REFERENCE_REVIEW. Source-only, non-executable review dated
2026-10-22. No deployment manifest is emitted because the required inputs cannot
all be grounded in the inspected metadata. No production resource was changed.

Correlation ID and causation ID: `8c7e9221-4ad0-4b58-9dc6-4eca7735e0f2`.
Tenant: `c44685be-fd01-4433-a3b6-c46d3e11b82c`.
Event type: `engineering.eib.deployment_prerequisites.reviewed`.

## Scope And Evidence

Direct read-only `kubectl --context akskoreneet` projections examined only the
two existing EIB-labelled Deployments, their namespace-default ServiceAccounts,
and SecretProviderClass declarations in those same namespaces. Deployment reads
selected image, identity label, environment reference names/keys, envFrom names
and CSI class references. Inline environment values and Secret resources were
not requested. No Key Vault value, credential, token, mounted file or bank data
was read. No pod exec, approval signing or runbook execution was performed.

The first projection failed with a timeout and local quoting error; a corrected,
bounded retry produced the observations below. These are point-in-time metadata
observations, not bank authentication, Secret existence/key verification,
federation checks, permission attestations or approval for identity reuse.

```json
{
  "correlationId": "8c7e9221-4ad0-4b58-9dc6-4eca7735e0f2",
  "causationId": "8c7e9221-4ad0-4b58-9dc6-4eca7735e0f2",
  "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
  "context": "akskoreneet",
  "deployments": [
    {
      "observedAtUtc": "2026-10-22T08:12:20.416Z",
      "namespace": "default",
      "name": "emirates-islamic-bank-module",
      "uid": "3823d2a1-0b57-4bf9-810b-ac899c117563",
      "resourceVersion": "1375281517",
      "image": "korenetsacr.azurecr.io/korenet-api:pattern-hotfix-7.9.35",
      "explicitServiceAccountName": null,
      "workloadIdentityUseLabel": "true",
      "csiClassReferences": [],
      "requiredSettingSecretReferences": {
        "ConnectionStrings__Redis": {
          "name": "korenet-secrets",
          "key": "ConnectionStrings__Redis"
        }
      },
      "envFromSecrets": ["korenet-servicebus-secret", "korenet-sql-connection"],
      "envFromConfigMaps": []
    },
    {
      "observedAtUtc": "2026-10-22T08:12:22.157Z",
      "namespace": "korenet",
      "name": "korenet-akskoreneet-emirates-islamic-bank-module",
      "uid": "3ff618a9-68c2-42a5-b47c-c764473728a7",
      "resourceVersion": "1385907536",
      "image": "korenetsacr.azurecr.io/korenet-api:pattern-hotfix-7.9.35",
      "explicitServiceAccountName": null,
      "workloadIdentityUseLabel": "true",
      "csiClassReferences": [],
      "requiredSettingSecretReferences": {
        "ConnectionStrings__Redis": {
          "name": "korenet-secrets",
          "key": "ConnectionStrings__Redis"
        },
        "JWT__SecretKey": {"name": "korenet-secrets", "key": "jwt-secret"}
      },
      "redisAliasSecretReferences": {
        "REDIS_CONNECTION_STRING": {"name": "koreconfigsa", "key": "REDIS_CONNECTION_STRING"},
        "Redis__ConnectionString": {"name": "koreconfigsa", "key": "REDIS_CONNECTION_STRING"}
      },
      "envFromSecrets": [],
      "envFromConfigMaps": ["korenet-topology-hydration", "korenet-uv-hydration"]
    }
  ],
  "serviceAccounts": [
    {
      "observedAtUtc": "2026-10-22T08:13:27.820Z",
      "namespace": "default",
      "name": "default",
      "uid": "4a0ae356-1af4-4d81-8307-74dc8ef5a8d2",
      "resourceVersion": "1340906922",
      "workloadIdentityClientAnnotationPresent": true,
      "tenantAnnotation": null
    },
    {
      "observedAtUtc": "2026-10-22T08:13:32.447Z",
      "namespace": "korenet",
      "name": "default",
      "uid": "9d6bcab9-51be-4007-81d7-11bc98165321",
      "resourceVersion": "1297683008",
      "workloadIdentityClientAnnotationPresent": true,
      "tenantAnnotation": null
    }
  ],
  "csiSyncContractChecks": [
    {
      "observedAtUtc": "2026-10-22T08:13:29.522Z",
      "namespace": "default",
      "secretNamesChecked": ["korenet-secrets", "koreconfigsa", "korenet-servicebus-secret"],
      "matchingSecretProviderClasses": []
    },
    {
      "observedAtUtc": "2026-10-22T08:13:34.216Z",
      "namespace": "korenet",
      "secretNamesChecked": ["korenet-secrets", "koreconfigsa", "korenet-servicebus-secret"],
      "matchingSecretProviderClasses": []
    }
  ],
  "secretResourcesRequested": false,
  "inlineEnvironmentValuesRequested": false,
  "productionModified": false,
  "manifestRendered": false,
  "registered": false,
  "executable": false
}
```

The CSI check compares each class's `spec.secretObjects[].secretName` with the
listed shared Secret names. Empty matches do not mean the Secrets or bank
credentials do not exist; another controller, namespace, vault, alias or external
system may supply them. Bulk envFrom references do not reveal their keys and
cannot establish the exact mappings required by the proposal builder. Additional
CSI object-name inspection produced no usable terminal evidence and is not relied
on here. The earlier EIB-name-filtered search is not evidence against shared use.

## Required Inputs

| Candidate input | Observed reference or unresolved prerequisite |
| --- | --- |
| `EIB_FLEXCUBE_ENDPOINT` | No explicit mapping in either selected Deployment; approved source name/key unresolved. |
| `EIB_FLEXCUBE_API_KEY` | No explicit mapping in either selected Deployment; approved source name/key unresolved. |
| `EIB_PAYMENT_ENDPOINT` | No explicit mapping in either selected Deployment; approved source name/key unresolved. |
| `EIB_PAYMENT_API_KEY` | No explicit mapping in either selected Deployment; approved source name/key unresolved. |
| `EIB_WEBHOOK_SECRET` | No explicit mapping in either selected Deployment; approved source name/key unresolved. |
| `JWT__SecretKey` | `korenet/korenet-secrets`, key `jwt-secret`, referenced by the korenet workload only. No equivalent default-namespace mapping established. |
| `ConnectionStrings__Redis` | `default/korenet-secrets`, key `ConnectionStrings__Redis`, explicitly referenced. Same names also appear in korenet, but these are different namespace-local resources. |
| ServiceAccount | Both Deployments omit the field; both namespace-default accounts exist with client annotations. Approved EIB reuse, federation and access are not established. |
| SecretProviderClass | Neither selected Deployment mounts CSI; no inspected class syncs the three checked shared Secret names. A suitable default-namespace class is unresolved. |
| Managed Service Bus FQDN | No explicit `SERVICE_BUS_NAMESPACE_FQDN` reference observed. The default workload imports `korenet-servicebus-secret`; its keys/values and the namespace FQDN were not read or inferred. |

The Redis reference is a reuse candidate, not proof its value points to an
Azure-managed backend, is reachable or has durable replay semantics. Do not
introduce a self-hosted or localhost Redis fallback. Do not copy a Secret or
identity across namespaces or grant additional access under this review.

## Source Contract And Candidate

[The proposal builder](../../../Tools/runbook-executor/src/eibDeploymentProposal.ts)
requires all seven exact Secret name/key references, an existing ServiceAccount,
an existing SecretProviderClass and a managed Service Bus FQDN. It targets a
separate `default/emirates-islamic-integration` Deployment and ClusterIP Service.
It returns `registered: false`, `executable: false`. The builder is unchanged.

[The module handoff](../../../EmiratesIslamicBank.Module/README.md) documents
configuration aliases, bank-contract limitations and prior offline verification.
[The publication receipt](../../../Receipts/health/20261022-eib-registry-publication-4108d64a.json)
records this candidate, not a live rollout or reviewed-main provenance:

`korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:4108d64aa1647a63bf5dc172403297179be471faab9bd7454ad9325a42b6529b`

[The platform CSI example](../korenet-platform/secretproviderclass.yaml) is an
opt-in contract in `korenet-copilot`, not an EIB binding in `default`. Its empty
client identifier is not a usable deployment input. Do not transplant it or
invent an identifier, endpoint, credential mapping or Service Bus namespace.

## Minimal Next Action

The service/configuration owner must supply or identify approved default-namespace
Secret name/key mappings for the five bank settings and JWT, confirm the observed
Redis reference uses the approved Azure-managed service, and identify the approved
ServiceAccount, compatible CSI sync contract and managed Service Bus FQDN.
Provide reference metadata and approval provenance only, never secret values.
Any new auth-profile grant requires owner review outside this source-only task.

Once these inputs are established, prepare the non-applied proposal using the
existing builder and independently verify namespace alignment, CSI mappings and
identity binding before deployment review. This document grants no authority to
apply it. Live deployment remains a separate governed operation requiring its
approved execution path, exact confirmation, signed authority and PNR preflight.

Preserve `default/emirates-islamic-bank-module` and
`korenet/korenet-akskoreneet-emirates-islamic-bank-module`, their shared images,
routes and configuration. No executor registry, runtime source, RBAC, agent
governance or other concurrent work was changed.

## Conclusion

High confidence in the explicit reference observations; sufficiency for candidate
deployment cannot be determined from this limited metadata. There are no financial
calculations or bank-authentication findings. The core bank-credential binding gap
cannot be fixed locally from the available evidence. The local repair is an
accurate prerequisite handoff, not fabricated executable configuration.

## Source Approval Update (2026-10-22)

The preceding review remains a historical as-of snapshot. The owner has now
approved implementation and source registration of the fixed-scope native
[runbook specification](../../../config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml).
Status is `SOURCE_REGISTRATION_CANDIDATE`, not a verified source registration:
Prime owns `eibIntegrationRolloutRunbook.ts` and tests; main owns native catalog
registration, dispatch and packaging. `liveRegistered: false` and
`liveExecutable: false` remain in force until a separately approved new executor
rollout and fresh serving catalog/image verification. This approval does not
authorize execution, deployment, RBAC/grants, secrets or identity provisioning.

The contract is first-install-only for the isolated Deployment and ClusterIP
Service, preserves both shared API deployments, and refuses preexisting targets.
Live execution requires commit-time gate rechecks; uncertain creation, withdrawn
gates or unsafe UID-preconditioned cleanup require pending reconciliation.
The five bank references plus JWT/Redis and approved Workload Identity bindings
remain external prerequisites. Publication evidence above is not manufactured
reviewed-main provenance, bank authentication or payment-canary evidence.

Main's minimal packaging closure is one Dockerfile payload-stage instruction:
`COPY config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml ./config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml`.
Use an existing scratch payload stage merged into the final image. The existing
`src` builder copy/build and final `dist` copy cover the native handler and pure
helper/preflight modules. PowerShell already recursively stages `src` and
`config/runbooks`; Python derives its inputs from Dockerfile COPY instructions.
Neither stager needs an EIB-specific edit, and no Python scriptRegistry mapping,
static Kubernetes manifest, package dependency or generated-header repair is
needed for this in-memory native contract.

Main's registration tests must assert the exact ID, native import/dispatch and
strict schema, descriptor/listing parity, all native gates and required live
`beforeCommit` callback. Assert the spec COPY is present, both stagers cover it,
and the built image contains the spec and compiled handler/helper/preflight.
Compare unrelated catalog rows as full-row multisets. Behavior tests must cover
offline zero I/O, all strict-input/hash/provenance/metadata failures, existing
targets, server dry-run ordering, repeated absence/gate checks, two Ready replicas,
runtime digest/generation and Service-UID-owned EndpointSlices. Cover partial
creation, missing create receipts, concurrent replacement/modification, exact
UID delete preconditions, gate withdrawal, ambiguous outcomes, nonce replay and
audit-delivery failure without mutation replay. These are required main/Prime
assertions, not tests claimed completed by this documentation change.
