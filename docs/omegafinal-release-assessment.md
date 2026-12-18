# OmegaFinal Release Assessment

The [assessor](../Scripts/assess_omegafinal_release.py) implements the release requirements from the fleet findings as an **offline acceptance assessment**, not an executor or a replacement approval gate. It reads local evidence and writes one new report. It does not contact cloud services, build images, change workload templates, start Jobs, sign approvals, publish events or authorize execution.

## Collect and Assess

```powershell
python Scripts/generate_omegafinal_software_inventory.py --all-contexts --passes 5 --output artifacts/omegafinal/new-inventory
python Scripts/assess_omegafinal_release.py --inventory artifacts/omegafinal/new-inventory --output artifacts/omegafinal/assessment.json
```

The second command works without a plan and generates the findings, active container target list, preserved workloads, required checks and inventory hash. Missing release evidence is reported as BLOCKED, not filled with manufactured values. Exit 2 means blocking findings; exit 0 means supplied evidence is complete for human review. Neither exit code grants execution authority. The output file must not already exist.

To assess a supplied plan:

```powershell
python Scripts/assess_omegafinal_release.py --inventory artifacts/omegafinal/new-inventory --plan release-plan.json --output artifacts/omegafinal/planned-assessment.json
```

Evidence defaults to a maximum age of 3,600 seconds; `--max-age-seconds` accepts 1 through 86,400. Use actual observation timestamps, never refresh a report timestamp to conceal stale measurements. All five passes must fit the selected observation window. Resume preserves completed observations; it does not refresh them. A fresh campaign needs a new output directory.

## Plan Contract

The plan is a JSON object with these fields:

| Field | Requirement |
|---|---|
| `schema` | `korenet.omegafinal-release-plan/v1` |
| `tenantId` | Actual tenant identity, consistent with every evidence receipt |
| `correlationId` | Inventory correlation, consistent with every evidence receipt |
| `inventorySha256` | Canonical SHA-256 of the complete parsed inventory summary; emitted by the assessor |
| `expectedContexts` | Exact inventory context set, without duplicates; bind independently collected cluster-discovery evidence |
| `evidence` | Global check name to evidence-file reference |
| `targets` | Exactly one entry per active container target emitted by the assessor |

Each target requires:

| Field | Requirement |
|---|---|
| `targetId` | Exact `context/namespace/kind/name/role/container` identifier |
| `targetImage` | Full registry repository plus `@sha256:` and 64 lowercase hex digits |
| `rollbackImage` | Verified immutable rollback image, same digest syntax |
| `sourceCommit` | 40-character lowercase Git SHA with registry provenance evidence |
| `releaseLine` | Reviewed compatibility/release line; do not invent lines to hide drift |
| `owner` | Real release owner; align with observed GitOps ownership |
| `runbookId` | Existing runbook identifier, supported by exact-scope coverage evidence |
| `parametersSha256` | Hash of the exact proposed executor parameters |
| `parameters` | Exact proposed parameter object; canonical sorted-key compact JSON hash must equal `parametersSha256`; never include secret values |
| `platformDigests` | Map of `os/architecture` to platform manifest digest, established from the approved image index |
| `evidence` | Per-target check name to evidence-file reference |

One repository/release-line pair must select one target digest. Vendor components and incompatible platforms are not blindly assigned a common tag. Architecture-specific runtime digests may differ, but each must match its supplied, image-bound platform manifest. A pinned template differing from the target returns `IMAGE_PROMOTION_REQUIRED`; therefore this assesses final acceptance as well as producing pre-release worklists.

## Evidence Contract

Each reference contains `path` (relative to inventory directory) and `sha256` (SHA-256 of the exact file bytes). Absolute paths escaping the directory, traversal and symlinks escaping the root are rejected.

Each referenced JSON object must contain `check`, `subject`, `status: PASS`, `tenantId`, `correlationId`, `receiptId`, timezone-aware `observedAtUtc`, and `bindings`. Failures, missing values, stale timestamps and future observations block acceptance.

- Global subject: `fleet`. Bindings: sorted `expectedContexts` and `inventorySha256`.
- Target subject: exact `targetId`. Bindings: `inventorySha256`, `targetImage`, `rollbackImage`, `sourceCommit`, `runbookId`, `parametersSha256`, `releaseLine`, `owner` and `platformDigests`, all exactly matching the plan.
- Upstream reports with a different nested correlation need genuine lineage reconciliation by their producer, not a rewritten correlation field.
- These normalized files are **supplied claims**. Hashes establish file integrity, not authenticity of the source, SBOM, signature, human approval or runbook registration. A trusted collector/reviewer must verify those claims against the underlying systems. No fixture or self-authored PASS file is production evidence.

Global checks: cluster discovery, deployment verification, publication verification, search catalog, search index health, search result validation, platform replacement and rollback status. Exact keys are emitted in `requiredGlobalChecks`.

Target checks: registry provenance, tests, SBOM, signature verification, release selection, rollback validation, runbook coverage, health, authenticated workflow, tenant isolation, monitoring, EventBus delivery, Teams delivery, transport fan-out, mesh integration and runtime convergence. Exact keys are emitted in `requiredTargetChecks`.

## Findings to Release Work

| Finding | Required work |
|---|---|
| Unobserved or undiscovered cluster | Reconcile approved Azure resource inventory and kubeconfig, repair authorized access; never erase a context just to clear coverage |
| Missing/stale registry artifact | Identify the real source/build pipeline, build an isolated candidate with tests/SBOM/signature/provenance, then select its immutable digest; a newest timestamp alone is not release approval |
| Missing target plan or evidence | Complete the exact target worklist and obtain real evidence; no release is attempted |
| Partial rollout or generation mismatch | Reconcile controller, ReplicaSet and pod evidence; repair source manifests through the owning release process |
| Missing workload selectors or updated replica evidence | Recollect with the extended inventory collector; older snapshots are not silently upgraded |
| Runtime digest mismatch | Resolve manifest index/platform digests and actual pod placement before promotion or rollback |
| Missing configuration or expired external approval | Supply the authorized prerequisite; retain fail-closed application behavior |
| Failed integration/monitoring check | Repair the owning adapter and verify delivery, correlation, tenant isolation and observable outcomes |
| Missing rollback or runbook coverage | Prepare rollback and exact supported scope; a runbook title containing 'multi-cluster' is not coverage evidence |

Zero-replica workloads and suspended CronJobs remain preserved; Jobs are recorded but not restarted. CronJob acceptance requires current template and runtime-convergence evidence from legitimate scheduled executions. The assessor never triggers a run to obtain evidence. Health redirects are interpreted by the service-specific verifier, not assumed to be outages.

## Execution Boundary

`EVIDENCE_COMPLETE_FOR_HUMAN_REVIEW` is not READY, VERIFIED, approval or deployment. Production promotion still goes through the existing executor with exact operator confirmation, trusted signed envelope, passing PNR preflight, kill-switch evaluation, idempotency and audit controls. No authority, RBAC, approval gate or deployment destination is changed by this implementation.

Offline assessments do not automatically publish findings because network side effects would make local/CI validation unsafe. The operator/orchestrator must route actual operational findings to the mapped EventBus topic and Teams using the report correlation, recording delivery receipts separately. Continuous monitoring and live builds/deployments are separate operations, not claimed by this tool.

## Validation

```powershell
python -m pytest tests/test_omegafinal_release_assessment.py tests/test_omegafinal_software_inventory.py --noconftest -o addopts= -q
```

[CI](../.github/workflows/omegafinal-release-assessment.yml) runs isolated, offline tests with read-only repository permission. It has no cloud authentication, deployment step or secret inputs.

## Verification Server Rollout Adapter

The owner-approved [contract](../config/runbooks/RB-MCP-VERIFICATION-ROLLOUT-001.yaml) and [handler](../Tools/runbook-executor/src/verificationMcpRolloutRunbook.ts) add `RB-MCP-VERIFICATION-ROLLOUT-001` to executor source. This is local implementation, not registration in the running executor.

Scope is fixed to `akskoreneet/korenet-copilot/mcp-verification`, container `mcp-verification`, repository `korenetsacr.azurecr.io/mcp/verification`. Extra parameters selecting other targets are rejected. Credentials, replica counts, RBAC, bulk MCP membership and unrelated configuration are not modified.

The signed parameters contain `image`, `rollbackImage`, `sourceCommit`, `expectedUid`, `expectedSpecSha256`, `rollbackOnFailure: true`, and `executionIntentObject`. The intent requires this runbook ID, `requestedAction: ROLLOUT_MCP_VERIFICATION`, `verificationOnly: false`, and `movesMoney: false`. `execute` defaults to false. `expectedSpecSha256` uses `verificationSpecHash` over the complete live deployment spec, preserving array order and sorting object keys.

Baseline validation checks the UID/spec hash, controller generation, replica convergence, and every nondeleting pod owned through the deployment's ReplicaSets. Every owned pod must be Ready and attest the rollback digest. The handler accepts a mutable baseline image reference only when the signed spec hash matches and the actual pod digest attests the immutable rollback image.

A server-side dry-run precedes any change. The live JSON patch tests UID and the entire baseline spec, then replaces only the container image in a copy of that spec. Post-rollout validation checks exact spec, owned-pod digests and suite readiness. On failure, the handler rereads the deployment. It refuses restoration across a UID or unrelated spec change; otherwise it restores the approved immutable rollback digest and verifies recovery. `REFUSED_DRIFT` and `FAILED` are never represented as successful recovery.

Before live use:

1. Review and publish the verification candidate to ACR; verify the actual platform digest, source provenance, security scan and correlated MCP smoke evidence. A local Docker index is not automatically the platform digest expected by this adapter.
2. Build and promote an executor image containing this source registration and its packaged contract through the existing executor release process.
3. Verify the executor's fixed context and authorized read/patch permissions for the target. This implementation applies no RBAC grants.
4. Capture a fresh target UID/spec hash and Ready-pod rollback digest. Bind the exact parameters to a fresh approval envelope. Dry-run and live calls require distinct nonce-bound approvals.
5. Execute only through the existing executor with `CONFIRM RUNBOOK EXECUTION: RB-MCP-VERIFICATION-ROLLOUT-001`, valid signed approval and passing PNR/kill-switch checks.

The handler checks source SHA syntax, not source/image provenance authenticity. The latter remains an explicit review prerequisite. `/readyz` checks suite presence and service identity; retain the full correlated MCP smoke test as separate acceptance evidence.