# Executor Evidence Export

Procedure ID: `RB-EXECUTOR-EVIDENCE-EXPORT-001`.
Status: operator procedure only; not registered with `runbooks_execute`.
Implementation: [existing exporter](../../Scripts/operations/export_executor_evidence.py).
This document grants no permissions and does not authorize agent pod execution.

## Scope

- Context: `akskoreneet`.
- Namespace: `korenet-copilot`.
- Deployment and container: `mcp-runbook-executor`.
- Source: `/var/lib/runbook-executor/evidence` on every current owned pod.
- Destination: an existing encrypted, access-controlled directory outside the repo.
- Effect: read source evidence and write a new local bundle. No deployment,
  source-file deletion, credential issuance, or financial operation.

The bundle contains evidence contents, including base64-encoded files. Base64 is
not encryption. Never attach the bundle to chat, Git, Teams, or an audit event.
Use existing authorized operator access; do not grant agent pod exec, use node
filesystem access, or install a new executor image to obtain an export capability.

## Preconditions

1. Quiesce new executions and drain active work without restarting, scaling, or
   replacing executor pods.
   *(mandatory: quiescence attestation — `--execution-quiesced` is an operator
   assertion bound into the export record, not a machine-verified drain;
   role: authorized operator. automation-gap: machine-verified drain status
   endpoint on the executor — blocked on an executor API that reports active
   vs queued work; until then the operator assertion is the control.)*
2. Confirm application-level quiescence independently. Keep writes quiesced until
   the dependent operation's final verification, or repeat the export afterward.
3. Confirm stable Deployment generation and replica parity. The exporter requires
   all owned pods to be Running, ready, non-terminating, and mounted on `emptyDir`.
   A restart or replacement invalidates the old inventory as a current baseline.
4. Verify destination encryption and filesystem access controls. POSIX mode `0600`
   does not establish Windows NTFS ACLs. Identify a separate approved durable
   recovery location; another filename on the same ephemeral disk is insufficient.
5. Select a fresh correlation UUID and unused bundle filenames. Record the reviewed
   exporter source revision. Never overwrite an earlier export.

## Export And Verify

The following commands are for the authorized human operator in the repository
root *(mandatory: secret-free pod access + separation of duties — the runbook
grants no agent pod exec; role: authorized operator; resume automation: none —
pod filesystem reads stay operator-only by design)*. Set `$BundlePath` and
`$RecoveryBundlePath` to approved absolute file paths,
and `$ExportCorrelationId` to the operation's UUID. These are not secrets; do not
substitute credentials. No command below changes a production workload.

```powershell
python Scripts/operations/export_executor_evidence.py export --destination $BundlePath --correlation-id $ExportCorrelationId --execution-quiesced
if ($LASTEXITCODE -ne 0) { throw 'Export failed; retain source pods' }
```

Capture `sha256` from the successful `executor.evidence.export.verified` JSON
output as `$BundleSha256`. Do not compute a new expected hash from an untrusted
replacement file. Then verify the original and a separately stored copy:

```powershell
python Scripts/operations/export_executor_evidence.py verify --bundle $BundlePath --sha256 $BundleSha256
if ($LASTEXITCODE -ne 0) { throw 'Original bundle verification failed' }
[System.IO.File]::Copy($BundlePath, $RecoveryBundlePath, $false)
python Scripts/operations/export_executor_evidence.py verify --bundle $RecoveryBundlePath --sha256 $BundleSha256
if ($LASTEXITCODE -ne 0) { throw 'Recovery copy verification failed' }
```

Run the copy block with terminating-error behavior (`$ErrorActionPreference =
'Stop'`). The destination must not already exist. Independently verify the copy
from its recovery location, preferably in a separate operator session. Confirm
that location's access controls and durability; the verifier does not assess them.

The exporter scans twice, checks file size/content hashes and stable pod inventory,
and creates the bundle exclusively. Limits: four pods; 10,000 files and 64 MiB per
pod. Symlinks, hard links, unsafe paths, changed files, incomplete coverage, or
digest mismatch fail closed. Do not raise limits to force completion.
An empty export is valid only when stable scans establish empty source directories.

## Acceptance Record

Keep a non-content record in the approved audit store containing:

- Procedure ID, exporter revision, export correlation ID and verification UTC times.
- Bundle SHA-256 and source Deployment UID/resourceVersion.
- Each source pod's UID, node, image ID, restart count and file count/total bytes.
- Original verification outcome and separate recovery-copy verification outcome.
- Protected storage references, operator identity and quiescence attestation.
- EventBus and Teams delivery receipts, recorded independently of the CLI result.

Do not copy file contents, sensitive relative filenames, credentials or signatures
into the public record. Inspect detailed bundle metadata only in the protected
operator environment. `verify` checks internal hashes and coverage, not a trusted
digital signature, current pod contents, a previous lost pod, or backup durability.
The CLI's verification event reuses the bundle correlation ID; do not assume its
generated `causationId` is identical. Preserve the original event fields.

Acceptance requires both successful verifications, current source coverage,
independent quiescence confirmation, and the protected recovery location's approval.
A historical build receipt or image digest satisfies none of these requirements.

## Failure And Handoff

On any failure, keep source pods and existing exports; halt dependent rollouts.
Do not delete partial artifacts or retry under an old filename. Publish sanitized
failure metadata with the export correlation ID to `korenet-infrastructure-errors`
and notify Teams. The exporter logs locally but does not deliver cloud alerts.
*(automation-gap: exporter-emitted EventBus/Teams failure alert — blocked on
wiring `export_executor_evidence.py` into the existing EventBus publisher;
until then the operator publishes the sanitized failure record as above.)*

After acceptance, use the existing
[evidence storage migration procedure](../../deploy/k8s/mcp-runbook-executor/README.md)
and `RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001` with its own freshly signed parameters,
exact confirmation and PNR preflight. Export completion is not migration approval.
For DNS repair, follow [the separate handoff](executor-pnr-dns-repair.md).