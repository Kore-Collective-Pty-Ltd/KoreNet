# Executor PNR DNS Repair

Procedure ID: `RB-EXECUTOR-PNR-DNS-REPAIR-001`.
Status: proposed operator handoff; not registered or executable.
No live configuration mutation is implemented or authorized by this document.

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
locates a historical bundle in the operator-designated export directory. Offline
verification passed, but both source pods differ from the current live pods.
The independently retained export-time hash and durable-copy verification remain
unlocated. This supersedes the earlier absence of a located bundle, not the
requirement for current source coverage and independent recovery evidence.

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

Required but not located: current-pod export coverage, trusted bundle hash,
independent durable-copy verification and quiescence record. Locate protected
records through the operator; do not scan secret stores or expose bundle contents.

## Execution Preconditions

1. Complete [executor evidence export](executor-evidence-export.md), including
   independent verification of a durable recovery copy. Re-export if source pods
   or evidence change. Prefer completing the existing persistent-storage migration
   before a configuration rollout; otherwise require a reviewed evidence-restore
   plan for replacement pods. Keeping a backup alone does not restore runtime state.
2. Require stable ready replica parity and record the cluster UID, Deployment UID,
   resourceVersion, complete spec hash, image IDs and original environment value.
3. Confirm the reviewed DNS fix is merged in both executor deployment manifests.
   Do not apply either whole manifest to replace unrelated live configuration.
4. Obtain a reviewed configuration-capable handler or explicitly approved operator
   infrastructure procedure. The existing self-rollout changes image/restart marker
   only; the evidence-migration handler preserves environment. Neither implements
   this DNS repair. No endpoint is implied by this proposed procedure ID.
5. Bind signed approval to the exact target, old/new value, expected identities,
   preservation evidence references, dry-run/execute intent and rollback plan.
   Validate PNR preflight and exact confirmation through the approved executor.
   If PNR is unreachable, stop; do not disable preflight to repair preflight.

## Required Handler Behavior

The future reviewed implementation must:

- Refuse wrong cluster/namespace/Deployment/container, duplicate environment names,
  `valueFrom`, unexpected old values, unstable replicas or identity/spec drift.
- If the new value is already present, report a verified no-op without restarting.
- Perform server-side dry-run of a JSON patch testing UID, resourceVersion and
  original complete spec, then replace only the single environment value.
- Use a detached, bounded worker if self-replacement is required; `ACCEPTED` is not
  completion. Repeat required preflight/evidence checks before mutation.
- Never fetch or print credential values. Do not grant wildcard RBAC or pod exec.
- Verify exact expected spec, owned pod coverage, image IDs, ready replica parity,
  authenticated PNR behavior and evidence availability on replacement pods.
- Emit correlated lifecycle/error events to EventBus and Teams. Preserve source
  evidence, export hashes, Job identity and completion receipt.

## Recovery And Acceptance

On failed verification, do not blindly apply an old Deployment or delete storage.
A reverse DNS-only patch must test the expected post-change state and refuse
concurrent drift. It also replaces pods, so preservation and restoration must
cover rollback. Keep exports and PVC/PV on every failure. If a recovery step is
not verified, report BLOCKED/UNKNOWN rather than rollout success.

Completion requires measured replica/spec parity, authenticated PNR verification,
evidence restoration/persistence checks and recorded EventBus/Teams receipts.
Do not label this repair complete based on HTTP 200, build success or an accepted
approval alone. No payment, settlement, ledger or arming action belongs to this runbook.