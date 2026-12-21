# Executor PNR DNS Repair

Procedure ID: `RB-EXECUTOR-PNR-DNS-REPAIR-001`.
Status: implemented and registered in source; not deployed or executed by this work.
Owner approved the fixed-target implementation and registration in chat. Live
execution still requires its own signed approval, exact confirmation and PNR gate.

## Intent And Scope

Change only the `PNR_PREFLIGHT_URL` environment value for container
`mcp-runbook-executor` in Deployment `korenet-copilot/mcp-runbook-executor`, context
`akskoreneet`, from:

```text
http://koreops-pnr.korenet.svc.cluster.local:8080
```

to the absolute DNS hostname:

```text
http://koreops-pnr.korenet.svc.cluster.local.:8080
```

Preserve scheme, port, PNR authentication, fail-closed checks, kill switch, image,
replicas, service account, credentials, volumes and unrelated configuration.
This does not prove DNS is the cause of a particular timeout. Collect fresh DNS
and authenticated PNR evidence before scheduling the change.

## Evidence Located And Missing

Update: [2026-09-14 export verification](../../Receipts/executor-export-verification-20260914.md)
records a fresh export under correlation `ff1a05e3-c96b-468d-9a3c-622e3c6864a6`,
validated against the operator-supplied hash. Its recovery copy was locally
verified, and the operator confirmed remote sync and continued quiescence.
The subsequent live baseline matched the exported pods and resourceVersion.
Remote sync and quiescence are operator-attested, not independent measurements.
Preserve those accepted attestations; recheck relevant state before mutation.
*(mandatory: signed-envelope attestation binding — operator attestations are
bound into the signed request; role: authorized operator. automation-gap:
machine-verified quiescence/remote-sync evidence — blocked on the same
executor drain-status and durable-store sync APIs noted in
`executor-evidence-export.md`.)*

The repository search for `bundleSha256`, `recoveryCopyVerified` and
`exportCorrelationId` under `Receipts` returned no matches during preparation.
This is a scoped search, not proof that protected exports do not exist elsewhere.

- [Executor build/rollout request](../../Receipts/koreops-executor-rollout-34730338830.parameters.json)
  references build run `34730338830` and source `33ac13d4`. It is a request,
  not export coverage or a verified recovery-copy receipt.
- [NCD verification](../../Receipts/ncd-ce9b5d5f-post-deployment-verification.md)
  concerns a different workload and cannot establish executor preservation.
- [Existing exporter](../../Scripts/operations/export_executor_evidence.py) and
  [migration specification](../../config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml)
  provide an implementation and contract, not evidence that either ran.

The earlier missing-evidence search is historical and is superseded by the
verification record's fresh-export and operator-confirmation sections.
Do not scan secret stores or expose bundle contents.

## Offline Planner

[executorPnrDnsRepairPlan.ts](../../Tools/runbook-executor/src/executorPnrDnsRepairPlan.ts)
validates a supplied cluster UID and stable Deployment snapshot, rejects stale
UID/resourceVersion/spec hash/image inputs, and prepares only the DNS-value patch
with full-spec compare-and-swap tests. Already-configured snapshots yield no patch.
The planner itself has no network or subprocess execution.
`PREPARED_NOT_EXECUTABLE` is not a readiness or approval verdict.

Only its `summary` is suitable for ordinary logging. The in-memory `patch` carries
the original full Deployment spec for compare-and-swap and may include sensitive
environment values; never publish it to chat, logs, Git, Teams or audit payloads.
This planner does not validate pod ownership, preserved evidence, signatures or
PNR. The [execution handler](../../Tools/runbook-executor/src/executorPnrDnsRepairRunbook.ts)
adds those checks at the existing signed executor boundary, using the
[packaged specification](../../config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml).

## Supported Execution Case

This handler supports only a verified-empty pod-local evidence export. Supply the
exact UTF-8 bundle text as `emptyEvidenceBundle`, its recorded `bundleSha256` and
`exportCorrelationId`. Strict parsing rejects any file entry, extra fields, wrong
target or mismatched source pod inventory. Non-empty exports require persistent
storage migration or a different reviewed restoration path; do not discard entries.
Recovery-copy and quiescence booleans bind operator attestations into the signed
request; they do not independently verify cloud sync or stop writers.

Required snapshot inputs are `expectedClusterUid`, `expectedDeploymentUid`,
`expectedResourceVersion`, `expectedSpecSha256` (from `executorSpecSha256`) and
`expectedImage` (exact running digest). The intent is
`REPAIR_EXECUTOR_PNR_DNS_ONLY`, with `movesMoney=false`, `verificationOnly=false`
and this runbook ID. `execute` defaults to false. Dry-run and live invocation each
need a separate fresh signed envelope through the normal executor interface.

The handler uses existing service-account permissions; it adds no RBAC. Job
creation requires explicit current Deployment environment entries for
`SERVICE_BUS_NAMESPACE_FQDN` and `KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON`, plus
existing `secretKeyRef` entries for `PNR_PREFLIGHT_TOKEN` and `TEAMS_WEBHOOK_URL`.
Missing references fail closed. The worker image must be the current reviewed
executor digest and must contain the compiled handler. Publishing/installing that
image is a separate governed rollout, not performed by this DNS operation.

The retained Job has no retries and repeats signature/expiry checks before its
forward mutation. Nonce acceptance remains in the outer executor. The Job carries
the original envelope, never a self-issued signature; keep Job access restricted.
`ACCEPTED` only confirms enqueueing. A lost create response is not retried. The
DNS-only rollback is part of the original approved intent, checks PNR again and
refuses concurrent spec drift. Completion events must be recorded before resuming.

## Execution Preconditions

1. Complete [executor evidence export](executor-evidence-export.md), including
   independent verification of a durable recovery copy. Re-export if source pods
   or evidence change. Prefer completing the existing persistent-storage migration
  before a configuration rollout when evidence is non-empty. This handler's
  empty-export case relies on unchanged source identity and continued quiescence;
  it does not read live evidence files through pod exec or claim restored content.
2. Require stable ready replica parity and record the cluster UID, Deployment UID,
   resourceVersion, complete spec hash, image IDs and original environment value.
3. Confirm the reviewed DNS fix is merged in both executor deployment manifests.
   Do not apply either whole manifest to replace unrelated live configuration.
4. Publish/install the reviewed handler and verify its live registration. The
  existing image-only self-rollout and volume-only migration do not themselves
  apply this DNS change. Source registration alone is not a live deployment.
5. Bind signed approval to the exact target, old/new value, expected identities,
   preservation evidence references, dry-run/execute intent and rollback plan.
   Validate PNR preflight and exact confirmation through the approved executor.
   If PNR is unreachable, stop; do not disable preflight to repair preflight.

## Required Handler Behavior

The implementation enforces:

- Refuse wrong cluster/namespace/Deployment/container, duplicate environment names,
  `valueFrom`, unexpected old values, unstable replicas or identity/spec drift.
- If the new value is already present, report a verified no-op without restarting.
- Perform server-side dry-run of a JSON patch testing UID, resourceVersion and
  original complete spec, then replace only the single environment value.
- Use a detached, bounded worker if self-replacement is required; `ACCEPTED` is not
  completion. Repeat required preflight/evidence checks before mutation.
- Never fetch or print credential values. Do not grant wildcard RBAC or pod exec.
- Verify exact expected spec, owned pod coverage, image IDs, ready replica parity,
  authenticated PNR behavior and the unchanged emptyDir mount contract on replacement
  pods. No independent live content scan or non-empty restoration is performed.
- Emit correlated lifecycle/error events to EventBus and Teams. Preserve source
  evidence, export hashes, Job identity and completion receipt.

## Recovery And Acceptance

On failed verification, do not blindly apply an old Deployment or delete storage.
A reverse DNS-only patch must test the expected post-change state and refuse
concurrent drift. It also replaces pods, so preservation and restoration must
cover rollback. Keep exports and PVC/PV on every failure. If a recovery step is
not verified, report BLOCKED/UNKNOWN rather than rollout success.

Completion requires measured replica/spec parity, authenticated PNR verification,
the verified-empty preservation contract and recorded EventBus/Teams receipts.
Do not label this repair complete based on HTTP 200, build success or an accepted
approval alone. No payment, settlement, ledger or arming action belongs to this runbook.