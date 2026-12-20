# OpenAPI Endpoint Repair

## RESOLVED: the 2026-09-18 rollout was approved; the suspicion was a tool artefact

Everything below about unresolved attribution and a possible ungoverned change is
**superseded**. It is retained only to show how the wrong conclusion was reached.

After the provenance ordering fix was released, the same question was re-asked
through the corrected read path. The store reported `scanned: 863`,
`scanComplete: true` — the entire table, not a sample. Both envelopes previously
believed missing were found (`7e82c302...` at `2026-09-18T21:22:19.628Z` and
`45871e33...` at `2026-09-19T02:28:41.525Z`). The records were never absent; the
old query truncated before sorting and returned an arbitrary subset.

In the image-change window the record is unambiguous:

```text
2026-09-18T18:51:35.156Z  RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03  bryan-maiden
```

The container image was written at `2026-09-18T18:52:08Z` — 33 seconds after an
approved executor-rollout envelope was accepted. The `kubectl-set` field manager
was that runbook's own script executing inside the pod, which is precisely why a
field-manager name was never treated as attribution.

**The rollout was approved and governed.** The earlier reasoning that no approval
existed was produced by the defective read path, not by any real gap in control.
Absence of a record was never evidence, and is now reported as such by the tool.

## Corrected finding: a build-lineage regression, not a bypass

A real defect remains, but it is narrower than suspected. The approved rollout
promoted an image built on a baseline that predated the Redis enablement, so it
shipped the Redis client fix while reverting the enablement default from `false`
to `true`. The runbook was consequently registered but disabled, and a dry run
was refused at the registry gate with no change made to the API deployment.

This was corrected through the governed two-stage path. The build receipt records
`deploymentPerformed: false` and an authenticated human dispatch actor; the
rollout was digest-pinned, PNR and kill-switch gated, with automatic rollback
armed. Live state afterwards: generation 764, two of two replicas ready, zero
restarts, evidence volume still mounted, and
`RB-API-REDIS-ALIAS-RECONCILE-001` reporting `disabledForExecution: false`,
`registrationStatus: ACTIVE`, `implementationStatus: READY`, with arming,
execution-intent and approval gates all retained. 48 runbooks remain
deliberately disabled.

## Correction: Client Fix Is Now Live With Findings Outstanding

An earlier section below states no rollout of the client fix was performed and
that the candidate was not cleared for deployment. That statement is no longer
accurate for the current cluster state and is retained only as history.

Live inspection on `2026-09-21T18:16:19Z` found the executor deployment at
generation/observed 763 with two updated, ready replicas, and both the pod
specification and the running container image identities resolving to digest
`4cfec809...e9549`, the published client-fix image. Template rollout identifier
`d5ec8540-3c81-4f10-bc32-7195eb680269`. Evidence claim
`runbook-executor-evidence` remains mounted on both pods.

This rollout was not performed by this session. It was not observed being
approved here, so the approving correlation identifier and approver are unknown
from this vantage point and should be reconciled against executor audit
evidence rather than assumed.

### Rollout attribution attempted and left unresolved

The deployment's `managedFields` show the container image field was last
written by field manager `kubectl-set` at `2026-09-18T18:52:08Z`, immediately
followed by `kubectl-patch` at `18:52:09Z`, which is when ReplicaSet revision
477 carrying the client-fix digest was created. No other field manager has ever
written the image field, and the deployment is not tracked by ArgoCD. The
`korenet.cloud/self-rollout-id` value `d5ec8540-...` was written by that
`kubectl-patch` call. A field manager name does not distinguish a human running
`kubectl set image` from a runbook script invoking the same command inside the
pod, so this alone does not attribute the change.

The executor's own accepted-approval provenance shows no approval between
`2026-09-18T04:58:37Z` (13.89 hours before the change) and
`2026-09-19T02:17:38Z` (7.42 hours after). **That absence must not be read as
proof the rollout was ungoverned.** The provenance store is demonstrably
incomplete for this period: the previous container's own logs record two
envelopes accepted at `2026-09-18T21:22:21Z` (nonce `7e82c302...`, correlation
`167b6981-...`) and `2026-09-19T02:28:42Z` (nonce `45871e33...`), and neither
appears in the returned records, even though records from both before and after
those times are present. Two later envelopes from the same pod
(`05fbd237...`, `1fd89869...`) were found. All 100 returned records reported
`integrityValid: true`.

Attribution of the rollout therefore remains unresolved and cannot be settled
from these sources. It should be reconciled against Service Bus audit events
and the evidence volume, which were not read here.

### Audit completeness gap

Independently of the rollout question, accepted approval envelopes proven by
container logs are missing from the tamper-evident accepted-approval store.
Individual record integrity is not the issue; set completeness is. For the
component that enforces the approval gate, an incomplete approval record
undermines after-the-fact review, and any reasoning that treats "no record" as
"no approval" — including automated reasoning — will reach false conclusions.

### Root cause: the records were never missing, the query was ordered wrongly

Source analysis of `AzureTableApprovalNonceStore.query` identified the defect.
Approval records are written to Azure Table Storage with `rowKey` set to
`nonceSha256`. Azure Tables returns entities ordered by partition and row key,
so records are enumerated in **hash order, which is unrelated to time**.

The query then stopped as soon as it had collected `limit` matches and sorted
**after** truncating:

```text
scan (hash order) -> stop at 100 matches -> sort those 100 by recordedAt
```

The result was an arbitrary sample of the table, sorted so that it *looked*
like the most recent records. That is exactly what was observed: records from
2026-07-22 present while two known 2026-09-18 and 2026-09-19 approvals were
absent, with records on either side of them. A fixed scan ceiling of 1000
entities was also applied silently, so a caller could not tell a partial answer
from a total one. The store was not losing data; the read path misrepresented it.

The query now collects all matching records within the scan budget, sorts by
`recordedAt` descending, and only then truncates to `limit`. It also reports
`scanned` and `scanComplete`, and the tool response carries
`absenceIsNotEvidence` when the scan was truncated, so a partial result can no
longer be mistaken for an exhaustive one.

The in-memory store used by tests already filtered, sorted and truncated in the
correct order, which is why the production defect was never caught. A
regression test now feeds entities in an order where the newest record arrives
last and asserts the newest are returned; that test fails against the previous
implementation. Full executor suite: 2062 passing, with 3 pre-existing failures
in unrelated suites (`paylockxSiteDeploy`, `teamsR1ReviewRelease`,
`executorPnrDnsRepair`) that reference identifiers absent from both `HEAD` and
the working tree and so fail independently of this change.

This fix is source-only and uncommitted. It is **not** deployed, and it does
not retroactively answer the attribution question above — it means the question
can be answered correctly once the fix is released and the table is re-queried.

### Replica restart cause not established

The restart reported above was investigated and remains unexplained. The
terminated container's final log line is a `CRITICAL` failure of
`RB-TIER-ONE-TRADING-ROLLOUT-001` (exit 11) at `2026-09-20T22:46:29.776Z`; the
container was killed roughly 0.2 seconds later at `22:46:30Z`.

Three hypotheses were tested and none is supported. Resource exhaustion is
implausible: the limit is 2Gi while live usage is 61Mi and 139Mi, and the
termination reason is `Error`, not `OOMKilled`. A liveness timeout is
arithmetically available — the probe tolerates 60s of unresponsiveness
(20s x 3) and the failing runbook ran 89.6s — but this is contradicted by
`RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001` runs of 776s and 752s on the same
container that caused no kill. A node-level event is excluded: this pod was the
only container terminated cluster-wide within ten minutes, and the only
termination on node `aks-bytescache2-34018960-vmss000000` since 2026-09-13.

What is established is correlation with a failing rollout runbook, not a cause.
No remediation was attempted.

Two consequences follow. First, the 19 Critical and 209 High scanner findings
recorded below are no longer a prospective deployment blocker; they are open
findings against a running production image, and the recorded
`humanSecurityReviewRequired` state is still unsatisfied and unwaived. Second,
one replica shows two restarts, with the previous container terminated at
`2026-09-20T22:46:30Z` with exit code 137 and reason `Error`. Kubernetes
retained no events for that pod, so the cause is not established; exit code 137
indicates the process was killed, which is consistent with several causes and
is not by itself evidence of a fault in the client fix.

No deployment, remediation or reconciliation action was taken in response to
these observations.

## Refreshed Redis Dry-Run Request Prepared

Because the fixed executor is now the running version, the outstanding Redis
dry run can be retried, but the previously prepared packet is stale. The
historical packet recorded resourceVersion `1242679422`; the live API
deployment `default/korenet-korenet-api` now reports `1243389583` at
generation 505 with two ready replicas.

A refreshed, snapshot-bound request was prepared at
[the dated parameters receipt](../../Receipts/api-redis-alias-reconciliation.20260921.dry-run.parameters.json).
It pins cluster `ceec36d9-8979-4aa5-8949-a3670c9004fd`, deployment
`865d11e1-2c4b-49db-a4f9-68f4edd46236`, specification hash
`7c76817b...86ea9` and the current API image digest `2e1bc155...310b0`. The
specification hash is unchanged from the historical packet, so the workload
specification itself did not drift; only the resource version advanced.

The request carries `execute: false`, with `movesMoney` and `rotateSecrets`
both false. Planning was executed offline against the same planner contained in
the live image, in a network-isolated, read-only container, and reported the
aliases are still not reconciled. Two independent live reads produced the
identical canonical parameter hash
`304fa88d19b79416020f9b883324614aa94ac7bc733e173969b0d3ea6f1cbcb5`.

The historical packet was left unmodified. Nothing was submitted to the
executor. Execution still requires a fresh confirmation phrase, a freshly
minted approval envelope bound to this parameter hash, and the PNR preflight
gate; the prior approvals for this runbook are consumed and must not be
replayed.

## Exact Client-Fix Scan Completed With Findings

The [image-bound security receipt](../../Receipts/redis-client-fix-security-scan.json)
records the completed scan of published client-fix digest `4cfec809...e9549`.
The first scan timed out during analysis and produced no report. The bounded
retry completed at `2026-09-18T18:13:05.419465901Z`, exit code 0, without OOM,
using Trivy 0.69.3, networking disabled and a private cache. Its database was
updated at `2026-09-17T19:08:59.467565357Z`; no live database update was used.

Independent OCI index, platform and configuration hash checks matched the
published image, and the report ImageID and DiffIDs matched the archive's
configuration and layer identities. Report SHA-256:
`725b936184d88f46017bfaa149c9109664b6a2c53b66cc10a54f6354171aa0c2`.

Node and independent Python calculations agree: 19 Critical, 209 High,
315 Medium, 188 Low and 5 Unknown package occurrences, representing 374 unique
vulnerability identifiers. Each report Vulnerabilities entry is counted once;
the same identifier can affect multiple packages. Of the High/Critical entries,
101 have scanner-reported fixes and 127 do not. Affected High/Critical components
include Debian packages, Node.js packages, Helm, kubelogin and Terraform.

These are scanner findings, not proven runtime exploitability. No fixes were
installed by the scan, no findings were suppressed, and no security waiver was
granted. The functional fix remains verified by 93 tests and the synthetic HTTPS
reproduction, but the candidate is not cleared for deployment. Remediation or
human security applicability review is required in addition to the existing
fresh confirmation, signed approval and PNR gates. No rollout or Redis
reconciliation was performed. Earlier no-fresh-scan notes below are historical.

## Explicit Client Fix Candidate Published

Live baseline inspection found generation/observed 747, resourceVersion
`1244989369`, unchanged executor UID and two desired/updated/ready/available
replicas on image
`38cd1e3ae16000b2cc2390e2992733c5879736b6dd31f59559cfa29b0b410c35`.
Evidence PVC `runbook-executor-evidence` remains mounted. This baseline had
the older generic Redis diagnostics; the candidate restores the previously
tested diagnostics alongside the explicit Kubernetes configuration fix.

The candidate changes only `dist/apiRedisAliasRunbook.js`. Full application
inventory comparison passed with no added/removed files, preserved modes,
ownership and symlinks, and identical container runtime configuration. An
initial COPY mode mismatch was detected and corrected before publication;
the published module retains the baseline's `0644`, UID/GID `0:0` metadata.
Source SHA-256:
`298b378a6280d0ffda799bb4228eefc1919e7bb7b2c506bd6afd54daccd2e379`.
Compiled module SHA-256:
`6d1c0f3a30d789c54934c55148605644c05db324cbb330dbfbdc3b2b402ab8c5`.

All 93 tests in four suites passed against the exact packaged candidate.
The real-client synthetic HTTPS test also passed on that image: the original
arguments reproduced localhost fallback, while the explicit-config wrapper
read version and deployment data, authenticated through the token file,
rejected an untrusted certificate and missing token, and removed temporary
configuration. No production credentials or production API calls were used.

Published tag: `redis-client-fix-38cd-6d1c0f3a30d7` in
`korenetsacr.azurecr.io/mcp/runbook-executor`. Push and independent registry
readback agree on OCI digest
`4cfec809a5ed75e474957be1038d5e226cece9725fa5690d044fb600a29e9549`,
linux/amd64 child
`8c01d9ae4f2b4d4f23efca0a694da80a81ca2a37389de996b625c5cf34a187a5`.

The [unsigned client-fix rollout packet](../../Receipts/redis-client-fix-executor-rollout.parameters.json)
passed identity, baseline, source-hash and scope checks. Canonical parameters
SHA-256: `5a3cf2c8daf23a9379952b4a372a55d5a6cdb356cfd02043ac12776ff84d2f2c`.
Its intent is image-only client repair, not Redis reconciliation, Secret
rotation, storage mutation or RBAC changes. Observed baseline fields are
intent metadata, not server-side CAS guarantees; refresh before submission.

No rollout or signing occurred. The image inherits existing OS/CLI packages;
no fresh vulnerability scan, security waiver or full operational server startup
is claimed. Parallel hardening findings remain outside this one-module fix and
are not waived by test success. Production verification still requires a
governed rollout and a separately confirmed, signed Redis dry run. Prior
approvals remain consumed. The earlier source-only status below is historical.

## Localhost Fallback Reproduced And Fixed Locally

The operator's sanitized request trace reports `kubectl` requesting
`localhost:8080/version` and receiving `404 Not Found`, rather than contacting
the configured Kubernetes API service `10.0.0.1:443`. Separately, operator
Node HTTPS probes with the mounted CA and token returned HTTP 200 and
`gitVersion: v1.32.6` through both that service and its observed backend.
This identifies incorrect client endpoint selection, not a missing deployment
or failed Redis authentication. The explicit-SNI and HTTP/1.1 kubectl probes
did not correct the failure. Client/server version skew remains a separate
verified compatibility issue; it is not established as the mechanism causing
the endpoint fallback.

An isolated reproduction used the packaged client from diagnostic image
`232492c6860509b3e21465af31066ef4138cbb757155baf0440a20eac88e39ac`,
a loopback synthetic HTTPS API, synthetic CA/token projection, UID 1000,
read-only root filesystem and no external network. With Kubernetes service
environment variables set and KUBECONFIG unset, the original command arguments
failed and its diagnostic trace showed localhost fallback. In the same test,
the compiled fixed wrapper successfully read version and deployment metadata.

The local [Redis wrapper](../../Tools/runbook-executor/src/apiRedisAliasRunbook.ts)
now creates a private temporary kubeconfig with an explicit HTTPS service
endpoint, mounted CA reference, token-file reference and selected context.
It never reads or copies token bytes into that file or command arguments.
Incomplete service environment, invalid IP/port or unexpected executor namespace
is rejected. Local non-cluster calls use the named `akskoreneet` context.
Temporary configuration is removed in a finally block; existing runbook gates,
target restrictions and Redis mutation behavior are unchanged.

Verification: 50 focused tests passed; focused TypeScript compilation passed;
93 compiled-module Redis/approval/PNR/Teams tests passed. The synthetic real-client
test also verified token-file authentication, rejection of an untrusted
certificate and missing token, and cleanup after success/failure. No production
credentials or pod execution were used by these local tests. Test probe:
[local HTTPS reproduction](../../.tmp/verify-redis-explicit-client.cjs).

The fix is source-only and has not been published or deployed. Production
resolution still requires a current-baseline-preserving image, governed rollout
and separately approved dry-run verification. Prior accepted approvals remain
consumed. Historical unresolved-cause notes below predate this evidence.

## Diagnostic Dry Run: Deployment Read Failed

The separately confirmed `execute: false` retry was submitted once under
correlation `f632abe9-091e-42b1-9042-8d37987fc1f6`. Its fresh signature binds
the unchanged request hash
`3e8f4fc43e1d90b955a28cf51ceea2390419a879997e7f367bb4c18742d6fe9f`.
The previous `f85ecdb7...` envelope expired with zero acceptance records returned
by its provenance lookup; it was not reused.

The deployed diagnostic handler returned `FAILED` with
`stage: snapshot-deployment-read`, `reason: PROCESS_EXIT_FAILED`,
`mutationAttempted: false` and `rollback: NOT_REQUIRED`. This identifies a
nonzero kubectl exit before deployment JSON parsing, cluster-identity reading,
canonical Secret access or Redis authentication. The submitted approval must
not be replayed. No alias mutation or Secret rotation was attempted.

Post-failure metadata retains API resourceVersion `1242679422` and two ready
replicas. Namespace NetworkPolicy listing is empty. Current service-account
discovery authorization checks permit `/api`, `/apis` and `/apis/apps/v1`;
earlier exact deployment-read authorization also passed. Offline image metadata
shows HOME `/home/node`, no KUBECONFIG override and no default kubeconfig file.
These checks do not establish the in-pod command's actual exit cause at run time.
Raw subprocess stderr remains suppressed. Root cause is unresolved; no further
retry, permission expansion or live configuration change was performed.

## Diagnostic Rollout Completed

The confirmed [diagnostic image request](../../Receipts/redis-diagnostics-executor-rollout.parameters.json)
completed under correlation `8083ab4c-1493-4e4b-aca4-bf2d8ed04de5`.
The earlier `0c695725...` envelope expired unused; its approval-provenance
lookup returned zero accepted records. A fresh signature bound to unchanged
parameters hash `e58b5378e3ff90872462ea77f1d190cbfd8613a9885a55e4697663009c7d0e86`
was accepted at `2026-09-18T04:58:37.885Z`, before expiry. The new approval
is consumed and must not be replayed.

Job `executor-rollout-8083ab4c-149`, UID
`6456573f-2c34-40d3-9b48-f3e7a5dbf364`, completed at
`2026-09-18T05:00:19Z`. Independent verification at
`2026-09-18T05:00:43.9928133Z` confirmed unchanged deployment UID,
generation/observed 742, resourceVersion `1243212467`, and two updated,
ready and available replicas. Spec and both actual container image IDs match
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:232492c6860509b3e21465af31066ef4138cbb757155baf0440a20eac88e39ac`.
Both pods have zero restarts and retain PVC `runbook-executor-evidence`:

- `mcp-runbook-executor-55d7764574-476rp`, UID
	`0a0e61d3-415c-43ec-94a2-8c5e8c8b0b52`.
- `mcp-runbook-executor-55d7764574-kwx29`, UID
	`70b64a41-b15d-4669-a58f-46cf44903e96`.

The API remains at resourceVersion `1242679422`, generation 503, with two
ready replicas and the same immutable image. No Redis reconciliation was
invoked during this rollout. The next `execute: false` invocation requires its
own fresh confirmation and signed approval. The original snapshot failure is
not yet resolved; the deployed diagnostics now distinguish the snapshot steps
and fixed subprocess failure categories. Publication-only notes below are
historical and do not represent an outstanding diagnostic deployment.

## Diagnostic Candidate Published

The diagnostic handler now distinguishes `snapshot-deployment-read`,
`snapshot-cluster-read` and `snapshot-validation`, and exposes only fixed
subprocess reason codes for launch, input, output-limit and exit failures.
Raw stderr, exception messages and credentials remain excluded. Authentication,
targets, patch logic and approval gates are unchanged. The offline client probe
did not distinguish default kubeconfig behavior from `--kubeconfig=/dev/null`;
no speculative client configuration change was made.

Focused tests pass: 40 planner/handler cases, including mocked subprocess
failures and redaction. Focused TypeScript compilation passed. Four suites
against the actual compiled candidate passed all 83 tests in a network-disabled,
read-only container. The initial namespace-import spy failure was fixed in the
test by using the CommonJS module export.

The candidate inherits the live `2a3a349c...` executor image. Full application
inventory comparison verified only `dist/apiRedisAliasRunbook.js` changed,
with no added/removed files, preserved ownership/modes and identical runtime
configuration. Source SHA-256:
`5102b5d666bb5931c3e4afba3f079bc4e329457eb370cbdd2aa954c113289a5a`;
compiled handler SHA-256:
`9aa650d7e27166806c016e194618e36a74bfac7f9bc521dd67e261a62780f145`.

Published tag: `redis-diagnostics-9aa650d7e271` in
`korenetsacr.azurecr.io/mcp/runbook-executor`. Push and independent registry
readback agree on OCI digest
`232492c6860509b3e21465af31066ef4138cbb757155baf0440a20eac88e39ac`,
with linux/amd64 child
`84b43cdbdc0084f63f42d6a5f8c4478cb01ae441e4bf3d6f2159153258a38b4b`.

The [unsigned diagnostic rollout request](../../Receipts/redis-diagnostics-executor-rollout.parameters.json)
matches this candidate and preserves storage and permissions. Last observed
executor generation/observed was 740, resourceVersion `1242865671`, with two
updated/ready replicas and the evidence PVC retained. Refresh before submission.
No deployment, retry or new signing occurred. This is an observability repair,
not a demonstrated resolution of the production snapshot failure. A new rollout
confirmation and signed approval are required; the failed dry-run approval
remains consumed. No full server startup or fresh vulnerability scan is claimed.

## Dry-Run Stage Recovered; Local Diagnostics Repaired

Timestamp-targeted, non-destructive seeking in the executor's configured
`korenet-servicebus` / `korenet-infrastructure-errors` / `error-archiver`
recovered correlation `9c0f10b8-d031-4f5d-8293-637736f5ec91`.
The `REDIS_RECONCILIATION_FAILED` event at `2026-09-18T03:37:25.844Z`
reports `stage: snapshot`, `mutationAttempted: false`,
`rollback: NOT_REQUIRED`. The initial archive peek started at August 17;
the earlier bounded scans did not reach the relevant time. No messages were
locked, received or consumed by the successful search.

The failure occurred before canonical Secret retrieval, Redis authentication
and baseline health verification. Subsequent exact-resource authorization checks
permit both snapshot reads for `mcp-runbook-executor-sa`. A fresh snapshot read
under that service-account identity passed the deployed planner against the
original signed parameters. The deployment response was below the subprocess
output limit, and the executor has service-account token mounting enabled with
no explicit Kubernetes client environment override. These later checks do not
establish which snapshot operation failed inside the executor at execution time.
The underlying process/read failure remains unresolved; no credential mismatch
or Redis outage is established.

The local [handler](../../Tools/runbook-executor/src/apiRedisAliasRunbook.ts)
now preserves internally generated stage, mutation flag and rollback outcome
in the error text retained by the outer executor. Raw exception text and Secret
values remain excluded. All 34 focused planner/handler tests pass, including
snapshot-stage dry-run failure, source-read exclusion, rollback and redaction.
This diagnostic repair is not built, published or deployed. The consumed
approval was not replayed; no new runbook was invoked. The following failed-run
record is historical and its missing-stage limitation is resolved by this event.

## Redis Dry Run Failed; Stage Unresolved

The confirmed `execute: false` request was submitted once under correlation
`9c0f10b8-d031-4f5d-8293-637736f5ec91`, bound to request hash
`3e8f4fc43e1d90b955a28cf51ceea2390419a879997e7f367bb4c18742d6fe9f`.
The prior `0725b29c...` envelope expired unused; its authority-provenance query
returned zero accepted records. A fresh signature was issued at
`2026-09-18T03:36:58.253Z`, expiring at `03:40:58.253Z`.

Correlated executor logs show signature acceptance at `03:37:24.096Z`,
authorization at `03:37:24.142Z`, and failure at `03:37:27.526Z` on
2026-09-18. The response reports Redis reconciliation failure but omits the
handler's structured stage and rollback fields. This approval is consumed;
do not replay it or promote the request to `execute: true`.

Independent API metadata readback still reports resourceVersion `1242679422`,
generation 503 and two ready replicas. No alias mutation or Secret rotation
was requested. These checks do not establish canonical-source equality,
successful authentication or completed aggregate-health verification.

The handler routes its detailed failure event to `korenet-infrastructure-errors`.
A non-destructive MCP peek and a separate bounded SDK scan of 2000 messages in
`korenet-servicebus` / `error-archiver` did not recover this correlation.
No messages were consumed. This does not prove absence from the full archive
or establish that this namespace contains the executor's event.
The failing stage and root cause remain unresolved; obtain the correlated
`REDIS_RECONCILIATION_FAILED` event from the executor's authoritative audit sink
before choosing remediation. Do not infer credential mismatch from this failure.

## First Redis Dry Run Prepared

The [unsigned dry-run request](../../Receipts/api-redis-alias-reconciliation.dry-run.parameters.json)
targets only `default/korenet-korenet-api` with `execute: false`. The deployed
planner accepted two successive deployment reads at generation 503,
resourceVersion `1242679422`, with two ready replicas and immutable image
`2e1bc15535fa891419c386066ef7d98dcadd88efaf788444d67c665d08b310b0`.
The snapshot spec hash is
`7c76817bf0b6b32c99bc26ba1293c55ada5ba8684d0b2ee01dc97e297ce86ea9`;
canonical request hash is
`3e8f4fc43e1d90b955a28cf51ceea2390419a879997e7f367bb4c18742d6fe9f`.

The planner reports `alreadyConfigured: false`. This does not establish a Redis
outage or validate the source credentials. No Secret contents were retrieved by
these preparation checks. The separately confirmed, signed dry run will compare
the canonical vault source with its Kubernetes projection, perform TLS/PING and
aggregate health checks, and validate the proposed patch server-side without
persisting it. It will not reconcile aliases or rotate Secrets. Refresh snapshot
guards if the deployment changes before signing. No dry run has been submitted.

## Redis Enablement Rollout Completed

The owner-confirmed [image-only request](../../Receipts/redis-crypto-compatible-enablement.parameters.json)
completed under correlation `0f028146-70fe-4629-8d93-dd279e85000c`.
The earlier `b185bf5a...` envelope expired unused; the approval audit query
returned no accepted record for it. A fresh 240-second RS256 envelope bound to
the unchanged parameters hash
`23311652cd516b667ae5133c487cda87df1f17b00181d7068524eaf7e0bd5c17`
was accepted at `2026-09-18T03:13:14.692Z`, before expiry. This approval is
consumed and must not be replayed.

Job `executor-rollout-0f028146-70f`, UID
`eb1384b4-ed98-4076-82aa-a7398fe6e750`, reached `Complete=True` at
`2026-09-18T03:16:43Z`. Independent verification at
`2026-09-18T03:17:11.5511996Z` confirmed unchanged deployment UID,
generation/observed 740, resourceVersion `1242865671`, and two updated,
ready and available replicas. The spec and both actual pod image IDs match
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:2a3a349cfa98364cfa2c540d7f96a8bb1b6efc446877219bdd43bcb0fa6a4547`.
The rollout marker matches the accepted correlation. Pods have zero restarts:

- `mcp-runbook-executor-7dfc695dff-25h94`, UID
	`5d9dfec2-6814-49d7-95d0-ca3c36d080c1`.
- `mcp-runbook-executor-7dfc695dff-759rr`, UID
	`2ec702bc-4ddf-4087-9f06-158f2b94c85a`.

Both pods retain evidence PVC `runbook-executor-evidence`. The live catalog
reports `RB-API-REDIS-ALIAS-RECONCILE-001` ACTIVE/READY and enabled, with
arming eligibility and execution-intent requirements retained. The Redis
read-grant installer, Thorium activation, evidence migration and portal callback
registrations remain present and enabled. Catalog readiness describes the
registration, not successful Redis source/connection verification.

No Redis reconciliation, Secret change or financial action was executed.
The first reconciliation invocation remains a separately confirmed and signed
`execute: false` request. The publication and preparation sections below are
historical; they do not indicate an outstanding executor deployment.

## Crypto-Compatible Redis Enablement Published

The earlier `73f6eec2...` candidate is superseded and must not be deployed over
the newer crypto-compatible executor. Live readback confirmed generation/observed
738, resourceVersion `1242423817`, two updated/ready replicas, unchanged deployment
UID and retained evidence PVC. Its installed image is
`660f3aed570a6d2258e3f6ee58951e7b008039750128d0a7d43f7aa848bce63e`.

The rebuilt Redis enablement candidate inherits that exact baseline. Preservation
comparison records only `dist/index.js` modified, no added or removed application
files, and unchanged runtime configuration. Entrypoint SHA-256:
`4cbb59fe3fe0a6bf879b47925a2820de7a020b632aca1442c6a4e2a0891f43d7`.
All 76 compiled-module Redis/approval/PNR/Teams tests passed in the candidate's
network-disabled, read-only container (four suites, 30.89 seconds).

Publication under `redis-enabled-crypto-10b0544-4cbb59fe3fe0` completed.
Independent registry readback confirmed OCI index digest
`2a3a349cfa98364cfa2c540d7f96a8bb1b6efc446877219bdd43bcb0fa6a4547`
and linux/amd64 child
`96038ccd34b76ac506eb9f4f99142dce3422323538989c4834a4a69a4538ed46`.

The separate [unsigned rollout request](../../Receipts/redis-crypto-compatible-enablement.parameters.json)
passed candidate/baseline/target/scope checks. It enables the Redis registration
but does not invoke reconciliation, alter storage/RBAC or execute financial
actions. Observed baseline fields are intent metadata, not a claim of server-side
compare-and-swap enforcement; refresh the live baseline before submission.
The previous confirmation preceded this replacement digest. A fresh confirmation
and parameter-bound approval are required; no rollout was executed here.
The historical handoffs below do not supersede this target.

## Post-Migration Redis Enablement Handoff

The [storage cutover checkpoint](../../deploy/helm/crypto-browser-access/README.md)
records completed migration correlation `07ee52ae-4291-44e4-9810-27dd506a1efa`
using the separately approved `e8260f1f...` recovery bundle. Independent Job
readback confirmed UID `58c49c86-ae5f-4ada-99eb-d165dc2018ca` and
`Complete=True`. The newer `537552f4...` recovery copy below remains retained;
it was not the bundle used by that migration.

A subsequent same-image rollout was observed and allowed to finish without
mutation. The stable baseline is generation/observed 734, resourceVersion
`1242362238`, unchanged deployment UID `c2705960-18cc-400a-bf96-2c920b5c08dc`,
and two desired, updated, ready and available replicas. The evidence volume now
references PVC `runbook-executor-evidence`; it is no longer `emptyDir`.
The image remains `a5b40cf...`, and no Redis disable override was present.

The next requested change is image-only deployment of the published Redis
enablement digest `73f6eec2f9e64f2692cd2579365e6efbcee2633e9ec6d25631efeffa3f4885e0`
through `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`, targeting namespace
`korenet-copilot`, deployment/container `mcp-runbook-executor`. Preserve the
live PVC, environment and RBAC; do not apply older manifests. No Redis alias
mutation or financial execution is included. Fresh exact confirmation and a
parameter-bound signed approval are still required. Current PNR readiness has
not been independently verified; execution remains subject to its fail-closed
preflight. Refresh the baseline before submission. No new request was executed.

The completed storage work records RBAC group
`d9889744-6217-4b27-8b43-4409fce7b7b2`. The separately owner-requested six-member
group created here is `90620109-b77a-47cf-ae80-280e088757b7`; it was not silently
substituted into those bindings. Group creation did not grant Kubernetes access.

## Current Export And Recovery Verified

Operator export `537552f4-505f-4492-8bb2-cd293310abc1` passed the offline
bundle verifier and independent PowerShell SHA-256 verification:
`b04c18f5992651257b98739450152db0342ce8ab6852d67804af25af2bd40757`.
Read-only inventory comparison matched deployment UID
`c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1241966598`, and
both current executor pod records. Both exports contain zero evidence files.
Quiescence is operator-attested at export, not independently established for
subsequent activity; no live pod files were rescanned.

Preserved timestamp discrepancy: the supplied event has
`2026-09-17T23:29:10.843365+00:00`, while the bundle's `timestampUtc` field is
`2026-09-18T01:29:36.405597+02:00`. Both original values are retained;
the reason for their difference is not established. Neither was corrected.

The exact filename was absent from the previously selected private Docs library.
The verified bundle was uploaded without replacing older recovery copies or
changing permissions. Authenticated readback of the
[new recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/executor-evidence-537552f4-505f-4492-8bb2-cd293310abc1.json)
returned 1573 bytes with the identical SHA-256 above. SharePoint UniqueId:
`88cdfc26-cf85-49e9-bae4-9a2626a130b0`; last modified:
`2026-09-17T23:38:54Z`.

This verifies export coverage at the metadata check and the recovery copy only.
Evidence import, shared-volume content verification, migration RBAC and storage
cutover remain outstanding. No rollout, migration or Redis reconciliation was
executed, and no execution approval was consumed.

## Enabled Redis Candidate Published

Owner-approved source enablement is committed as
`10b0544ae184e12ac91eb7e506bba0b19b818891`. Its isolated archive passes all 76
Redis/approval/PNR/Teams tests and full executor typechecking. The explicit disable
switch and all execution gates remain in place; no reconciliation was invoked.

The local candidate `korenet-review/runbook-executor:redis-enabled-ba4c8633bab7`
has image ID
`sha256:73f6eec2f9e64f2692cd2579365e6efbcee2633e9ec6d25631efeffa3f4885e0`.
It inherits the observed storage-compatible baseline
`sha256:a5b40cf15136baa477e6440245eedc7335f8d5480555f0bfa862e5e1dd87c51f`.
Only four Redis registration properties in `dist/index.js` were replaced:
default disable-switch fallback, registration status, implementation status and
description. Complete application-file comparison found no added or removed files
and no other modified files, including content, ownership, modes and symlinks.
Runtime configuration is unchanged. Entrypoint SHA-256:
`ba4c8633bab71957b85f153674f43cbd8323ba26cf7256687fc2dfdd6aa15f89`.

Compiled registration checks passed, including retained Thorium activation and
the storage module. All 76 tests also passed against this candidate's compiled
modules in a network-disabled, read-only container. No operational server startup,
live credential validation or fresh vulnerability scan was performed.

The candidate is now published under the unique registry tag
`redis-enabled-10b0544-ba4c8633-9e3b04c1a7f84976b0f17c566db2a048` in
`korenetsacr.azurecr.io/mcp/runbook-executor`. The completed Docker push and an
independent registry manifest read both returned OCI index digest
`sha256:73f6eec2f9e64f2692cd2579365e6efbcee2633e9ec6d25631efeffa3f4885e0`.
Its linux/amd64 manifest is
`sha256:a1e0d0c1436a013068fc9f643c8e2156c16110223bbbd9fd9f69ac249f5489c2`.
Publication did not deploy or invoke the candidate.

The latest executor observation at `2026-09-17T22:52:15.5692978Z` showed
generation/observed `732`, two ready replicas, the baseline above, and `emptyDir`
evidence storage. No explicit Redis disable environment entry was present.
The [storage handoff](../../deploy/helm/crypto-browser-access/README.md) confirms
that its completed image rollout replaced the pods: earlier exports now cover
historical pods, not the current ones. Current evidence preservation must be
established before another image replacement, preferably coordinated with the
planned persistent-storage cutover. No pod export, storage mutation, image push,
rollout or Redis execution was performed during those initial checks. Only image
publication has since completed. Enablement approval is recorded;
future rollout and dry-run execution still need their own fresh signed requests.

Subsequent read-only checks found the retained claim provisioned by parallel work:
`korenet-copilot/runbook-executor-evidence`, UID
`c81888c1-8396-4f36-a84d-9a4d992cefb9`, created at
`2026-09-17T22:59:58Z`, is `Bound` with 5 GiB and `ReadWriteMany`.
Independent PV readback confirmed matching claim UID, `Bound` phase and `Retain`
reclaim policy. The executor remains at generation/observed 732 with two ready
replicas and the same storage-compatible image; its `sovereign-evidence` volume
still uses `emptyDir`. Provisioning is therefore complete, but these metadata
checks do not verify imported evidence, current export coverage or storage cutover.

A continuation read confirmed the same executor image and pod UIDs, two ready
replicas and the `emptyDir` evidence volume. Named reads with `--ignore-not-found`
returned neither `executor-evidence-import` nor `executor-evidence-verify`.
The reviewed helper manifest and operator provisioning command are in the
storage handoff above. Helper provisioning, current-pod export/recovery, import
and shared-volume verification remain prerequisites; historical exports must not
be represented as covering the current pods. No new rollout approval was consumed.

### Evidence Helpers Provisioned

A later named-pod read and independent metadata verification confirmed both
helpers Running and Ready, created at `2026-09-17T23:13:07Z`:

- `executor-evidence-import`, UID `43e7dfbc-5f71-4a7c-a17c-f543c941ab55`,
  on `aks-bytescache-38197709-vmss000022`.
- `executor-evidence-verify`, UID `c4b8c97e-869a-43b2-9b8c-e7794dcf7294`,
  on `aks-newpool-56181919-vmss00006w`.

Both spec and actual image IDs match the storage-compatible `a5b40cf...` digest
above. Both mount `runbook-executor-evidence`, disable service-account token
mounting, and have `activeDeadlineSeconds: 14400`. Do not recreate them while
they exist; recheck their state before transfer or migration.

The live catalog confirms `RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001` is active
with signed approval, PNR and audit gates. Current-pod export, verified recovery
copy and imported evidence remain unverified prerequisites. Helper metadata
cannot establish shared-volume content integrity or operator quiescence.
The live Redis reconciliation registration remains disabled pending deployment
of the published enablement image. No migration or reconciliation was invoked.

## Redis Handler Enablement Approved In Source

On 2026-09-18 the owner explicitly approved enabling
`RB-API-REDIS-ALIAS-RECONCILE-001`, retaining all existing execution gates.
The source registration now defaults to enabled and reports ACTIVE/READY;
`RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE=true` still disables it.
The handler continues to default to `execute=false`. Signed approvals, exact
confirmation, tenant validation, PNR checks, canonical-source comparison,
fixed-target scope, audit routing and guarded rollback are unchanged.

All 76 Redis/approval/PNR/Teams regressions and full executor typechecking passed
after the change; editor diagnostics are clean. The unrelated NCD registration
changes in the shared checkout are excluded from this change.

This is source enablement only, not live activation or reconciliation. The
previous executor rollout and read-grant installation are complete and must not
be repeated. A compatible deployment must preserve the latest live executor
changes and current recovery evidence. After deployment, first perform a
separately confirmed `execute=false` reconciliation request to validate the real
canonical source and connection before any API alias mutation. The enablement
approval is recorded and need not be requested again.

## Redis Read Grant Installation Verified

[Workflow 35280818194](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35280818194)
completed successfully on runner `Bryan-5`. Source/confirmation validation, OIDC,
PNR-gated installation, correlated result publication, receipt retention and
authentication cleanup all report success. This supersedes the queued status below.

The downloaded workflow receipt identifies correlation
`5b4dcc6a-44cf-4832-a258-fc833d5a7403`, source
`af99df308d1cc4032a2c95269cb455548e4b3cde`, and manifest SHA-256
`909b02585140dd7d3c871d3fc979d0b427832bc08a3fed7fba0967e066f3b372`.
It reports `COMPLETED`, `workflowStatus=success`, `clusterIdentity=true` and
`serviceProxy=true`. Its source timestamp is
`2026-09-17T22:18:21.490155+00:00`; this is the receipt's timestamp, not an
independently measured completion time.
Downloaded receipt SHA-256:
`00ad9da6dbd57a541539ab8e678cc61115357187758937ff912954dbb6476584`.

Independent Kubernetes readback matched all four objects against the installer's
exact approved rules, subjects and role references. Both effective permission
checks returned `yes` for the executor service account. New objects:

- Role `default/api-redis-verification`, UID `59c1da9c-2078-4c00-b935-c108e29095b7`.
- RoleBinding `default/api-redis-verification`, UID `90c2b791-2005-4435-aef4-323360367842`.

The existing ClusterRole UID `4814d816-c051-4845-9eec-cb42b5e47664` and
ClusterRoleBinding UID `9ed0dba4-36ce-418f-b058-686837805f41` were retained.
The receipt lists only the two new namespaced objects as created. Confidence is
High for this installation and effective-read verification; it does not establish
Redis credential validity or unrelated permission boundaries.

No Redis Secret contents were read by the installer, no workload rollout occurred,
and Redis alias reconciliation was not activated or executed. The earlier image
rollout and this read-grant installation are now complete; canonical-source
authentication and Redis reconciliation remain separate governed work. The accepted
approval remains consumed and must not be reused or redispatched.

## Confirmed Redis Read Grants Dispatched

The owner confirmed `RB-API-REDIS-READ-RBAC-APPLY-001`. The executor accepted
one fresh signed request under correlation
`5b4dcc6a-44cf-4832-a258-fc833d5a7403` at `2026-09-17T22:12:08.141Z`.
Parameters bind source `af99df308d1cc4032a2c95269cb455548e4b3cde` and manifest
SHA-256 `909b02585140dd7d3c871d3fc979d0b427832bc08a3fed7fba0967e066f3b372`;
canonical parameter SHA-256 is
`a3be5d8e1a4dba7ebb672f7400cf11803fdb4bc0d9b8fe7e7127fa71f67d135b`.
The envelope was issued `22:11:23.518Z` and expires `22:16:23.518Z`.
These are the tool-reported UTC timestamps, irrespective of the chat's local date.

[Workflow 35280818194](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35280818194)
was independently found with the same correlation in its title and the same source
SHA. Last observed: job `105402072158` (`apply`) queued for `self-hosted, linux`,
no runner assigned, no steps started. The executor returned `ACCEPTED`, explicitly
`completionVerified=false`; installation and effective permission checks are still
pending. No Redis activation or workload change is part of this request.

The signed approval has been consumed. Continue observing this existing workflow;
never reuse the envelope or dispatch again merely because it is queued. Before
reporting completion, require the workflow result, correlated receipt, exact RBAC
object readback and both effective reads. If scheduling remains blocked, an
authorized runner administrator must restore eligible runner capacity; do not
change runner policy or bypass the approved execution path.

## Confirmed Compatible Executor Rollout Completed

The owner supplied the exact executor-rollout confirmation for the saved
[image-only packet](../../Receipts/redis-compatible-executor-rollout.parameters.json).
A fresh RS256 approval was bound to correlation
`d9af0f98-f541-4c1b-aeea-9309dc6896af`, parameters SHA-256
`f6c60508b3c05c8866a44d78480732824b1b3d204cbf9167a9837526e46f87e2`,
issued `2026-09-17T21:46:10.747Z`, expiring `21:51:10.747Z`.
The executor accepted it at `21:46:40.980Z` and returned Job
`executor-rollout-d9af0f98-f54` at `21:46:45.252Z`. The Job subsequently reached
`Complete`; dispatch acceptance alone was not used as completion evidence.

Independent cluster verification at `21:49:37.2173534Z` confirmed:

- Deployment UID `c2705960-18cc-400a-bf96-2c920b5c08dc`; generation/observed `730`.
- Desired, updated, ready and available replicas all `2`.
- Spec and both actual pod image IDs match the published target
	`sha256:8f05a67c516e2fa442bdfd2335015809d557bc88abde4136b44d0c4dd7b318dc`.
- Pod `mcp-runbook-executor-5f777c5fdb-lkvsh`, UID
	`9a01619e-c798-4312-b3d7-30be288f6593`: ready, zero restarts.
- Pod `mcp-runbook-executor-5f777c5fdb-tkp5s`, UID
	`25471a32-4d1c-41a1-b71d-095eead1c078`: ready, zero restarts.
- Public `/healthz` and `/readyz`: HTTP 200.

The live catalog contains one registered entry for each required runbook:
`RB-API-REDIS-READ-RBAC-APPLY-001` is ACTIVE and enabled;
`RB-API-REDIS-ALIAS-RECONCILE-001` remains disabled with pending status;
`RB-FNB-THORIUM-ACTIVATION-001` remains ACTIVE and enabled. The installer being
available does not mean its grants were installed. No Redis reconciliation was
executed and no financial operation was requested.

Evidence storage remains `emptyDir`; this rollout did not migrate or restore it.
Pre-rollout checks confirmed the prior pods' export coverage and matching recovery
hash. Retain that export and its verified recovery copy as historical evidence;
their old pod UIDs do not cover future replacement of the new pods. No fresh
quiescence, recovery export or storage cutover is implied after this rollout.
The approval above is consumed and must never be reused. This completes the
confirmed image rollout only; grant installation and Redis activation remain
separate governed operations.

## Compatible Redis Candidate Published (2026-09-17)

The compatibility blocker is resolved for the new baseline-preserving candidate,
not for the rejected plain rebuild below. Published image:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:8f05a67c516e2fa442bdfd2335015809d557bc88abde4136b44d0c4dd7b318dc
```

Tag: `redis-compatible-18ab-dcef0b3031c5`. Push output and independent registry
manifest inspection agree on the digest. The Linux amd64 child manifest is
`sha256:f2d5195935cfcf0fe7abbbd25337a86adf172f5409c33d4d42513c2d4ee6d6a5`.
This candidate inherits the exact `18ab03de...bbf771` baseline image recorded
below and adds Redis payloads from merge `fe471ccc549f4e1969e63ff56e569422895931bd`.
It is a pinned-image overlay, not a whole-runtime single-source-commit claim.

The build receipt's complete `/app` comparison covers file contents, modes,
ownership and symlink targets. No files were removed; only `dist/index.js` changed;
additions are the Redis modules, verifier, installer and declaration/manifest.
Removing the three inserted AST blocks reproduces the baseline entrypoint bytes.
All prior registration identifiers, including Thorium activation, are retained;
runtime user, command, entrypoint, environment, workdir, probes and ports are
unchanged. Entrypoint SHA-256:
`dcef0b3031c514d73fc8e4540e433f2b5525d26d488d4152e8778764ace1795b`.

All 76 Redis/approval/PNR/Teams tests passed against the candidate's compiled
modules inside a network-disabled, read-only container, with explicit command
exit-code verification. An actual verifier process rejected synthetic localhost
input with sanitized output; entrypoint hash and retained activation checks passed.
The source map remains inherited; a full operational-server startup and fresh
vulnerability scan were not performed. These tests do not prove live vault access
or Redis authentication.

At `2026-09-17T21:37:54.7335963Z`, authenticated cluster reads succeeded: executor
UID `c2705960-18cc-400a-bf96-2c920b5c08dc`, generation/observed `728`, ready/desired
`2/2`, unchanged baseline image. Current pod UIDs
`05e8dcb9-7d5b-4379-a95d-cf69ea383b3b` and
`c7eb7bf2-5e39-4b2e-a40b-a2413ee36877` occur in the verified export. The export
utility independently verified bundle hash
`f08e384fb0ce9b8891aa3594282d7da5928fabba219ba52eefb19382bebee19c`
at `21:38:23.681316Z`. The [recovery handoff](../../deploy/helm/crypto-browser-access/README.md)
records an authenticated hash-matching SharePoint recovery copy and the owner's
continued-quiescence confirmation. No new live evidence scan was performed.
Storage remains `emptyDir`; this image rollout does not migrate or restore it.

The [unsigned rollout parameters](../../Receipts/redis-compatible-executor-rollout.parameters.json)
propose an executor-image-only update. Intent metadata records the baseline and
export; it does not itself enforce those preconditions. Refresh them before signing.
No rollout, grant installation or Redis activation has occurred. Execution requires
a fresh parameter-bound approval and
`CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`.
Do not reuse an earlier envelope or run the underlying rollout script directly.

## Redis Rebuild Rejected For Promotion (2026-09-17)

Do not deploy local candidate
`sha256:89a93a19d8d5ce3be332ffd9a8133ad323855ba2fb7327b6a860109c9a2e69d7`.
During the requested deployment checks, offline inspection found its compiled
entrypoint lacks `RB-FNB-THORIUM-ACTIVATION-001`. Independent inspection of the
cached, previously observed live baseline
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:18ab03de2c061e3fd224e946848e65291f0a9eaf298b3fa2138a2cc332bbf771`
confirmed both that registration and `dist/fnbThoriumActivation.js` are present.
Both inspections used network-disabled, read-only containers without starting
the operational server or executing any runbook. This is a specific compatibility
rejection, not a complete behavioral comparison.

The fresh Kubernetes baseline request returned `Unauthorized`; current deployment
identity, image, readiness and evidence storage could not be verified. The
[parallel executor handoff](../../deploy/helm/crypto-browser-access/README.md)
also records preserved activation changes and ephemeral evidence at its last
successful observation. Treat those as historical evidence, not a replacement for
a current authenticated baseline. No authentication bypass or direct pod exec was
attempted. Azure authentication troubleshooting guidance was consulted.

Before rollout, restore authorized cluster access, refresh the baseline and current
evidence-preservation attestations, and prepare a compatible Redis candidate that
preserves the runtime's existing activation and other reviewed changes. The
parallel crypto/storage candidates are not automatically approved Redis targets.
Verify retained capabilities and application-file differences before publication,
then request a fresh image-bound signed rollout approval. No image was pushed or
deployed, no grant applied, and no Redis reconciliation executed in this attempt.

## Merged Redis Executor Candidate Built (2026-09-17)

[PR #7390](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7390) was merged
outside this session as `fe471ccc549f4e1969e63ff56e569422895931bd`. Its final head
was `16af255ac25db5b83fb7134d9a848996ac76f94d`. Comparison with published candidate
`0f8394bf738fdb012a1f380a1de2475ce74829cc` found no changes in the Redis planner,
handler, verifier, installer, dedicated workflow, grant manifest or their tests.
This comparison does not claim the entire executor entrypoint was unchanged.

[Runbook Executor CI 35272658356](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35272658356)
completed successfully for the merge. Its verify job `105375543922` reports
dependency installation, typecheck, tests, handler-packaging checks and build
successful. It does not publish a container image. Other merge workflows were
still queued when inspected; this is not an all-CI-passed claim.

A targeted archive of the exact merge was staged using the repository build-context
helper. Archive SHA-256: `118c3a1a047616b838ab74131fbd548f9ceabbdfde04b050d61a5d4aafbc9389`.
The COPY-input validator reported `missing_copy_sources=0`. The complete Linux
amd64 executor Docker build then succeeded, with `SOURCE_SHA` set to the merge.

- Local tag: `korenet-review/runbook-executor:redis-fe471ccc549f`.
- Local image ID: `sha256:89a93a19d8d5ce3be332ffd9a8133ad323855ba2fb7327b6a860109c9a2e69d7`.
- Runtime user: `mcpuser`; command: `node dist/index.js`.
- Offline smoke: networking disabled, read-only filesystem, dropped capabilities,
  no-new-privileges. Redis handler import and dispatch references passed; packaged
  verifier rejected synthetic localhost input with fixed, sanitized failure output.
- Installer SHA-256: `92b5d519f35aad31823cb22119b921392f897381184a8e61bcdb251a01ed5089`.
- Contract SHA-256: `c18aa2dc65566a5c583a6c8eb67a039514eb6ec68678d39c1ab783258a7f6fdd`.
- RBAC manifest SHA-256: `909b02585140dd7d3c871d3fc979d0b427832bc08a3fed7fba0967e066f3b372`.

The three payload hashes were independently compared with the merge's Git blobs
and matched. The local image ID is not a registry manifest digest. No registry
push, full operational-server startup, live Redis authentication, vulnerability
scan, grant installation, runbook activation or rollout occurred in this step.
Mutable base/dependency resolution in the existing Dockerfile remains a build
reproducibility limitation. Before promotion, verify current live-executor feature
compatibility and evidence preservation, publish and attest the immutable registry
digest, then obtain fresh signed rollout approval. Grant installation and alias
reconciliation remain separate confirmed operations; do not reuse old envelopes.

## Dedicated Redis Read Grant Installer

The approved read scope now has a dedicated installation path:
`RB-API-REDIS-READ-RBAC-APPLY-001`, implemented by
[the installer](../../Scripts/rb_api_redis_read_rbac_apply_001.py),
[the OIDC workflow](../../.github/workflows/api-redis-read-rbac-apply.yml), and
[the runbook contract](../../config/runbooks/RB-API-REDIS-READ-RBAC-APPLY-001.yaml).
Do not use the broad executor bootstrap solely to install the Redis grants.

The installer validates the immutable source, reviewed manifest checksum, exact
four-object content, fixed subject and intent. It reads existing named objects,
refuses conflicts, performs a server dry-run, and creates only missing objects
after repeated PNR checks. It verifies object readback and the two exact effective
read permissions. Partial failures retain created objects and report failure;
there is no automatic deletion, overwrite or workload change. Existing permissions
from other roles are not reduced or asserted absent by these checks.

The executor dispatch branch uses the existing signed approval, confirmation,
tenant/persistence, PNR and audit path. `execute=false` validates local source only;
it is not a server dry-run or live authorization check. `execute=true` dispatches
the dedicated current-main workflow, returning `ACCEPTED` with
`completionVerified=false`. Only the workflow's successful receipt and verification
establish installation. The workflow publishes Service Bus and Teams results and
retains a receipt; neither operation enables the Redis alias-reconciliation handler.

Twenty-one offline tests pass, including exact object scope, source/checksum and
intent rejection, conflicting objects, partial creation, closed PNR, denied or
malformed authorization reviews, no-op existing grants, dispatch result semantics,
workflow restrictions and packaging. Full executor typechecking passes. No live
installation, workflow dispatch, secret read, image rollout or activation was
performed. The new source/workflow must be published together, and the executor
must contain this dispatcher, before requesting a fresh source-bound execution:
`CONFIRM RUNBOOK EXECUTION: RB-API-REDIS-READ-RBAC-APPLY-001`.
The owner's approval of both grant scopes remains recorded below and need not
be repeated; it is separate from this execution confirmation.

## Redis Read Grant Scope Approved

On 2026-09-15, the owner replied `APPROVE IT FOR BOTH` to the explicit review
request for the two grants below. Permission-scope review is complete, including
GET access to all paths on the named Service and port, not only `/health`.
Do not request this same scope approval again. This records the chat approval;
it is not a signed execution envelope or evidence that installation occurred.
The approval does not include unrelated bootstrap effects, credential rotation,
or automatic activation/execution of the Redis reconciliation runbook.

[rbac-api-redis-verification.yaml](../../deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml)
adds only the two missing reads for
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa`:

- A Role in `default`: `get` on `services/proxy`, resource name
	`korenet-api:8080`, matching the handler's port-qualified proxy request.
- A ClusterRole: `get` on `namespaces`, resource name `kube-system`, to verify
	cluster identity. Namespace objects are cluster-scoped, so a namespaced Role
	cannot supply this permission.

These grants contain no wildcard, Secret access, writes, pod execution or broad
namespace listing. Kubernetes RBAC cannot restrict a Service proxy grant to the
`/health` suffix: this grants GET access to other paths on that same named Service
and port. The owner approved this residual scope; the handler itself uses
only the fixed health path. The grant does not constrain permissions the service
account already holds from other roles.

The [bootstrap workflow](../../.github/workflows/runbook-executor-bootstrap-rollout.yml)
names this manifest in a separate installation step behind boolean input
`installReviewedRedisReadGrants`, default `false`. The step follows the existing
bootstrap confirmation and PNR checks, performs server dry-run before apply, and
checks both exact authorizations afterwards. It does not activate the Redis
runbook. Existing bootstrap runs therefore do not silently install this grant.
This is wiring for an already-approved bootstrap operation, not a recommendation
to run the broad bootstrap solely for Redis: that workflow also modifies executor
configuration, evidence mounts and other RBAC. A Redis-only operational change
must use an approved scope that excludes those unrelated effects.

Two offline [RBAC contract tests](../../tests/runbooks/test_api_redis_verification_rbac.py)
pass, verifying exact roles, subject bindings, false-default opt-in, confirmation
and PNR ordering, and post-apply checks. Live read-only authorization reviews at
`2026-09-15T14:13:53.6953875Z` and `2026-09-15T14:13:55.2183882Z` returned `no`
for `get namespace/kube-system` and `get service/korenet-api:8080 --subresource=proxy`
respectively. These are the current prerequisite gaps, not proof that a future
grant will work without server-side validation. No manifest was applied, no
workflow dispatched, and no runbook activation or production deployment occurred.

## Redis Handler Candidate And Deployment Blockers

The [handler](../../Tools/runbook-executor/src/apiRedisAliasRunbook.ts) now wires
canonical source comparison, actual .NET connection verification, guarded alias
patching and rollback. The fixed vault value must byte-match
`default/korenet-secrets/REDIS_CONNECTION_STRING`; mismatch refuses the repair,
without rewriting either Secret. Source version and projection identity/version
are rechecked before mutation and after rollout. Cluster/deployment identity and
spec guards are retained, and every owned API pod, the internal Service and public
aggregate health must report Redis healthy. The direct TLS/PING check runs from
the executor network context; the post-change pod probes separately verify API
connectivity. This is not proof of identical networking between those contexts.

The [verifier](../../Tools/runbook-executor/runtime/RedisVerifier/Program.cs) uses
StackExchange.Redis's parser, a fixed `korenet-redis.redis.cache.windows.net:6380`
endpoint, TLS 1.2/1.3 with default certificate validation, bounded input and waits,
stdin-only credentials and sanitized output. It rejects unsupported endpoints,
missing passwords, disabled TLS and mismatched TLS hostnames. It does not rotate
keys or perform Redis writes.

Source registration is disabled by default under
`RUNBOOK_DISABLE_API_REDIS_ALIAS_RECONCILE`, with pending catalog status. Existing
signed approval, tenant, persistence, audit/Teams and PNR checks remain in the
entrypoint; the handler repeats non-disabled PNR checks before mutation/rollback.
Do not activate this registration merely because local tests pass.

Verification: 76 tests passed across Redis, approval-envelope, PNR and Teams
suites; 10 isolated .NET parser/redaction tests passed. Full executor typechecking
passed after registration. The actual Docker verifier build stage restored and
published successfully from a minimal temporary context. A Linux self-contained
verifier started in `node:20-bookworm-slim` with networking disabled, read-only
filesystem, dropped capabilities and non-root UID; its exact argument-rejection
exit code was 2. No real credential or Redis network test was performed.

Live authorization reviews for
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa` returned `yes` for
the named canonical Secret read, named API deployment patch, pod/ReplicaSet list,
and pod proxy read. They returned `no` for Service proxy read in `default` and
`get namespace/kube-system`. These are authorization-review observations, not
successful resource operations. A reviewed least-privilege grant for the fixed
Service health proxy and fixed cluster-identity namespace is required before the
handler can work; no grants were applied. Key Vault data-plane permission remains
unverified. Executor baseline observed generation/observed `713`, ready replicas
`2`, image `35eb21ac3f3ad98311c1991d8646e3490b6d3b823df7858abfab5f1b71e57e1e`.

An isolated archive check of candidate `f31be9f585` exposed an uncommitted DNS
helper dependency in the earlier planner. The follow-up removes that import and
reuses the committed approval module's deterministic JSON hash, with explicit
JSON-only validation. Full typechecking and the 76 tests passed against that
isolated archive plus only this dependency correction, not unrelated shared edits.

Only the verifier stage, not a complete executor release image, was built in this
step. Shared entrypoint/Dockerfile changes from other workstreams are excluded
from the Redis source change. Deployment still requires reviewed permissions and
activation, an isolated complete candidate build and registry digest, current
executor evidence-preservation checks, and a fresh confirmed signed rollout.
The Redis repair itself then requires its own separately approved dry-run/live
parameters. No existing approval was reused and no production mutation occurred.

## Redis Alias Planner Implemented

[apiRedisAliasPlan.ts](../../Tools/runbook-executor/src/apiRedisAliasPlan.ts) now
prepares the fixed `akskoreneet/default/korenet-korenet-api` alias change offline.
It accepts only snapshot identity/version/hash/image inputs and rejects execution
or arbitrary-target parameters. All three configuration keys must already exist
as known Secret references; literal values and unknown sources are rejected.
Canonical output uses `korenet-secrets/REDIS_CONNECTION_STRING`, with required
references, and removes normalized case/colon variants. Other entries, including
`REDIS_PASSWORD`, are preserved. Already-canonical inputs produce no patch.

The JSON patch tests deployment UID, resourceVersion and complete spec before
replacing only the API container's environment array. Rollback preparation checks
cluster/deployment identity and the exact proposed spec, refuses concurrent changes,
and uses the fresh resourceVersion. Saved rollback state is independent of caller
mutations. Patch documents contain deployment configuration and must not be logged;
only the sanitized summary is suitable for audit output.

Eighteen offline tests passed in
[apiRedisAliasPlan.test.ts](../../Tools/runbook-executor/src/apiRedisAliasPlan.test.ts),
covering preservation, no-op, guarded rollback, stale snapshots, unsafe sources,
unstable deployments and execution rejection. A narrow strict TypeScript check
passed and editor diagnostics were clean. No network or credential calls exist in
the planner. It now reuses committed approval JSON hashing with JSON-only validation.

This is not a registered runbook or an executable handler. Its summary explicitly
reports `PREPARED_NOT_EXECUTABLE`, `sourceVerified=false`, `approvalVerified=false`
and `preflightVerified=false`. No live snapshot was passed to it, no patch applied,
and no image built or deployed. Approved live source validation, handler integration,
audit/health verification and signed execution remain prerequisites below.

## Redis Reconciliation Handoff (2026-09-15)

Status: PREPARATION ONLY; repository-canonical target selected following the owner's
instruction to use the authoritative source; live projection/authentication remains
unverified. No execution packet or approval minted.

Selected source: vault `koreconfigsa`, secret `Redis-ConnectionString`, as explicitly
fetched by the [canonical managed-service sync](../../Scripts/sync_korenet_managed_service_secrets.sh).
Selected API binding: Kubernetes namespace `default`, Secret `korenet-secrets`, key
`REDIS_CONNECTION_STRING`, matching all three fixed aliases in the
[API deployment template](../../Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml).
The Kubernetes Secret named `koreconfigsa` is not the vault itself and is not the
selected binding. No fallback to a competing live alias is authorized by this
selection. Repository intent establishes the target, not current value equivalence
or proof of successful provisioning. This selection supersedes the earlier request
for the owner to choose between aliases; do not repeat that question.

Read-only baseline at `06:11:43.5122416Z`: context `akskoreneet`, namespace
`default`, deployment `korenet-korenet-api`, UID
`865d11e1-2c4b-49db-a4f9-68f4edd46236`, generation `497`, resourceVersion
`1226935737`. Image remains the `2e1bc155...` digest recorded below. All five
Redis references remain as previously recorded. This baseline must be refreshed
before any approved change; it is not a concurrency lock.

The existing [fixed-workload repair adapter](../../Tools/runbook-executor/src/clusterWorkloadRepairRunbook.ts)
does not allow this deployment and restricts environment repairs to two Service
Bus aliases on its South Africa API target. Do not repurpose it or the
PostgreSQL-only synchronization runbook for Redis. No Redis-specific registration
was found in the inspected current executor entrypoint.

Required verification before proposing a mutation:

1. Verify the selected vault-to-Kubernetes projection against approved provisioning
	evidence. The source and target are selected above; healthy checks alone do not
	prove that the live target contains the selected source's current value.
2. Through an approved workload-identity diagnostic, verify that the selected
	connection string has the intended Azure Redis endpoint, TLS configuration and
	authentication from the workload network. Return only sanitized validation
	outcomes; never credential values. Do not substitute a PING using a separately
	fetched password as proof that the connection string is valid.
3. Prepare and review a dedicated fixed-target executor handler. Preserve existing
	approval, PNR, kill-switch, tenant and audit controls; registration or permission
	changes require their own review. No new execution authority is implied here.

Once those prerequisites are met, the proposed change is limited to normalizing
the connection-string environment entries to exactly `REDIS_CONNECTION_STRING`,
`ConnectionStrings__Redis` and `Redis__ConnectionString`, all referencing the one
verified source. Remove the case-colliding `CONNECTIONSTRINGS__REDIS` entry.
Preserve `REDIS_PASSWORD`, every unrelated environment entry, image, replicas,
service account and networking configuration. Do not rotate or rewrite Secrets.

Execution must test the refreshed deployment UID/resourceVersion and old alias
references before patching. Retain the original alias references for guarded
rollback, and refuse to overwrite concurrent template changes. Verify rollout
health and the Redis entry on every backing API pod, plus internal Service and
public aggregate health. A failed check requires guarded rollback and verification
of restored health; record failure rather than weakening the checks. A fresh,
parameter-bound approval and exact confirmation are required for execution.

## Redis Recovery Verified (2026-09-15)

On the owner's request to repair Redis, fresh read-only checks showed the earlier
failure was no longer present. Correlation:
`3c92cab0-97a0-4303-8825-d8d7f7664c72`. At `04:20:25.7654821Z`, deployment
`akskoreneet/default/korenet-korenet-api` retained UID
`865d11e1-2c4b-49db-a4f9-68f4edd46236`, now generation `497`, with image
`sha256:2e1bc15535fa891419c386066ef7d98dcadd88efaf788444d67c665d08b310b0`.
This image change was not performed by this investigation.

- Public `/health/ready`: HTTP 200, plain `Healthy` at `04:21:00.5310872Z`.
- Public `/health`: HTTP 200 at `04:21:30.9198861Z`; overall, `korenet`,
	`npgsql` and `redis` entries all `Healthy`. Redis duration: `00:00:00.0355396`.
- Independent Kubernetes Service proxy `default/korenet-api:8080/health/ready`:
	plain `Healthy`.
- Pod proxy aggregate health for `korenet-korenet-api-69c5f87568-bcg5d`, UID
	`cf7418b5-a6b9-4fac-b33f-b18890aa14aa`, at `04:22:14.0058769Z`: overall and
	Redis `Healthy`, Redis duration `00:00:00.0468165`.
- Pod proxy aggregate health for `korenet-korenet-api-69c5f87568-gdznc`, UID
	`f8ce6a70-659a-4b75-8d8a-0e2b5c807cec`, at `04:22:15.4560926Z`: overall and
	Redis `Healthy`, Redis duration `00:00:00.0351294`.

Both pods report the same new image above. Confidence is High for these returned
health observations, not for continuous availability or root-cause attribution.
No credential values or raw health descriptions were displayed. No repair,
rotation, restart or rollout was performed: the current evidence did not justify
one. The earlier Redis outage is not reproduced by these checks.

The case-conflicting Redis environment references remain unchanged from the
ownership investigation below. Healthy checks do not establish which binding is
authoritative, prove that referenced values agree, or remove this drift risk.
The live runbook catalog search found a PostgreSQL-only Secret sync, not a
Redis-specific sync; the PostgreSQL runbook must not be repurposed for Redis.
Recovery cause and durable binding reconciliation remain unresolved.

## Executed Connectivity Diagnostic

### Managed Redis Verification Hardening

The managed-service sync now requires Python and its Redis package before fetching
vault values. The embedded check no longer succeeds when the package is missing:
it requires a successful PING with certificate and hostname verification enabled,
ten-second connect/read socket timeouts, and client cleanup. These are individual
socket deadlines, not a guaranteed overall operation deadline. Failure messages
exclude raw exceptions and no longer recommend rotating credentials without an
authentication diagnosis. The verifier password is passed through a process-local
environment variable, removed by the verifier, rather than its command arguments.
This does not eliminate all credential exposure surfaces in the broader sync tool.

An offline regression also reproduced values appearing in `DRY_RUN=1` output.
Dry runs now list key names only. Twenty-two focused tests passed, including fake
Redis success/failure/dependency cases, shell dependency/verification failures that
stop before cluster access, dry-run redaction, and the existing merge matrix.
All external calls were mocked; no production sync or secret retrieval occurred.

The check validates the separately fetched password against `REDIS_HOST` and
`REDIS_PORT`. It does not parse or validate `Redis-ConnectionString`, prove that
the two vault values agree, identify live provisioning ownership, or establish
that the API can authenticate from its own network context. Those remain release
limitations; these local repairs are not evidence that the outage is resolved.

### Redis Sync Helper Ordering Repair

Repository tracing found [sync-redis-secrets-from-kv.sh](../../Scripts/deploy/sync-redis-secrets-from-kv.sh).
It defaults to vault `koreconfigsa`, selects the first nonempty result from several
candidate secret names, and passes three replacement keys to
[merge-korenet-secret.sh](../../Scripts/deploy/merge-korenet-secret.sh). It does
not establish which candidate was used in production or synchronize the live
`ConnectionStrings__Redis` Secret key. Neither script was run against production.

The broader [managed-service sync](../../Scripts/sync_korenet_managed_service_secrets.sh)
explicitly fetches `Redis-ConnectionString` and `redis-password` from the configured
vault (default `koreconfigsa`) and also uses this merge helper. This identifies a
repository-intended source, not evidence that it currently provisions the API's
Secrets. At the ordering-repair checkpoint, its Redis check could be skipped when
Python/the Redis library was absent and used `ssl_cert_reqs=None`. The subsequent
verification hardening above repairs those paths; the script has not been executed
against production as part of either repair.

The merge helper had a reproducible ordering defect: it staged replacements and
then exported existing Secret data into the same directory, overwriting those
replacements with old values. Four offline regressions reproduced this failure
using synthetic data and a fully mocked `kubectl`. The helper now stages overrides
separately, imports existing data, and overlays explicit replacements last.

Thirteen focused tests in [test_secrets_connections_repair.py](../../tests/test_secrets_connections_repair.py)
pass: the existing source check plus a twelve-case matrix covering literal/file
replacement, replication, existing/absent Secrets and failed exports. Unrelated
keys are preserved; a failed export does not reach apply. This does not establish
behavior for every Kubernetes error or resolve the canonical Redis source. The
production outage has not been attributed to this script. No credential retrieval,
secret synchronization, rotation or deployment was performed by these tests.

### Redis Ownership Follow-up (2026-09-14)

Read-only inspection at `2026-09-14T17:32:37.9048958Z`, correlation
`b8efb4bf-ed7d-4531-9150-dfa8c2792db9`, reconfirmed deployment
`akskoreneet/default/korenet-korenet-api`, UID
`865d11e1-2c4b-49db-a4f9-68f4edd46236`, generation/observed generation `494`,
still using image digest `90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
The case-conflicting references from the
[release investigation](../../Receipts/global-orchestration-api-b2ef8d24-release-preparation.md)
remain present: `ConnectionStrings__Redis` references
`koreconfigsa/REDIS_CONNECTION_STRING`, while `CONNECTIONSTRINGS__REDIS`
references `korenet-secrets/ConnectionStrings__Redis`. Neither entry is a
literal environment value. Secret values were not read or compared.

Deployment labels/annotations identify Helm release `korenet` in `default`.
Managed fields also record `kubectl` Apply, `kubectl-set` Update and
`kubectl-patch` Update ownership for Redis entries. The uppercase alias appears
under `kubectl-set`, with entry timestamp `2026-09-07T07:16:52Z`. Managed-field
timestamps describe manager entries, not a complete per-field change history
or attribution to a human, script or runbook. The current API rollout adapter
contains no explicit Redis binding logic. These observations do not establish
Helm as the authoritative source of the running credentials.

The deployment declares no CSI volumes. At `2026-09-14T17:33:12.2874744Z`, a
Redis-key-filtered inspection of all SecretProviderClass `secretObjects` in
`default` returned no mappings for either `koreconfigsa` or `korenet-secrets`.
API-resource discovery for `external-secrets.io` returned no resources. This
does not exclude manual provisioning, other controllers or other namespaces;
it does not prove the Secrets or keys are missing.

Confidence is High for these returned metadata observations, not for credential
validity or failure attribution. The independent earlier deployment-reference
snapshot agrees with the conflicting aliases. Canonical source, effective
endpoint and authentication remain undetermined. Before preparing a binding
change, obtain the owning provisioning configuration or an operator-attested
canonical Kubernetes Secret/key and its approved projection provenance. Do not
paste credential values. No Secret reads, workload changes, probe weakening or
runbook retries were performed in this follow-up.

### Redis Alias Render Guard

The API chart previously emitted user-supplied `env` entries before appending
three fixed Redis aliases. This allowed a second alias, including a case variant
such as `CONNECTIONSTRINGS__REDIS`, to collide with .NET's normalized configuration
keys. The template now rejects custom entries that normalize to
`redis_connection_string`, `connectionstrings:redis` or `redis:connectionstring`.
Default rendering still binds each of the three managed aliases once to
`korenet-secrets/REDIS_CONNECTION_STRING`. Nine tests in
[test_approvals_env_uniqueness.py](../../tests/test_approvals_env_uniqueness.py)
passed, including real Helm renders, alternate-case and colon-form rejection,
and default binding checks. The values comment now describes the actual template
reference rather than claiming a different Kubernetes Secret or vault provenance.

This is a source-only prevention fix. It does not remove existing live environment
entries, compare their secret values, prove the canonical Redis credential source,
or resolve the observed Redis health failure. Production reconciliation still
requires verified ownership/projection metadata and an approved scoped rollout.

The owner-confirmed diagnostic ran once under correlation
`65986abb-d86e-4475-9647-e16a0e521679`. The detailed audit record was recovered by
non-destructive peeks from `korenet-sbus-alias.servicebus.windows.net`, topic
`korenet-infrastructure-errors`, subscription `error-archiver`, sequence `197454`,
enqueued `2026-09-14T16:47:21.078Z`. It reports:

```json
{
	"timestampUtc": "2026-09-14T16:47:15.922Z",
	"dns": "RESOLVED",
	"tcpConnected": true,
	"httpStatus": null,
	"errorCode": "DEADLINE_EXCEEDED",
	"redirectsFollowed": false,
	"responseBodyRead": false
}
```

The five-second deadline occurred before HTTP response headers, after DNS and TCP
completed. Confidence is High for this invocation's recorded stages. This does
not prove that the earlier rollout failed at exactly the same stage, nor that a
network intermediary delivered the request to the intended application. It does
not support changing DNS to fix this invocation. No repeat diagnostic or rollout
was attempted during reconciliation.

Independent read-only Kubernetes proxy checks reproduced a path-dependent stall
on both backing API pods (`58df7c49c6-zk6jq` and `58df7c49c6-cdm86`):
`/health/live` and `/health/startup` returned plain `Healthy`; `/health` and
`/api/health` returned no bytes before their eight-second request timeouts.
Service-proxy checks also timed out at 25 seconds on those two routes. Trailing
slashes did not change that result; `/health/ready` timed out and
`/health/omniversal` returned `Healthy`. These are transport observations, not
healthy dependency verdicts. Proxy requests have a different network path and
potentially different headers from the executor request.

Three isolated [health response writer tests](../../KoreNet.API.Tests/HealthResponseWriterTests.cs)
passed, including empty and unhealthy reports and real loopback Kestrel HTTP
headers. This disproves an unconditional JSON-writer stall in the tested local
environment, not a production-specific interaction. No production response
writer or health predicate was changed.

Bounded API log inspection found no retained match for the diagnostic correlation.
It did identify repeated `redis` health checks reporting `Unhealthy`. Separately,
`System.FormatException` stacks identify
`Azure.Messaging.ServiceBus.ServiceBusConnectionStringProperties.Parse` from
`KoreOrchestrator.Module.Services.Implementations.FabricIntegrationBase` construction.
Raw connection strings and request payloads were not displayed. These are distinct
dependency/configuration findings; neither has been proved to cause the HTTP-header
stall. Full application-path tracing and authorized configuration validation remain
necessary. Do not replace dependency health with liveness, extend the timeout merely
to claim success, or retry the candidate before the failed path is understood.

## Confirmed Attempt Rolled Back

The subsequent confirmed candidate `8a7b5d8cd5557bbe252b19d230ba31b5e088df98bf919cc72963984585993cd0` did not remain deployed. Read-only inspection on 2026-09-14 found deployment generation 494 observed at 494, with two desired, Ready and available replicas serving rollback digest `90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`. Both running pods attest that rollback image and show zero restarts.

Kubernetes events record candidate ReplicaSet `696d7b4f5b` scaling up at 13:47:13 UTC and replacing the final old replica at 13:51:38. Rollback ReplicaSet `58df7c49c6` began scaling up at 13:51:50; the candidate scaled to zero at 13:57:23. Executor logs identify correlation `6f1bd060-41d3-42d6-9d23-b5a9df6efe49`, beginning at 13:47:10 and reporting failure at 13:57:25. Public `/health`, `/api/health` and `/openapi.json` returned HTTP 200 after rollback; the schema parsed as OpenAPI 3.1.0. These are point-in-time observations, not proof of uninterrupted availability during the attempt.

The generic executor message said `failed (exit 0)`. In [defaultKoreNetApiRolloutRunbook.ts](../../Tools/runbook-executor/src/defaultKoreNetApiRolloutRunbook.ts), nullish exit-code selection could preserve the successful rollout command's zero even when later verification failed. The source now selects a nonzero command result or defaults to 1, and records safe per-stage verification outcomes. Six mocked regressions pass, including service-health, public-health and binding failures with successful rollback. Approval, target selection, verification conditions and rollback actions are unchanged. This reporting fix is not yet deployed to the executor.

The generic log initially did not identify the failed verification check. A subsequent authenticated, non-destructive Service Bus search recovered the detailed event from namespace `korenet-sbus-alias.servicebus.windows.net`, topic `korenet-infrastructure-errors`, subscription `error-archiver`: sequence `197426`, enqueued `2026-09-14T13:57:24.511Z`, correlation `6f1bd060-41d3-42d6-9d23-b5a9df6efe49`. The search used sequence-number peeks, not receive/complete operations; it inspected nine messages after a bounded seek.

The event confirms `liveImage` equals the candidate, `bindingsVerified=true`, `rollbackSet=COMPLETED`, and `rollbackRollout=COMPLETED`. Its ordered stderr fields are empty for rollout and deployment read, then contain `TypeError: fetch failed` for the internal service-health check, followed by an empty public-health error field. Compared with the adapter's fixed diagnostic order, this identifies the failed check as `http://korenet-api.default.svc.cluster.local:8080/health`, not image or binding verification. Confidence is high for the failed stage; the underlying DNS/socket/TLS cause was discarded by `String(error)` and cannot be reconstructed from this event.

Read-only configuration checks found the Service port and targetPort both 8080, executor DNS policy `ClusterFirst`, no NetworkPolicies in `korenet-copilot`, and no default-namespace NetworkPolicy selecting the API pods. These findings do not exclude transient networking, DNS, redirects or other cluster networking controls. They do not justify weakening the health check. The adapter now reports bounded, allowlisted nested transport codes while excluding raw error messages and URLs. Ten mocked tests cover network failures, sensitive error-text redaction, failed verification and rollback; executor typechecking passes. These diagnostics changes are source-only, not deployed.

The latest attempt was absent from the bounded approval-history response, which returned older records; the recovered failure event establishes the execution independently. No repeat execution was attempted during this investigation, and the previous candidate approval was not repurposed for an executor deployment. Before retrying, verify the internal Service path from the executor's actual network context through an approved diagnostic path; desktop public-health checks alone are insufficient.

## Bounded Diagnostic Implementation

[apiConnectivityDiagnostic.ts](../../Tools/runbook-executor/src/apiConnectivityDiagnostic.ts) implements a fixed-target read-only diagnostic for `http://korenet-api.default.svc.cluster.local:8080/health`. It accepts only a UUID correlation ID, sends one credential-free GET, creates a fresh connection, limits response headers to 8 KiB, follows no redirects, and destroys the request after five seconds or when response headers arrive. It does not read or return the response body, DNS addresses, headers, redirect destinations or raw exception messages. Output records correlated timestamps, DNS lookup status, TCP connection status, HTTP status and allowlisted transport error codes.

`PASS` means a 2xx response header was received during this diagnostic, not that business dependencies are healthy. `NOT_OBSERVED` DNS is distinct from a DNS failure. Request destruction bounds the HTTP operation; operating-system DNS resolution already in progress may finish later, but cannot change the returned result. This uses Node's HTTP client to expose socket stages, whereas the rollout uses `fetch`; a diagnostic result must not be treated as proof that both transports behave identically.

The owner requested registration and deployment. Source registration now exposes `RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001` through the existing `runbooks_execute` approval path, not a separate unauthenticated tool. It requires the configured executor tenant, exact execution intent, signed approval, confirmation, PNR and pre-dispatch persistence. Extra parameters, arbitrary targets and tenant mismatches are rejected. Its outcome is published at HIGH severity through the existing Service Bus and Teams publisher, including failed probes. Neither success nor failure changes workloads or submits financial operations.

Parameters for a future approved invocation are:

```json
{
	"tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
	"executionIntentObject": {
		"runbookId": "RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001",
		"requestedAction": "DIAGNOSE_INTERNAL_API_CONNECTIVITY",
		"verificationOnly": true
	}
}
```

Seventy-one tests across diagnostic, rollout, approval-envelope, PNR and Teams suites pass, and executor typechecking passes. This is source registration only: the live executor has not been updated and the diagnostic has not run in production. Existing verification runbooks do not substitute for this test: the dry verifier returns mocked success, while the production verifier includes broader write operations.

Deployment remains blocked on evidence preservation. The last read-only inspection found two Ready executor pods with `sovereign-evidence` on `emptyDir`, and neither retained export covers their UIDs. Follow the [operator export procedure](../runbooks/executor-evidence-export.md) to establish quiescence, current-pod coverage and an independently verified protected durable recovery copy, with a reviewed restoration plan or completed persistent-storage migration. Only then prepare a fresh signed executor rollout approval. The prior main-API rollout confirmation does not authorize replacing the executor. Do not restart it merely to gain diagnostic capability.

## Rebuild Registration Repair

The [committed rebuild review](COMMITTED_API_REBUILD_REVIEW.json) records a successful clean Linux image build from commit `d7051a48d08f89e6e28ca34f044767a835ebd40c`, with no source overlays. Local image ID: `sha256:8a7b5d8cd5557bbe252b19d230ba31b5e088df98bf919cc72963984585993cd0`. The build stages reported zero warnings and errors after aligning `Microsoft.AspNetCore.OpenApi` to 10.0.11 in the shared package override. Packaged dependency inspection verified that version; packaged branding bytes match committed source. Focused validation passed 45 assurance/prevention tests and 12 middleware tests.

The exact-image offline scan reports no high/critical or .NET-package findings, but retains 17 medium and 5 low OS findings, without scanner-listed fixed versions. The scan uses the recorded cached database, not proof of the absence of newer disclosures. The standard runtime is not the separate chiseled candidate. At the time of this build review the image was local only; the later confirmed rollout and rollback are recorded above. Certification was not established. A verified executor-to-Service diagnostic is still needed before retrying.

Post-commit inspection found that the earlier deployed image included a temporary startup-registration overlay, but commit `0d870956a077` contained only the middleware class, not its registration in the normal API startup. The earlier Source Repair paragraph described the isolated image behavior; it did not establish that the shared source registration had been saved. A normal rebuild from that commit could therefore lose the live endpoint fix.

The registration is now persisted immediately after `builder.Build()` in [Program.cs](../../KoreNet.API/Program.cs). A regression in [test_omega_certification.py](../../tests/test_omega_certification.py) requires one registration before all other request handlers. Validation: 40 assurance tests and 12 middleware tests passed; API compilation with existing restored references succeeded with zero warnings and errors. This verifies the source correction, not a new production rollout or the full committed fleet.

The subsequent clean Docker build from commit `76703d71f896` exposed two missing committed inputs: `Fabric.Data` explicitly compiled `IBankConfirmationLookup.cs` and `InwardConfirmationLookup.cs`, but those existing local sources were untracked. They are now included unchanged, and an explicit-compile tracking regression reproduced and then cleared that failure. The incremental compile above did not validate this clean-context requirement. Deployment backup YAML under `Receipts/` is now ignored to prevent the excluded credential-bearing backup from being accidentally staged later; normal release evidence remains visible. Ignore rules do not remove backups already tracked in earlier commits. The focused assurance/prevention run passed 45 tests, with four broader historical credential-inventory checks deselected.

## Deployed and Verified

The owner supplied the exact confirmation phrase. Governed runbook `RB-DEFAULT-KORENET-API-ROLLOUT-001` accepted the signed approval at `2026-09-14T00:24:12.539Z` and completed at `2026-09-14T00:28:22.223Z`. Correlation ID: `356d909e-19cc-4343-8fc2-0ec5bde064b9`. The executor returned approval and completion receipts; their signatures were not independently verified by this documentation step.

[Independent rollout verification](OPENAPI_ROLLOUT_VERIFICATION.json) confirmed:

- Both ready serving pods run `korenetsacr.azurecr.io/korenet-api@sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- Public GET `/openapi.json`: HTTP 200, parsed OpenAPI 3.1.0 with 7,866 path entries. This count describes the document, not independently tested endpoints.
- Public `/health`: HTTP 200. The executor also reported healthy database and Redis checks.
- POST `/openapi.json` and GET `/openapi.json/private`: HTTP 403. Existing controls still handle those requests.
- Public `/branding/omega_full.png`: HTTP 200, SHA-256 equal to the verified build asset.
- The [recovered schema capture](../../_korenet_api_openapi.json) is the live response, SHA-256 `33061de949020d339d9dad6d1399f8fe5d20ef980bff5fc89a4aa19bb9f2c802`. The failed original is preserved byte-exact in `.tmp/openapi-original-failed-capture-20260914.bin`.

The root cause and hardening recommendation were published to `korenet-infrastructure-events` at `2026-09-14T00:30:07.842Z`, and Teams at `2026-09-14T00:30:10.630Z`, under the rollout correlation ID. Retain the exact-route tests and require post-deployment public schema validation, image attestation, and negative method/subpath checks on future rollouts.

The endpoint repair is complete. Residual limits remain: 17 MEDIUM and 5 LOW OS findings without scanner-listed fixes, no full OpenAPI specification validation, no complete ingress/egress integration certification, and no sovereign accreditation claim. `/docs` was not changed. Historical reports below retain their original point-in-time statuses.

## Pre-Deployment Release Record

The owner approved dependency remediation and deployment preparation. The [patched release review](OPENAPI_PATCHED_RELEASE_REVIEW.json) supersedes the original blocked candidate for promotion decisions. The original scan remains preserved as historical evidence.

- Patched candidate built and pushed to ACR: `korenetsacr.azurecr.io/korenet-api@sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- Registry digest independently verified after push; `latest` was not changed.
- Resolved upgrades: MessagePack 2.5.302, SignalR MessagePack 10.0.11, Microsoft.OpenApi 2.7.5, SSH.NET 2026.0.0 and Swashbuckle.AspNetCore 10.2.3. Shared overrides are in [Directory.Build.targets](../../Directory.Build.targets).
- Fresh exact-image scan: **0 CRITICAL, 0 HIGH, 17 MEDIUM, 5 LOW** occurrences. Remaining OS findings have no scanner-listed fixed versions; they are not suppressed or considered resolved.
- CycloneDX SBOM generated; 15 isolated OpenAPI/library compatibility tests passed. These smoke checks do not establish full SSH/SFTP integration compatibility. Image-assurance/override suite: 38 passed.
- Branding PNG hash verified in the patched image. No sovereign certification or complete ingress/egress validation is claimed.
- Live FNB references already match the runbook; its reference reassertion does not introduce a new mapping. Two Ready serving pods re-attested the documented rollback digest.
- Deployment has **not** occurred: the confirmation prompt returned an owner-unavailable response rather than the required exact phrase. No approval envelope was minted or runbook invoked.

That approval was subsequently supplied and the exact rollout executed, as recorded above. Its scope included the documented residual OS risk and account-controller compile prerequisite, not unrelated shared-checkout changes.

The remediation/approval-pending event was published to `korenet-infrastructure-errors` at `2026-09-14T00:19:06.323Z`, correlation ID `7a683c53-c85e-429f-a140-7a99f1d5f3f2`.

## Observed Failure

Read-only HTTPS checks on 2026-09-14 returned:

| Route on api.korenet.cloud | HTTP | Observation |
|---|---|---|
| /openapi.json | 403 | Access denied by zero-trust policy |
| /docs | 403 | Same denial; not changed in this repair |
| /swagger/v1/swagger.json | 200 | JSON documentation response |
| /health | 200 | Health response |

The original `_korenet_api_openapi.json` file contained failed UTF-16 PowerShell command output, not an OpenAPI document. Following verified live recovery, it was backed up byte-exact and replaced with the actual `/openapi.json` response; no error response or different API version was silently substituted.

## Source Repair

[Program.cs](../../KoreNet.API/Program.cs) now registers [OpenApiDocumentMiddleware](../../KoreNet.API/Middleware/OpenApiDocumentMiddleware.cs) beside the existing early Swagger documentation handler. Previously the OpenAPI alias reached zero-trust middleware before its reverse-proxy route, unlike the already-public Swagger document.

Only an exact GET to `/openapi.json` is handled. It retrieves the configured upstream's `/openapi.json`, checks the document shape, and returns the original JSON without rewriting its OpenAPI version. Operational APIs, subpaths and non-GET methods continue through their existing middleware. Upstream failures and invalid document bodies produce a correlated infrastructure error event and HTTP 502, not a misleading authentication denial. Client disconnect cancellation is propagated. Retrieval has a 30-second deadline.

## Verification

- API compilation succeeded with zero errors and three dependency-version warnings.
- All 12 [middleware tests](../../KoreNet.API.Tests/OpenApiDocumentMiddlewareTests.cs) passed: exact route, method/subpath isolation, valid upstream forwarding, invalid/failed upstream handling and infrastructure error publication.
- Validation is local. Full OpenAPI specification conformance, production endpoint recovery and deployment certification are not established by these checks.

## Live Handoff

Read-only cluster inspection confirmed `default/korenet-api` Service selects `app.kubernetes.io/instance=korenet`, `app.kubernetes.io/name=korenet-api`. Its two ready endpoints belong to `korenet-korenet-api` pods.

The live runbook catalogue lists `RB-DEFAULT-KORENET-API-ROLLOUT-001` as active, targeting only deployment/container `default/korenet-korenet-api`. Required parameters are `image`, `rollbackImage`, and `executionIntentObject`; `execute` is optional and defaults to dry-run. It requires immutable candidate and Ready-pod-attested rollback digests, checks direct/public health, and restores the attested rollback image on failure.

The patched candidate was deployed through the confirmed runbook after rollback re-attestation. The public alias now returns valid JSON with HTTP 200 and the tested method/subpath boundaries remain denied, as recorded above.

## Original Candidate History

The isolated context is pinned to commit `5712f4975a4321f52ca5c60e9028e6fa33ad672c` and contains the API project-reference tree. Unrelated shared-checkout authentication, ledger and PNR changes were excluded. The first isolated build exposed three existing account-controller references to removed model members. The retry includes the existing read-only controller correction: `SpendableBalance` and `IsVaultAttributedOnly` replace obsolete totals, and the nonexistent `GrandTotal` is omitted. This changes that response contract and must be part of release review. All overlay hashes, including this prerequisite, are in the candidate review.

Build succeeded for local image `korenet-api:20260914-openapi-omegafinal-isolated`, image index ID `sha256:4b4172bab2033d62058c62948bebab035fa7cf6d84acfc3a7e48160965113b57`. Inspection verified the four OmegaFinal/omega_full/sovereign display labels and non-root UID `10001`. A network-disabled container verified the packaged PNG hash against the source asset. This is branding verification, not certification. The application was not started against production dependencies.

Trivy 0.69.3, pinned by image digest, scanned an export of that image and generated a CycloneDX SBOM. The report's UTC timestamp is preserved verbatim in the evidence review. Results: **34 HIGH, 89 MEDIUM and 5 LOW occurrences**, across all scanned dependency manifests. The HIGH occurrences deduplicate to **5 vulnerability/package/version findings** affecting MessagePack, SignalR MessagePack, Microsoft.OpenApi and SSH.NET. Repeated manifests are not separate unique vulnerabilities. No CRITICAL entries were reported by this scan.

The scanner lists fixed versions, but those require shared dependency compatibility testing, including an SSH.NET major-version upgrade; they have not been applied to this OpenAPI candidate. Security findings do not establish exploitability, but this candidate has not passed the promotion gate. Image runtime integration and live ingress/egress evidence remain NOT_RUN. Neither sovereign certification nor production readiness is claimed.

Observed rollback image on both ready serving pods: `korenetsacr.azurecr.io/korenet-api@sha256:7fcc4ddd52b6d6fece3c44cfb9b877fadbe6dd0f0701d7396688cd7d42e1cf7f`. Re-attest before execution. A blocking audit event was successfully published to `korenet-infrastructure-errors` with correlation ID `ff641a01-6976-4c99-9d1e-3c2359451ea1` at `2026-09-13T23:05:32.394Z`.

## Related Work

The shared [certification validator](../../Scripts/generate_omega_certification.py) now requires a complete immutable image inventory, `omegafinal`/`omega_full` sovereign branding labels, digest-bound build/SBOM/scan/branding evidence, and identical ingress/egress evidence gates: TLS, authentication, authorization, tenant isolation, correlation, audit, timeout and failure handling. These are internal evidence checks, not sovereign accreditation. The API recipe now packages the labels and existing omega_full PNG; 37 image-assurance tests pass. Actual images and live boundaries have not been certified. Fleet-wide build-pipeline coverage remains unverified.

The offline adapter refresh provides specific unresolved-field reasons and tested signed/multiline literal handling. It did not reduce the current 2,899 unresolved occurrences; runtime values still require supplied evidence. The combined adapter, pilot and image-assurance suite passed 170 tests.
