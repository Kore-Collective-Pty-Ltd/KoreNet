# Selected Deployment Image Convergence

## Status and Scope

Source entry points:

- `RB-UMA-SPLIT-BRAIN-CONVERGE-001`: only `korenet/uma`, container `uma`.
- `RB-KRN-SPLIT-BRAIN-CONVERGE-001`: one to ten explicitly selected Deployments
  from the repository/deployment pairs in the existing split-brain inventory,
  plus `korenet/uma`. Larger campaigns require separate approved batches.

Both use [the shared handler](../../Scripts/rb_split_brain_converge_001.py).
Source registration does not mean the handler is built, deployed, live-registered,
or approved for execution. Confirm the deployed executor's catalog and packaged
source before use. No live convergence was performed while implementing this handler.

The inventory's old replica counts, categories, tags, shortened candidate digests
and `goodDigest` placeholders are historical observations, not current evidence.
Only exact repository/deployment pairs are used as the target allowlist. A listed
inactive, absent, paused or non-Deployment workload cannot be enabled by this handler.
It does not scale workloads, change probes, grant RBAC, alter sidecars, write registry
tags, migrate schemas, or execute financial operations. Image deployment can change
application behavior: the operator must review that behavior and its financial impact.
*(mandatory: eyes-on behavioral review bound into the signed approval envelope —
an agent cannot self-certify image safety; role: approving operator; resume
automation: none — this review IS the approval.)*

## Approval Contract

The standard executor enforces trusted RS256 approval, parameter hash, fresh nonce,
PNR and kill-switch checks and the exact runbook confirmation phrase. Both handlers
are dry-run by default; `execute` must be a JSON boolean. Live and dry-run parameter
sets require their own approvals. Deployment of the executor remains separately gated.

Parameters have exactly these supported fields:

| Field | Required meaning |
| --- | --- |
| `targets` | Nonempty list, maximum ten, no duplicate namespace/deployment pair |
| `sourceCommit` | Reviewed lowercase 40-character commit identifier |
| `execute` | Optional boolean, defaults to false |
| `executionIntentObject` | Exact object described below |

The intent object contains `runbookId` matching the chosen entry point,
`requestedAction: CONVERGE_APPROVED_DEPLOYMENT_IMAGES`, `movesMoney: false`, and
`setsCustomerVisible: true`. Extra intent fields are rejected.

Each target contains exactly:

| Field | Required meaning |
| --- | --- |
| `namespace`, `deployment`, `container` | Exact reviewed workload and container identities |
| `image` | Approved convergence image, `korenetsacr.azurecr.io/<allowed-repo>@sha256:<64 lowercase hex>` |
| `recoveryImage` | Separately reviewed immutable recovery baseline from the same repository |
| `imageEvidenceSha256` | SHA-256 identifier of reviewed target-image evidence |
| `recoveryEvidenceSha256` | SHA-256 identifier of reviewed recovery-image evidence |
| `expectedSnapshot` | Exact snapshot object described below |

Evidence hashes are references bound into signed approval. The handler does not
retrieve evidence bundles, verify build provenance or certify image safety from
these hashes. Review the actual bundles, registry manifests, architecture, application
health, persistence/schema compatibility and recovery procedure before signing.
*(mandatory: pre-signature evidence review — the signature is the gate per the
Approval Contract above; role: signing operator; resume automation: none —
delegating review to the requester would collapse separation of duties.)*
Likewise `sourceCommit` is an approval reference, not automatic source-to-image proof.
Never invent an image, evidence hash, UID or snapshot to satisfy validation.

## Snapshot Construction

Use the shared handler's read-only `snapshot(runner, target)` function through an
authorized read environment. It returns the Deployment document and this object:

- `deploymentUid`: live Deployment metadata UID.
- `specSha256`: `sha256(document["spec"])` using the handler's `sha256` function.
- `podsSha256`: the same hash over pod records sorted by `uid`. Each record has
  exactly `uid`, `replicaSetUid`, and the selected container's `imageID`, with only
  a leading `docker-pullable://` removed.

The hash uses UTF-8 JSON, sorted object keys and compact separators, with non-finite
numbers rejected. Use the implementation directly rather than reimplementing JSON
serialization in another language. Pod readiness, unique UIDs, controller ownership
through ReplicaSets, exact replica counts and the Deployment's observed generation
are checked before returning the snapshot. The selected container needs a real
readiness probe. Expression-based selectors are currently refused explicitly.

All current pod images must be immutable IDs in the allowed repository, but they
may differ: that is the mixed state this handler is intended to repair. Recollect
and reapprove after snapshot drift. Do not sign a stale snapshot or treat a recently
successful Kubernetes request as proof that the running application is correct.

## Execution and Recovery

Before any mutation, all selected targets must match signed snapshots and pass
server-side dry runs for both convergence and recovery patches. Immediately before
each mutation the snapshot is checked again. The JSON Patch tests Deployment UID,
resourceVersion and the entire spec, then replaces only the selected image field.
Pods can still change independently between reads and mutation; post-rollout
verification is mandatory, and this is not a transaction across the cluster.

The handler verifies unchanged Deployment identity, exact expected spec, complete
owned Ready pod set and exact selected digest after rollout. Readiness is Kubernetes
readiness, not authenticated UI, ingress or business-flow verification. Verify
those separately before claiming release completion.
*(automation-gap: authenticated UI/business-flow smoke verification — blocked on
synthetic-transaction/probe coverage for the affected services; until then an
operator runs the separate verification pass.)*
OCI index/child equivalence
is not inferred: use a reviewed image reference whose reported image IDs satisfy
the exact-digest contract, or stop and review the registry relationship.

Attempted mutations are recorded before sending the request so a lost response
cannot silently skip recovery. On failure, approved recovery images are attempted
in reverse order; failures are collected without abandoning earlier targets.
Recovery refuses to overwrite a replaced Deployment or unrelated spec edits.
If a failed request provably left the original spec unchanged, that target is left
unchanged; the operation still fails. Recovery converges to the approved recovery
image, not the original mixed-pod distribution.

The handler has a bounded five-hour asynchronous wrapper, Kubernetes query deadlines
of 30 seconds and rollout deadlines of 180 seconds per attempt. Process death,
executor replacement or hard timeout can still interrupt recovery; there is no
durable restart/resume journal. Keep batches small and require an operator recovery
plan *(mandatory: recovery governance — rollback path must be human-reviewed
before a state-changing run; role: operator; resume automation: none — an
unreviewed recovery plan is the failure mode this guards)* and durable executor
audit storage before live use. Do not replace the executor
while a run is active.

The existing executor failure path publishes infrastructure audit events; HIGH and
CRITICAL invocations use its Teams alert routing. JSON results include correlation
and causation IDs. Kubernetes command failures and timeouts omit command payloads.

## Deployment Prerequisites

Build and deploy the reviewed executor source using its governed delivery path.
Confirm both IDs in the live catalog, the helper script and both specs in the image,
and the existing executor identity's get/list access to pods and ReplicaSets plus
get/patch/watch on each selected Deployment. No additional grants ship in this change.
In-cluster execution requires the `korenet-copilot` ServiceAccount environment and
ignores ambient kubeconfig; outside the cluster, context is pinned to `akskoreneet`.

For UMA, neither observed running digest is automatically an approved recovery
baseline. The earlier payroll build receipt is also not recovery approval. Human
selection of reviewed target and recovery artifacts remains required.
*(mandatory: artifact selection is part of the signed approval — the signer, not
the handler, chooses what is converged to; role: signing operator; resume
automation: none.)*