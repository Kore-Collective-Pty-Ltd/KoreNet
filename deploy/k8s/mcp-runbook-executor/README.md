# Executor evidence storage

`evidence-storage.yaml` declares a dedicated Azure Files CSI StorageClass and
ReadWriteMany claim shared by both executor deployment modes. The class retains
the backing volume after claim deletion. The initial 5Gi request is a provisioning
choice, not a measurement of demand; expansion is enabled. Retention is not backup,
immutability, or protection against deletion by the application or a storage admin.
SMB mount ownership and modes restrict access to executor UID/GID 1000. No
credentials are embedded in these manifests; CSI authentication and storage network
access must be verified in the target cluster before provisioning.

## Deployment prerequisite

Do not apply either deployment manifest to an existing ephemeral evidence volume
until a separately authorized migration has completed. An image-only rollout does
not provision the claim or migrate evidence. Changing the pod template terminates
old pods and can permanently destroy their emptyDir contents.

Deploying a new migration handler into the executor is not an export mechanism:
that rollout itself replaces the source pods. If the running image has no
authorized export capability, an operator must preserve and verify the evidence
from each current pod before any executor image rollout, restart, scale-down, or
volume change. A separate Job cannot mount another pod's emptyDir. Do not work
around this with node filesystem access or privileged workloads. Absence of an
export path is a deployment blocker, not permission to discard the evidence.

The governed migration must target only `akskoreneet`, namespace `korenet-copilot`,
deployment `mcp-runbook-executor`, and the storage resources declared here. It must:

1. Capture current deployment/PV/PVC identities and resource versions; reject drift
   or conflicting existing resources. Verify CSI availability, authentication,
   network policy, provisioning permissions, and the signed approval/PNR gates.
2. Quiesce new execution and drain active runbooks without terminating old pods.
   Preserve evidence from every live executor pod through an authorized export
   path. Record pod UID, relative filename, size, and SHA-256 without exposing
   evidence contents. An empty directory must be verified, not assumed.
3. Provision the retained class and claim. Require a Bound PVC, matching PV claim
   UID, RWX access and Retain policy. Test shared read/write access as UID 1000
   from separate nodes using only migration-specific probe files.
4. Import each pod's evidence without overwriting conflicting paths. Abort on
   conflicting content, incomplete exports, or digest mismatches. Preserve a
   separate verified durable export for recovery before replacing any old pod.
5. Replace only the evidence volume reference with a resource-version guarded
   change. Preserve environment, image, CSI governance configuration, security
   settings, and unrelated concurrent edits. Keep `/tmp` ephemeral.
6. Verify ready replica parity, the actual PVC-backed mounts, imported file
   digests, and persistence after controlled pod replacement before resuming
   execution or running HPA cleanup. Publish correlated audit evidence.

On failure, retain the claim and verified exports. Do not delete storage, recreate
the claim, blindly restore an old whole deployment, or roll back to emptyDir as a
recovery shortcut. Reconcile live state and use a separately reviewed recovery.

The deferred manifest continues to omit the governance CSI mount; evidence storage
does not change that mode's existing governance configuration.

## Azure SQL Persistence Prerequisite

Both deployment variants require `EXECUTOR_SQL_CONNECTION_STRING` from
`runbook-executor-sql` and pin `EXECUTOR_SQL_DATABASE=KoreNetProd`. The SQL-only
SecretProviderClass and read-only CSI mount are separate from governance sync,
so the deferred variant can hydrate SQL without requiring unprovisioned
governance objects. The referenced Key Vault object is
`koreconfigsa/korenet-sql-connection-string`; never embed its value.

Before a governed rollout, verify Workload Identity access, the object, CSI
availability and secret hydration in `korenet-copilot`. These candidate
manifests do not provision the object, change RBAC, migrate historical runs or
prove the database schema is ready. Missing SQL configuration blocks startup;
it never enables a legacy-database or memory fallback. The optional durable source
reference serves only separately specified migration/legacy runbooks.
Azure Files evidence retention remains the existing explicitly specified
storage requirement; `/tmp` remains non-authoritative scratch space.

## Operator procedure

For the standalone export and independent recovery-copy checklist, see
[Executor Evidence Export](../../../docs/runbooks/executor-evidence-export.md).
The separate [PNR DNS repair handoff](../../../docs/runbooks/executor-pnr-dns-repair.md)
is a proposed procedure, not an executable runbook registration.

Runbook: `RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001`. Preparation approval does not
execute it, grant live RBAC, or authorize a bypass of the executor. The export
commands below are for the human operator, not an agent to run against production.

1. Coordinate a maintenance window across concurrent operators. Quiesce new
   executions and drain active runbooks without changing the current pod template.
   The exporter checks stable pod identities and two file scans, but cannot prove
   application-level quiescence. Keep writes quiesced through final verification.
2. Use an existing authorized operator identity to export. Choose an encrypted,
   access-controlled directory outside this repository; on Windows verify its NTFS
   ACL before running. The `0600` file mode is not an NTFS ACL or encryption. The
   bundle contains complete evidence, which may be sensitive; do not attach it to
   chat, Git, Teams, or an audit event. Supply an operator-generated correlation ID:

   ```powershell
   python Scripts/operations/export_executor_evidence.py export --destination $BundlePath --correlation-id $ExportCorrelationId --execution-quiesced
   python Scripts/operations/export_executor_evidence.py verify --bundle $BundlePath --sha256 $BundleSha256
   ```

   Record the returned bundle hash in the approval record. Copy the bundle to a
   separate approved durable recovery location and independently verify the same
   hash there. The exporter creates files exclusively and never replaces an older
   export. Empty evidence is valid only when both scans establish it. Symlinks,
   hard-linked files, changing files, more than 10,000 files or 64MiB per pod, and
   more than four pods fail closed; do not raise these limits without review.
3. Only after verified recovery exports exist, publish and roll out the reviewed
   executor image containing the new handler through the existing signed rollout
   runbook. Do not use an older cleanup-only image or discard concurrent releases.
   Keep execution quiesced. Confirm the handler is registered.
4. Provision `evidence-storage.yaml` through the approved infrastructure path.
   Confirm Bound PVC and PV, matching claimRef UID, Retain, RWX, and CSI driver.
   Record the actual bound PV name, the intended Entra operator-group object ID,
   and the immutable image now serving the executor. Generate a review artifact:

   ```powershell
   python Scripts/operations/export_executor_evidence.py plan --bundle $BundlePath --sha256 $BundleSha256 --operator-group $OperatorGroupObjectId --pv-name $BoundPvName --image $ReviewedExecutorImage > $MigrationPlanPath
   ```

   This command makes no Kubernetes calls and applies nothing. The plan contains
   named-resource Role/ClusterRole bindings for that operator group and
   `mcp-runbook-executor-sa`, plus two nonprivileged, tokenless helper pods. It grants
   no source-pod exec access and no secret, storage-provisioning, wildcard, or
   financial permissions. Existing detached self-rollout Job creation permission
   is a separate prerequisite; this plan does not broaden it. The two helper pods
   target distinct source node names and must actually schedule on different nodes.
   Review RBAC and provision helpers through the approved infrastructure path;
   reject conflicting pre-existing named objects instead of overwriting them.
5. With the approved operator helper access, copy the verified bundle to
   `/tmp/executor-evidence.json` in both `executor-evidence-import` and
   `executor-evidence-verify`, namespace `korenet-copilot`, container `evidence`,
   always explicitly using context `akskoreneet`. The packaged verifier is at
   `/app/Scripts/operations/export_executor_evidence.py`. Run its `restore`
   subcommand on the import helper only, with `--bundle /tmp/executor-evidence.json`
   and the recorded `--sha256`. Run `verify-mounted` with the same arguments on the
   second helper. Restore refuses conflicting files and never overwrites them;
   it also writes a hash-bound probe that must be visible from the other node.
   Helpers must be exclusively controlled during import and verification.
6. Prepare the runbook parameters from freshly read records, never guessed values:
   `expectedClusterUid` is the `kube-system` namespace UID in `akskoreneet`;
   `expectedDeploymentUid` and `expectedResourceVersion` come from the current
   stable executor Deployment. Include `exportCorrelationId`, `bundleSha256`,
   `helperImage`, `executionQuiesced: true`, `recoveryCopyVerified: true`, and the
   exact execution intent from the runbook manifest. The two boolean attestations
   are human assertions, not machine-verified drain or backup guarantees.
7. Obtain a fresh signed approval for `execute: false` and invoke via the runbook
   executor. The dry-run verifies storage identity, evidence on both helpers, and
   a server-side volume-only patch without changing the Deployment. After success,
   obtain a fresh parameter-bound approval for `execute: true` and supply:

   `CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001`

   The executor returns `ACCEPTED` with a Job name. This is not migration success.
   The detached worker repeats the preflight checks, changes only the evidence
   volume with compare-and-swap, and verifies exact template plus ready replica
   parity. It checks helper identities around each evidence read and repeats
   storage and evidence checks after rollout. Those helper checks do not replace
   independent inspection of the executor pods' actual mounts. A worker failure
   or lost audit delivery requires inspection, not retry
   with an old approval. The worker requires Workload Identity access to the
   configured Service Bus, the existing PNR token reference and Teams webhook,
   and network access to those endpoints; validate these before scheduling.
8. Require the detached Job to succeed and its correlated completion event to be
   recorded. Independently verify actual replacement pods mount the PVC, repeat
   imported-file checks after pod replacement, and only then resume execution.
   Archive non-content metadata, hashes, helper identities and Job evidence.
   Through the approved cleanup path remove temporary helper pods and migration
   Role/ClusterRole bindings, retaining the PVC, PV, recovery copies and Job
   evidence according to retention policy. Never delete the claim as cleanup.

All operator failures must be logged and routed with the export/migration
correlation ID to `korenet-infrastructure-errors` and Teams. The offline exporter
prints structured failure metadata but deliberately has no cloud credentials and
cannot deliver those alerts itself; the operator must confirm delivery. If export
fails, keep the original pods. If import fails, keep both the export and the claim.
