# FNB R1 Implementation Handoff - 2026-09-14

Status: LATEST_R1_BANK_REPORT_REJECTED_AG01.
The earlier confirmed instruction was rejected AG01. A separately authorized R1
instruction was submitted once below; its bank report also rejects it as AG01.

## Separately Authorized R1 - 2026-09-15

The operator explicitly selected the pasted R1 first, then two separate R11
payments. The exact pasted R1 was dispatched through the governed executor;
neither R11 has been submitted. No automatic R1 retry or source fallback occurred.

- Correlation: `a3a6ad0d-ce62-44be-909c-4671fde36821`.
- Reference: `KC-RAILS-PROVE-20260915`.
- Idempotency: `d2462a30-779f-4fe1-992d-7bdd44c9b92d`.
- Source: Thorium QA ending 9385; beneficiary: BW Maiden ending 6273; ZAR 1.00.
- Before dispatch, read-only queries in `korenet_fabric.executor_persistence`
	returned no matching reference/idempotency claim or correlation run.
- Invocation created `2026-09-15T15:11:57.402Z`; operation claim recorded
	`2026-09-15T15:11:58.925Z`; result recorded `2026-09-15T15:12:00.406Z`.
- Durable result: `UNKNOWN`, `submissionAttempted=true`, `upstreamStatus=200`.
- Bank instruction: `JP5994-JP5994-payments-jsonv1-249fa937-d408-465b-ad2a-38d835c463c2`.
- Independently hash-verified artifact SHA256:
	`48f4fa96330c3bd0eafe815f181d725edadc750e754521a7d31f37c5e9e8a5f0`.
- Initial response SHA256:
	`b5f0e5b486c263f87541d495391ffeb4b02cbaa160008bf2c21a67be52127d53`.
- Read-only report inquiries at `15:12:49.022Z` and `15:13:42.243Z` returned
	HTTP 425, not a payment report. The latter body states
	`Too Early. Retry-After 120 seconds`; SHA256:
	`96361a04afee851e77a395d7189795bd34357c59edad00dbd2cffecd0eb2aba0`.

Responses remain in the existing protected directory outside Git, under
`payment-report-a3a6ad0d-ce62-44be-909c-4671fde36821*.json`.

The subsequent read-only report at `2026-09-15T15:50:33.380Z` returned HTTP 200,
with both bank instruction ID and original message reference matching this
submission. Group and payment statuses are `RJCT`; reason `AG01`, additional
information `TRANSACTION FORBIDDEN`. Report body SHA256:
`88fba1dcc94bf714f0eb2c9e914fed9234ff88208e2bcafa66963a881cdecb8d`.
The protected report filename ends `18fe022d-d6fe-44a5-826a-0f46d91097d2.json`.
Its saved response hash was independently checked after writing. Confidence:
high for bank-reported rejection; the cause of the prohibition is not established.
No credit or settlement is asserted, no retry was made, and the original durable
UNKNOWN result and operation claim were not rewritten or removed.

## Local Restriction Store And Blanket Trace - 2026-09-15

Owner clarified the restriction store associated with "lift blanket". Read-only
metadata discovery found `korenet_fabric.public.regulatory_restrictions`.
No restriction/sanction-named tables were found in `korenet_compliance`; this is
a scoped metadata result, not proof that no other restriction store exists.

At `2026-09-15T07:35:53.799Z`, a repeatable-read, read-only transaction counted
236 rows: 0 active and 236 inactive. A separate EXISTS query in the same snapshot
confirmed no active rows. Latest created_at was `2026-01-31T18:36:40.723Z`,
all updated_at values were null, and latest deactivated_at was
`2026-02-06T23:25:07.952Z`. These timestamps do not establish import freshness.
Parameterized checks found no matches for the exact source/destination account
numbers, supplied source owner/KoreID/vault/link identifiers, or configured API
client ID in entity_id; selected exact normalized names in entity_name and
target_entity_name also returned no candidates. No account/client values were
printed. Missing matches do not establish absence of bank-side restrictions.

Source trace:
- [Regulatory gateway](../RegulatoryGateway.Module/Program.cs) queries this table
	name for source and is_active; its live database connection was not inspected.
- [Global blanket controller](../KoreNet.API/Controllers/GlobalVisibilityBlanketController.cs)
	calls [BroadcastOperationAsync](../Common.Fabric/Services/UniversalVisibilityService.cs),
	whose inspected implementation logs an audit event, then returns visibility and
	spendability claims. No restriction-table update or bank-clearance call appears
	in that inspected path.
- [Forced blanket handler](../KoreNet.API/Controllers/GfoForcedOperationsController.cs)
	signs/logs an operation and returns supplied flags; its inspected helper does
	not update the restriction table.
- [Import controller](../KoreNet.API/Controllers/GlobalRestrictionImportController.cs)
	POSTs to configured/internal source fetch endpoints and counts returned lists.
	The inspected import path does not persist those lists to this table.

No fresh import, restriction removal, financial mutation or payment retry was
performed. The requested latest-source refresh remains unverified and incomplete:
a source-backed feed and a verified persistence path are required. Historical
seed and clearance migrations exist in the repository, so source labels alone
must not be represented as evidence of a regulator-issued restriction.
Confidence is high for this database snapshot and inspected code behavior only.

## Account And Credential Restriction Check - 2026-09-15

Read-only investigation at `2026-09-15T07:31:12.409Z`, correlation
`f96aa219-5c04-4e22-b501-35ba0c7275af`, checked source, destination and credential
restrictions separately. The saved FNB report passed its recorded SHA256 check
and original-reference comparison. It reports RJCT, but contains no fields naming
account restrictions, freezes, holds, mandates, entitlements, debit/credit permission
or account status. This absence does not prove either account is unrestricted.

The executor's configured client ID and secret references were used for an OAuth
authentication-only request to the same FNB gateway. HTTP 200 and a bearer token
were returned. Explicit FNB_QA_SCOPE and FNB_QA_AUTH_CODE values were absent;
the OAuth response included a nonempty scope. Tokens, credentials and account
values were not printed. Scope content and account-specific payment entitlement
were not established by this check. Neither missing optional setting is proven
to explain AG01. Credential names do not establish QA/production identity.

The inspected FNB client exposes token, statement, initiation, report and unpaid
operations, not an account-restriction or entitlement lookup. Global restrictions
on source ending 9385 and destination ending 6273 cannot be determined from these
records. FNB's account/mandate and client entitlement records are needed. Confidence
is high for authentication success and the inspected report fields, not for any
claim about bank-side restrictions. No payment, configuration change or retry ran.

## Confirmed Submission And Bank Rejection - 2026-09-15

Owner supplied the exact payment confirmation phrase. The signed, parameter-bound
request was sent once through `RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001`.

- Correlation: `2a1af8c4-3001-4615-86fa-f1de7b64b85d`.
- Reference: `R1-20260915-2A1AF8C4`.
- Idempotency ID: `e771e40b-2c32-496a-a0a4-13f56bd0cf0f`.
- Amount: ZAR 1.00; QA-selected real-money posture; execution date 2026-09-15.
- Request SHA256: `6f5d1d9fb30c3acdba6250f8d2bed3c2fb8e05abfff04d9903b9eb3aa45396ad`.

Runbook returned FAILED with "R1 result unverified; inspect protected evidence
before retrying". No resubmission followed. Read-only, parameterized queries of
the actual runtime database `korenet_fabric` found the invocation in
`executor_persistence.runs`, phase UNKNOWN, created `2026-09-15T06:39:12.009Z`
and recorded `2026-09-15T06:39:13.820Z`. Its hash-verified result records
submissionAttempted=true and upstreamStatus=200. The matching operation claim
was recorded at `2026-09-15T06:39:13.215Z`; payload SHA256 is
`1c8b7b81697a69a3441818c8ab41ca49972dc887e430ca272e5f9c20c407fe35`.

Protected response artifact SHA256:
`2d1419075d1e4f43213afe975d10f6a29c43ac16ca1511de3ce8bb98137f5e3e`.
Bank response-body SHA256:
`a8d96728e467b30e8a1abf857f6daf450bbdd127cf03257fde9717992b9a7663`.
The bank returned instruction ID
`JP5994-JP5994-payments-jsonv1-ca51302b-4117-418b-870a-b17935fedf51`.
One interrupted read-only inspection was followed by another read; neither sent
a payment or modified evidence.

Read-only GET `/paymentExecution/retrieveReport/v1/{instructionId}` returned HTTP
200 at `2026-09-15T06:41:19.593Z`. The report's instructionId and originalMessageId
match the submitted instruction and reference. Both groupStatus and
paymentInformationStatus are RJCT. The bank's exact reason is AG01,
additionalInformation "TRANSACTION FORBIDDEN". Report response SHA256:
`1abf4a5fa8b631116b9fd7807d92db4d035b81b2b2439bfe7e7ad88cccf6b614`.
Raw report retained only in the existing owner/SYSTEM-protected directory as
`payment-report-777ad2ae-b707-4199-8dea-3d77f7423e21.json`; no account numbers or
credentials are recorded here. Hashes were independently checked before extracting
the correlated status and reason. Confidence is high for the bank-reported rejection;
the specific bank-side policy/permission causing AG01 cannot be determined here.

Follow-up rejection event was accepted on `korenet-payment-errors` at
`2026-09-15T06:42:05.794Z`; Teams alert was accepted at
`2026-09-15T06:42:06.719Z`, under the same correlation. The original durable UNKNOWN
outcome and operation claim remain unchanged. No automatic retry, claim deletion,
debit assertion or beneficiary-credit assertion. Operator/FNB investigation is
required before proposing any corrected submission.

## Activation Verified - 2026-09-15 06:36 UTC

Worker reported COMPLETED at `2026-09-15T06:36:01.780Z` for correlation
`3578ac46-8f20-4f98-99d8-908a1b585cfc`, with paymentSubmitted=false.
Independent live verification at `2026-09-15T06:36:44.503Z` confirmed:

- Job `fnb-r1-activation-3578ac46-8f2` Complete=True.
- Deployment generation/observedGeneration 713; desired, updated, ready and
	available replicas all 2; original Deployment UID unchanged.
- Both serving pods `mcp-runbook-executor-5449b54778-957fw` and
	`mcp-runbook-executor-5449b54778-q94c7` ready on the verified `35eb21ac` image
	digest recorded below.
- Both pods and the Deployment have the binding and QA CSI read-only mounts,
	exact named Secret references, EXECUTOR_TENANT_ID, FNB_R1_ALLOW_SEND=true and
	RUNBOOK_DISABLE_FNB_R1_EFT=false.
- Live binding bytes match SHA256
	`6fbe9531ef8484cc3e6a0da16c854b53337aff30c1c8b3c4f3585da1f225681d`.
- QA projection materialized all three nonempty credential/account keys; no
	credential values were displayed or included in this record.

The worker logs its result before publishing to EventBus and Teams. Successful
Job completion is consistent with both calls returning successfully; independent
downstream delivery receipts were not retrieved. This confirms configuration
activation, not bank credential acceptance, database readiness, a payment
submission, debit or beneficiary credit. Financial execution still requires its
own confirmed runbook and passing server controls. Binding expiry remains
`2026-09-16T05:52:13.001Z`; approved execution date is `2026-09-15`.

## Activation Accepted - 2026-09-15 06:32 UTC

Operator provisioned the immutable binding Secret and QA SecretProviderClass.
Independent live readback matched the binding and projection digests recorded
below. Binding expiry remains `2026-09-16T05:52:13.001Z`.

Operator supplied export correlation `873b4469-dee3-44af-9b8c-1ad5da8c6ed0`
and SHA256 `94577e5da19ed62e1ac4c5dc3377d2a902a1bd670ac51cd6f177918484d0ecf2`.
The bundle at `C:/Code/exports/executor-evidence-873b4469-dee3-44af-9b8c-1ad5da8c6ed0.json`
matched the supplied hash and both current pod UIDs. Both entries record zero
files; quiescenceAttested=true is an operator assertion. The existing independent
verifier passed at `2026-09-15T06:32:13.346759+00:00`. Bundle timestamp is
`2026-09-15T06:31:43.586144+00:00`, different from the supplied event timestamp
`2026-09-15T06:31:26.781446+00:00`; neither value was changed. No claim about a
separate durable recovery copy is made.

Confirmed `RB-FNB-R1-ACTIVATION-001` passed the server approval and PNR path.
Correlation: `3578ac46-8f20-4f98-99d8-908a1b585cfc`.
Parameters SHA256: `a0337e6ecce12d2a45633e8b58fbfdde06f8bf55173f7bab8a23c98bf8a122ed`.
Accepted at `2026-09-15T06:32:54.036Z`, creating Job
`fnb-r1-activation-3578ac46-8f2` with bootstrapMissing=false and no new resources.
The worker was scheduled and pulling its image at the initial check; attempting
to read logs before startup returned ContainerCreating, not a worker result.
Acceptance is not completion. No payment submitted; verification remains pending.

## Runtime Rollout Verified - 2026-09-15 06:25 UTC

Confirmed build workflow `34935299471` succeeded; its receipt binds source
`fd32c0356c4bc9fc35e4a30379eff12cdb06b58d` and correlation
`2030f0a0-4fc7-47fe-835d-b864fd6256f7` to executor image
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:35eb21ac3f3ad98311c1991d8646e3490b6d3b823df7858abfab5f1b71e57e1e`.
Docker verified the pulled digest. Network-isolated container checks passed for
R1/activation/persistence imports, pg/yaml runtime dependencies, schema/projection
assets, today's specification date and synthetic non-submitting preparation.

The confirmed rollout passed the signed approval and server PNR path and was
accepted at `2026-09-15T06:22:09.867Z` with correlation
`76b12887-a4f5-498a-8cf2-d063e99954dc`. The executor created Job
`executor-rollout-76b12887-a4f`; acceptance alone was not treated as completion.
Independent verification at `2026-09-15T06:25:58.337Z` found:

- Job Complete=True; Deployment generation/observedGeneration 712.
- Desired, updated, ready and available replicas all 2; unchanged Deployment UID.
- Exact target image and matching self-rollout correlation marker.
- Both serving pods, `mcp-runbook-executor-7df8c76cfb-fzvd7` and
	`mcp-runbook-executor-7df8c76cfb-gx7b7`, ready with the exact target imageID.
- Live catalogue has exactly one executable registration for each restored R1
	payment and activation runbook. Payment disabledForExecution=true; activation
	disabledForExecution=false, still subject to signed approval and PNR checks.

The rollback baseline was image
`4a8109842c2540bcda1d2bf8cb5f7bfeec8a6fae48aa1185367a5f9dfd12a242`.
No GlobalPipelines deployment, Secret provisioning, RBAC changes, schema migration
or payment submission was performed. Protected binding activation remains pending;
the previously verified executor Secret-create permission is false.

## Confirmed Runtime Rollout Pending Build - 2026-09-15

Owner supplied the exact build and executor-rollout confirmation phrases.
Rollout scope is the executor image only; no GlobalPipelines deployment, binding
provisioning, RBAC change, database migration or payment submission is included.
Do not request the same confirmation again while source and scope remain unchanged.

PR 7362 merged as `fd32c0356c4bc9fc35e4a30379eff12cdb06b58d`.
Build workflow `34935299471`, correlation
`2030f0a0-4fc7-47fe-835d-b864fd6256f7`, is building that source. ACR executor
run `df6dm` started at `2026-09-15T06:08:28.534828+00:00`; the immutable executor
digest and workflow receipt were not yet available at this checkpoint.

A concurrent completed rollout changed the baseline: generation 710, 2/2 ready,
image `4a8109842c2540bcda1d2bf8cb5f7bfeec8a6fae48aa1185367a5f9dfd12a242`,
resourceVersion `1228801909`, same Deployment UID as below. Baseline source
`eb066ab5ffe771ab761b772bf2f9f1452913c384` is an ancestor of the R1 merge.
The final PR head has no additional changes to the inspected R1 runtime and
build-input files relative to tested candidate `1c29b1b1be72117a00f30f5762065ef03e5a717d`.
Use a freshly observed baseline and fresh signed envelope after image verification.
No rollout was dispatched at this checkpoint.

## Refreshed Binding Preparation - 2026-09-15

Owner requested today's execution date, refreshed expiry, provisioning and rollout.
The specification now uses execution date `2026-09-15`; PR 7362 head is
`1c29b1b1be72117a00f30f5762065ef03e5a717d` (one date-line change from the
previously tested restoration). PR is open and CI was still running at last check.

A fresh 24-hour binding was generated with the tested compiled preparation CLI:

- Expiry: `2026-09-16T05:52:13.001Z`.
- Binding SHA256: `6fbe9531ef8484cc3e6a0da16c854b53337aff30c1c8b3c4f3585da1f225681d`.
- Source: existing `korenet/fnb-qa-harness-secrets[accountId]` CSI projection of
	`koreconfigsa/fnb-qa-account-id`, decoded only in memory; suffix 9385 verified.
- Beneficiary: existing reviewed record; suffix 6273 verified. No account values
	or credentials were printed or added to this receipt.
- Private local directory:
	`%LOCALAPPDATA%/KoreNet/Protected/R1-880d0c70236d4d02bb4467dc8d1e471f`.
- Files: `binding.json` and create-only `provisioning.json` (immutable binding
	Secret plus packaged QA SecretProviderClass).
- Provisioning manifest SHA256:
	`2948cb73f767d79476e890272f4df706e46acfdabd60e923ec70f1aabb80878a`.

Independent ACL verification found an extra explicit Administrators entry on the
new directory; it was removed. Directory and both files now allow only the current
owner and SYSTEM. Structured binding readback verified date, expiry and digest.
Server-side create dry-run passed under the operator identity; nothing was applied.
That dry-run is not evidence of executor provisioning permission.

Fresh SelfSubjectAccessReviews under the executor service account returned no
evaluation errors: named binding Secret get=true, Secret create=false,
SecretProviderClass create=true, named executor Deployment patch=true. No RBAC was
changed. The missing Secret-create permission blocks activation bootstrap under
this identity; a separate authorized operator provisioning path is required.

Live executor snapshot: generation 708, two ready replicas, image
`8fc63dc9713aeb3aaf7d505e0d985199c3c2bc2e3e59fb34971097e0f7294d14`,
UID `c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1228645588`.
Live catalogue still lacks both R1 handlers. No R1 env entries, binding Secret or
QA SecretProviderClass were found. This snapshot must be refreshed before rollout.
No provisioning, rollout, activation or payment submission is claimed here.

## Canonical Runtime Restoration PR - 2026-09-15

Source restoration is published in
https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7362 on branch
`fix/fnb-r1-runtime-restoration-20260915`, commit
`974e6931c39ef1862d7d9128a1179547bb23a586`, based on main
`7251527935bedc57d6d20656b9e16f7d2653a49b`.

The isolated candidate adds the payment and activation registry entries and
dispatch branches (82 entrypoint additions, no deletions). PostgreSQL invocation
claims are R1-only; unrelated dispatchers and global readiness remain unchanged.
Uncertain bank outcomes stay UNKNOWN and cannot reach completion-receipt signing.
The source suffix 9385 is enforced by both binding preparation and dispatch.
Runtime schema, QA projection and runbook specifications are packaged; the
existing pinned yaml dependency is promoted from development to production.

Verification: TypeScript typecheck and all 85 focused R1, activation and
persistence tests passed in an isolated main-based tree. git diff --check passed.
The published change has 18 explicit paths, no deployment.yaml changes and no
RBAC changes. Tests used isolated bank doubles and submitted no payment.
The candidate directory is `%TEMP%/fnb-r1-restore-72515279`; the shared entrypoint
was not replaced with that copy. GitHub MCP PR creation was denied; a direct CLI
lookup confirmed no PR existed before CLI creation succeeded. The verified PR
head matches the commit above. CI was still running at the last check; no merge,
container build, rollout or activation is claimed in this entry.

Remaining activation inputs and prerequisites: an operator-selected replacement
for historical execution date 2026-09-14, binding expiry, protected binding and
QA projection provisioning through an authorized path, and live runtime/schema
verification. The latest date/expiry question again returned only an unavailable-
user message, not values. No date, expiry or financial approval was inferred.
The get-only binding grant does not permit Secret creation and was not widened.
The local RBAC verifier correction described below is not included in this PR.

## R1 Activation Check - 2026-09-15

Activation was requested after the binding-read grant was independently verified.
The subsequent live snapshot reports generation/observedGeneration 707 and two
updated, ready replicas on image
`a7f0f49037beb688e50d670148c135a2614768b79ac64d8cdb46997df4818b39`.
Both pods independently report that exact image ID and zero restarts.

The newly retrieved live MCP catalogue contains the binding-RBAC installer, but
contains neither `RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001` nor
`RB-FNB-R1-ACTIVATION-001`. This is a regression from the previously verified
R1 registration, not merely a disabled flag or mixed old/new replica state.
The inspected local `origin/main` reference has no corresponding registration
symbols; it was not freshly fetched in this check. The activation implementation
is still present locally as an untracked file. Do not overwrite the newer image
with an older candidate without preserving other intervening runtime changes.

Metadata-only checks found no `runbook-executor-fnb-r1` binding Secret,
`runbook-executor-fnb-r1-qa` credential Secret, or QA SecretProviderClass, and
no explicit R1 enablement settings. No Secret values were accessed by this check.

The saved instruction still specifies execution date `2026-09-14`. Questions
for a new execution date and binding expiry returned an unavailable-user message,
not selected dates or an approval. No new financial date or expiry was inferred.
Retain the already supplied source, beneficiary, BIC, branch and QA real-money
selection. Activation requires restoration/publication of the missing runtime
path and a valid approved binding; no activation confirmation was fabricated.

No rollout, activation, grant reinstall, bank call or payment submission was
performed during this check. The earlier verified grant remains a separate
permission result and does not establish R1 readiness.

## Grant Installation Verified - 2026-09-15

Attempt 2 of workflow `34876984017`, job `104102625764`, finished with failure
in the PNR/installation step. Reporting configuration, EventBus/Teams result
publication and artifact retention succeeded. The failure status is preserved;
it is not relabelled a successful workflow.

Independent cluster inspection found the exact approved Role and RoleBinding:

- Namespace: `korenet-copilot`; name: `runbook-executor-fnb-r1-binding-read`.
- Role UID: `2db6939d-2247-40ad-ad9f-15bb1f63a0eb`.
- RoleBinding UID: `f811dfae-0a27-4a72-a686-df5707552408`.
- Rule: core API `secrets`, resourceNames `[runbook-executor-fnb-r1]`, verbs `[get]`.
- Sole subject: ServiceAccount `korenet-copilot/mcp-runbook-executor-sa`.
- roleRef: namespaced Role `runbook-executor-fnb-r1-binding-read`.

The installer verification command reproduced a client-side CRD discovery
failure while impersonating this service account: listing cluster CRDs is not
permitted. The original workflow log exposes only RuntimeError, so attribution
of its failure to the reproduced discovery error remains an inference.
Submitting the built-in SelfSubjectAccessReview with `--validate=false` avoids
only client schema discovery; server authentication and authorization still run.
Independent server reviews returned:

| Permission | Allowed |
|---|---|
| get Secret/runbook-executor-fnb-r1 | true |
| get Secret/fnb-r1-scope-sentinel | false |
| list Secrets | false |
| create Secrets | false |
| update Secret/runbook-executor-fnb-r1 | false |

No evaluation errors were returned. Confidence is high for the observed exact
objects and effective permissions, not for the full failed workflow's diagnosis.
The installer source now uses this corrected review command; all 20 offline
contract tests pass. The correction is local, not deployed or published by this
verification. No workflow rerun, grant reinstallation, Secret-content read or
payment submission was performed. This grant does not create the binding Secret
or enable the R1 payment handler.

## Teams Reporting Repaired - 18:36 UTC

Attempt 1 of workflow `34876984017` acquired a runner, completed Azure OIDC
login and cluster configuration, then failed its HTTPS Teams reporting check.
The PNR/RBAC installation step was skipped. A subsequent target Role/RoleBinding
metadata query returned no grant objects. The earlier runner-wait diagnosis is
historical, not the failure cause of that completed attempt.

The owner requested the reporting value from `koreconfigsa`. Both existing CSI
mappings (`korenet-life-ladder` and `runbook-executor-governance`) point to
`koreconfigsa/TEAMS-WEBHOOK-URL` and project it into
`korenet-copilot/runbook-executor-teams[TEAMS_WEBHOOK_URL]`. Their source identities
agree; duplicate projections were not treated as conflicting sources.
The projected value passed in-memory HTTPS URL validation. No direct Key Vault
secret read was performed, and the value was neither printed nor written to Git.

Only repository secret `TEAMS_WEBHOOK_URL` was updated, via stdin from the
existing projection. GitHub independently reported `updated_at=2026-09-14T18:35:47Z`.
This verifies the update, not webhook delivery or freshness against a new vault
version. No bank credentials, runner permissions or RBAC rules were changed.

The failed jobs of the SAME approved workflow were rerun after the reporting
repair. Attempt 2 is queued at the latest check, preserving source
`5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4` and correlation
`79d0db25-ea09-4250-93d2-15493b00bc4e`. No new workflow dispatch or payment
request was submitted. Verify this attempt's receipt and permissions before
claiming grant installation; do not retry while its outcome is pending.

## Binding Grant Waiting For Runner

Continuation inspection of workflow `34876984017` returned `queued`, no
conclusion, and no executed steps. Job `104086514637` requires labels
`self-hosted` and `linux`; it has `runner_id: 0` and no assigned runner name.
The workflow title preserves correlation `79d0db25-ea09-4250-93d2-15493b00bc4e`
and head commit `5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4`.

Repository runner listing returned zero repository-scoped runners. This does
not establish the absence of organization runners. Both organization runner
and runner-group reads returned HTTP 403 requiring organization runner-management
permission. No authentication scopes, runner labels or group permissions were
changed. It remains unknown whether organization capacity is busy, offline or
restricted from this workflow.

An authorized runner administrator needs to ensure an online Linux self-hosted
runner can accept this repository and workflow. Preserve the existing queued
run; do not dispatch another RBAC installation request. No live permission
installation or payment completion is established by the queued workflow.

## Binding Read Grant Dispatched - 17:48 UTC

The owner supplied the exact confirmation for
`RB-FNB-R1-BINDING-RBAC-APPLY-001`. Current-main commit
`5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4` and manifest checksum
`71e957103808f638280272865a1163e2ac95cec08a5fadadfc05e4b0f659aed7`
were reverified before signing. No matching Role or RoleBinding was present
in the pre-execution read.

The executor accepted the freshly signed request at
`2026-09-14T17:48:40.312Z`, correlation
`79d0db25-ea09-4250-93d2-15493b00bc4e`. It dispatched
[workflow 34876984017](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34876984017)
with the exact reviewed head SHA. Initial observed state: queued. Acceptance
is not proof the grant is installed; workflow receipt and effective-permission
verification remain pending. Do not redispatch this accepted request merely
because a runner has not started it. No payment request was submitted.

## Preservation Rollout Completed

Job `executor-rollout-70d13e4f-f62` reached Complete. Its logs verify target
`1b8e025e7cf5435e21d0b3ece9eef64b83c7962eeb92d6848f0d316aa9662ac1`.
Deployment generation and observedGeneration were both 703; desired, updated,
ready and available replicas were all 2. The self-rollout annotation matched
correlation `70d13e4f-f62e-4eb2-b425-6fe1306b2407`.

The post-rollout MCP catalogue confirms the binding-read RBAC installer is
registered, executable and not disabled. The R1 handler remains registered but
disabled, and the connectivity diagnostic remains registered and enabled.
This verifies the installer deployment, not the grant or financial readiness.

Repository configuration-name inspection found the three Azure OIDC variables,
`SERVICE_BUS_NAMESPACE_FQDN` and `TEAMS_WEBHOOK_URL`. Values, identity privileges
and actual reporting delivery were not validated by listing those names.
Current-main manifest SHA256 matches the packaged manifest:
`71e957103808f638280272865a1163e2ac95cec08a5fadadfc05e4b0f659aed7`.
The [prepared grant request](fnb-r1-binding-rbac.parameters.json) is bound to
source `5ca3a169caed2b1a3cdd55ddb8d0cc6da1a84ff4`. It contains no credentials
or account data. The subsequent signed request was accepted and its workflow
is recorded above; do not replay it.

The exact RBAC confirmation was supplied and used for the dispatch above.
The grant is only `get` on Secret `runbook-executor-fnb-r1` in `korenet-copilot`
for the executor service account. It does not create that Secret, activate R1,
restart workloads or submit a payment. The earlier export now covers historical
source pods after this completed rollout; retain its recovery copy.

## Preservation Rollout Accepted - 17:38 UTC

The owner confirmed synchronization of the 16:57 export recovery copy and
continued quiescence in reply to that explicit question. This is an operator
attestation, not an independent remote-storage measurement. The previously
supplied exact executor rollout confirmation applies to the preservation image.

Immediately before signing, live generation 701 and baseline image
`e1e99a7fba7780ad240c24b6ed1e89766fcd4f173383d7b2da5d7172a8d54398`
matched the tested base. The exporter verified bundle
`72b7629f-10c7-4ba0-9421-efbb99228ef1` against recorded SHA256
`e49e936061b6adc6019270ce27eaec6c80904781bf9c83a7f557a126b19603b0`;
its complete inventory equalled the current read-only inventory.

The governed executor accepted the freshly signed image-only rollout at
`2026-09-14T17:38:11.831Z`, correlation
`70d13e4f-f62e-4eb2-b425-6fe1306b2407`, and created Job
`executor-rollout-70d13e4f-f62`. Target digest:
`1b8e025e7cf5435e21d0b3ece9eef64b83c7962eeb92d6848f0d316aa9662ac1`.
Acceptance is not completion; replica and catalogue verification is pending.
No separate RBAC installation or payment request was submitted.

## Additive Live-Preservation Candidate - 17:08 UTC

Published `rbac-preserve-20260914`, independently verified registry index
`sha256:1b8e025e7cf5435e21d0b3ece9eef64b83c7962eeb92d6848f0d316aa9662ac1`.
Linux/amd64 manifest:
`sha256:f8bd7fdccedc6225c26c37ce69312bd389c843daa30db327ce29d2bdebd6b71f`.
This is an additive build, not a rebuild of the whole runtime from main.

Baseline is the observed live diagnostic image
`e1e99a7fba7780ad240c24b6ed1e89766fcd4f173383d7b2da5d7172a8d54398`,
generation 701 with two ready/updated replicas. Merged installer source comes
from PR #7336 commit `b64d6c77cef60e3ee20f8a119f201e4a152d3e46`.
The [AST preservation helper](../Tools/runbook-executor/scripts/prepare-fnb-rbac-preservation.cjs)
adds only the RBAC constant, registry entry and dispatch branch extracted from
the compiled merged source. Removing those three additions reconstructs the
baseline entrypoint byte-for-byte.

| Entrypoint | SHA-256 |
|---|---|
| Baseline and reconstructed baseline | `47efce07c5e120e66334ce7f31a97813aa426170438a1199bb9d2f95528d01cc` |
| Merged-source input | `d0f5cab6696161cf21651e1762f6f15cd4155a7458e9e365350829d04923e836` |
| Candidate | `96f8b721b3afc24cdc5c0126fc5723734091e26c854eaaecf8b2779735018c6c` |

Container runtime settings (user, environment, entrypoint, command, working
directory, ports, healthcheck, volumes) and all baseline filesystem layers were
verified unchanged. Installer script, PNR checker, specification and exact
named-Secret manifest are layered in from the merged image. Source maps were
not regenerated; this limitation remains disclosed.

An actual network-isolated, read-only container startup and MCP client check
passed, correlation `a1e3ce09-198c-4684-87dd-e05780e1465e`. HTTP health returned
200. The MCP catalogue contains the new RBAC installer, the existing R1 handler,
and the existing API connectivity diagnostic. R1 remains disabled. The packaged
Python installer/import checks and non-submitting dry-run passed; manifest hash
is `71e957103808f638280272865a1163e2ac95cec08a5fadadfc05e4b0f659aed7`.
These offline checks do not attest production readiness or new RBAC application.

The newest operator export `72b7629f-10c7-4ba0-9421-efbb99228ef1` at
`2026-09-14T16:57:04.849594+00:00` passed local internal validation and matched
the then-current deployment UID/resourceVersion and complete pod inventory.
Bundle hash: `e49e936061b6adc6019270ce27eaec6c80904781bf9c83a7f557a126b19603b0`.
The export records zero files and zero content bytes; this is not a new live
content scan. Recovery synchronization for this new copy still needs attestation;
an earlier bundle's sync statement does not establish it. Recheck baseline and
continued quiescence before the proposed image-only confirmed rollout.

No rollout, role grant, R1 activation or payment submission was performed by
this preservation build. Existing permission-scope approval remains recorded;
the new image still requires its exact rollout confirmation and server-side gates.

## PR 7336 Merged - Deployment Compatibility Blocker

PR #7336 merged as `b64d6c77cef60e3ee20f8a119f201e4a152d3e46` via normal
GitHub squash merge, without an admin override. GitHub reports the dedicated
FNB binding RBAC workflow active (workflow ID `357899479`).

The canonical Dockerfile and its declared COPY inputs were exported from that
merge commit, staged with its committed tooling, and validated with
`missing_copy_sources=0`. The canonical image built successfully locally:
`sha256:df8e6def257bd6bf8de59b83c72b739ca34b6630b37b2d60e33549fbf06424c4`.
Its packaged RBAC installer dry-run passed with merged manifest checksum
`71e957103808f638280272865a1163e2ac95cec08a5fadadfc05e4b0f659aed7`.
This differs from the earlier worktree checksum; use the actual packaged bytes.

Compatibility inspection of the actual images found that this main-based image
does not include `FNB_R1_EFT_RUNBOOK_ID`, `EXECUTOR_TENANT_ID`, or the executor
PostgreSQL readiness call in its compiled entrypoint. The currently deployed
`cfd5eef233e4908e69791363148e0d068dad214a77b88069a2022fe559e83892` includes all
three. Neither image contains the unpublished Thorium form route; the local
Thorium-inclusive smoke check therefore fails against the canonical build.
Do not interpret that local check as a missing live Thorium regression, but do
not deploy the canonical image over the live R1/persistence implementation.

Live deployment remains generation 699 with two ready replicas and evidence on
`emptyDir`. No rollout or RBAC grant was executed. The main-based image was NOT
published as a deployable replacement. Preserve and publish the already-live
R1/persistence source before rebuilding, or review an explicit preservation
build strategy. Current-pod evidence retention and a fresh exact-digest rollout
approval remain required before replacement.

## RBAC Installer Candidate - 14:12 UTC

- Published tag: `r1-rbac-installer-20260914`.
- Independently verified registry digest:
	`sha256:96e5310a265238117d9605ebc4e495e1e50d5095f8db971d8e4de6e5604df68e`.
- Twenty RBAC tests passed in this continuation. Network-isolated, read-only
	image startup, HTTP health and Thorium asset smoke passed, correlation
	`83c29309-3401-4c25-a4f6-8940a925f482`.
- Packaged Python dry-run returned `COMPLETED` with `mode: DRY_RUN`, the exact
	named-Secret `get` rule, and no Secret-content reads or payment submission.
	GitHub transport and PNR checker imports also passed inside the image.
- Workspace and image bytes independently matched for the installer, manifest
	and specification. Manifest SHA256:
	`dc4a4c303820670ae0c2c8e1e546735a55cb4eae2ad9a838bc5d133b7f413149`.
- No live grant or rollout was performed. The dedicated workflow, installer,
	manifest, specification and tests remain untracked locally. They need a scoped
	repository commit/review and publication on main; executor registration and
	packaging changes must be included without unrelated worktree changes.
- Existing pod-evidence retention and dependency-review prerequisites remain
	unresolved. Publishing the image does not resolve them or establish production readiness.

## Owner-Approved Binding Read Grant

The missing installer is now implemented in source as
`RB-FNB-R1-BINDING-RBAC-APPLY-001`, with a
[dedicated OIDC workflow](../.github/workflows/fnb-r1-binding-rbac-apply.yml),
[installer](../Scripts/rb_fnb_r1_binding_rbac_apply_001.py),
[specification](../config/runbooks/RB-FNB-R1-BINDING-RBAC-APPLY-001.yaml),
executor registration, and both image-packaging paths. Twenty offline tests and
workflow shell syntax checks passed. No Git commit, workflow publication,
live grant application or payment submission is asserted by these source changes.

The owner replied `approved` to the proposal for named-Secret read access only.
The approval covers `get` on `korenet-copilot/runbook-executor-fnb-r1` for
ServiceAccount `korenet-copilot/mcp-runbook-executor-sa`. It does not approve
namespace-wide Secret creation, reading QA credential Secrets, or payment submission.

The [isolated Role and RoleBinding](../deploy/k8s/mcp-runbook-executor/rbac-fnb-r1-binding-read.yaml)
passed exact-rule/subject assertions and `kubectl apply --dry-run=server` in
context `akskoreneet`. These objects were NOT persisted. Do not treat server
dry-run acceptance as a live permission grant or ask again for the same scope approval.

The previously retrieved live catalogue exposes `RB-KOREPULSE-RBAC-APPLY-001`, but that
installer is restricted to the KorePulse manifest. No applicable FNB binding
RBAC installer was identified. Live installation needs an authorized RBAC
deployment path; do not repurpose the KorePulse action or grant the executor
permission to modify its own RBAC. Binding pre-provisioning remains separate.

## R1 Provisioning Candidate - 13:09 UTC

- Published tag: `r1-provision-20260914`.
- Registry index: `sha256:d15ed99467e893dc517f046e0c43876558ae6c055273f2264dc2f7d0b1dca58c`.
- Linux/amd64 manifest: `sha256:6ae27ed164e7df66f5e9c2d43ecd61461abe6de4920ca2acf444ee18e1a172ed`.
- Base: live `cfd5eef233e4908e69791363148e0d068dad214a77b88069a2022fe559e83892`, observed with two ready/updated replicas.
- Includes the create-only setup mode, protected provisioning CLI, QA projection,
	and `RB-FNB-R1-ACTIVATION-001` source registration. No production activation occurred.
- Compiled asset-path defect fixed: without `REPO_ROOT`, compiled execution now
	resolves the bundled projection under `/app/deploy`, not `/deploy`.
- Focused Jest result: 61 tests passed, including real CLI redaction and overwrite
	refusal. Image build compiled all executor TypeScript successfully.
- Final isolated startup/HTTP health/Thorium asset smoke passed, correlation
	`88eb2dfb-74bd-42cb-aa85-db355a5a80ea`. Packaged bootstrap dry-run with synthetic
	inputs planned two resources, made zero Kubernetes writes and zero bank calls.
	This is not production readiness evidence.

Live prerequisite inspection found evidence still on `sovereign-evidence`
`emptyDir`. Current-pod retention must be verified before replacing these pods.
An impersonated authorization-rule listing for `mcp-runbook-executor-sa` showed
Job creation, deployment patch and SecretProviderClass creation, but Secret
access only for the unrelated `korenet-client-mtls` object. It does not authorize
reading or creating `runbook-executor-fnb-r1`. No RBAC change was made.
Prefer operator pre-provisioning of the reviewed binding and a separately
approved named-Secret read grant over namespace-wide Secret creation authority.

Production dependency audit reports five affected packages: `fast-uri` (high),
`hono`, `qs`, `express` and `body-parser` (moderate, with the latter two depending
on `qs`). Fixes are reported available; no broad dependency upgrades were applied.
These findings require review before promotion; they are not a clean security scan.

## Confirmed Rollout Preflight - 09:02 UTC

The owner supplied the exact rollout confirmation for the corrected Thorium
digest. Do not request that same confirmation again for unchanged scope.
The enabled Key Vault authority key version
`8acb7ff3657f4f9b801b7c58111e6cf6` and the live public trusted-authority record
matched by SHA-256 fingerprint. No trust configuration was changed.

The approved executor completed a freshly RS256-signed `dryRun=true` request
at `2026-09-14T09:02:09.232Z`, correlation
`7b552261-0b63-42c3-9771-ca9dd9e4441f`, exit code 0. Its returned mode was
`DRY_RUN`; this is not a deployment receipt. No live rollout was called.
A live request requires its own nonce and parameter-bound signature.

The export exists and was modified `2026-09-13T20:17:08.851Z`; it covers the
previous ReplicaSet's pods, not the current pods created at `01:33:16Z` and
`01:34:25Z` on September 14. Current evidence retention remains unverified.
Do not describe this as the owner not having performed an export, and do not
assume that replacement of current `emptyDir` volumes preserves their data.

## Thorium Live Production Candidate - 08:03 UTC

This section supersedes the earlier candidate below for the requested variable
destination and amount entry point. It does not attest a production deployment.

- Image: `korenetsacr.azurecr.io/mcp/runbook-executor:thorium-live-20260914`.
- Independently inspected registry index: `sha256:c8c811a0df68bb1677c31aafb6532289ee49b954623cd0934231e9ccd8e5e5c8`.
- Linux/amd64 manifest: `sha256:b6ac6a69c6048141a5c4c44bbe36c5e313bbe789e7625c1122aa504e82f45539`.
- [Form](../Tools/runbook-executor/public/thorium/index.html) defaults to live production. The selected mode is included in the signed parameters; submission no longer overrides `execute` to false. Review shows source, bank, destination account, branch, exact amount, date and reference.
- [Thorium handler](../Tools/runbook-executor/src/fnbThoriumEftRunbook.ts) supports `execute=true` through existing approval, PNR, persistence and audit checks. QA credentials are not treated as sandbox isolation.
- [Deployment configuration](../deploy/k8s/mcp-runbook-executor/deployment.yaml) explicitly sets `RUNBOOK_DISABLE_FNB_THORIUM_EFT=false` and `FNB_THORIUM_ALLOW_SEND=true`. These settings are NOT applied live.
- Browser checks passed for outgoing live parameters, mode-change invalidation, disabled repeat-click and desktop/mobile layout. All MCP responses in this browser test were intercepted mocks; zero real bank calls.
- Latest Thorium suite: 21 passed, including parsed deployment enablement. Prior combined R1/Thorium/activation suites: 70 passed; full executor typecheck passed.
- Actual corrected-image offline startup, HTTP health, form assets and security headers passed at `2026-09-14T08:03:04.631Z`, correlation `83e5ed03-53da-400f-9e30-ea36a84e2a45`. Production readiness was not tested.

Production read at `2026-09-14T08:01:14.652Z` still showed image
`259b37d6cf551b69d2dd60b86ffdd8c18eb90b154a47e49fee7e6e383ab1f597`,
two ready replicas, no explicit Thorium switches and no explicit
`FNB_QA_ACCOUNT_ID` reference. Environment imports were not resolved in that
read. The preceding deployment read confirmed evidence remains on `emptyDir`.

Remaining deployment blockers:

1. Preserve current-pod evidence using the [authorized operator export procedure](../docs/runbooks/executor-evidence-export.md). The available historical export did not cover the current pods. Do not replace pods first or assert quiescence without operator evidence.
2. Provision the QA CSI projection and source/credential environment references, and apply the explicit Thorium switches through an authorized deployment path. The freshly retrieved live registry exposes an image-only executor rollout, not a Thorium provisioning action. Do not apply the entire dirty deployment manifest blindly. Thorium does not require the fixed R1 binding secret.
3. Use approval bound to this corrected image and exact rollout parameters, perform server-side preflight, then verify production readiness, the live Thorium registry entry, credential projection and form ingress before calling the service live. The earlier R1-image confirmation does not attest this changed artifact.

## Subsequent Owner Selection: QA

The owner selected QA for provisioning. This supersedes the LIVE credential
selection below, not the historical observations or payment execution controls.
The prepared deployment now references `FNB_QA_CLIENT_ID` and
`FNB_QA_CLIENT_SECRET` from `runbook-executor-fnb-r1-qa`, with no explicit LIVE
credential fallback. The [QA CSI mapping](../deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml)
uses existing `koreconfigsa/fnb-qa-client-id` and `fnb-qa-client-secret` references
and the executor's existing Workload Identity pattern. All 36 R1 tests passed
after this change. These manifests have NOT been applied; credential projection
and identity access are not live-verified. No new RBAC grants were made.

The separate `runbook-executor-fnb-r1` binding secret now needs only the protected
`binding.json` key, whose environment must be QA. The owner supplied source
`THORIUM QA`, account reference `FNB_QA_ACCOUNT_ID`, initiating-party BIC
`FIRNZAJJ`, execution date `2026-09-14`, creditor branch `250655`, and the
beneficiary account matching the existing pairing record ending 6273. The owner
explicitly stated this is real money and funds are in the source account; that
statement is not an independently retrieved bank balance. These supplied fields
are now recorded in the specification. Protected binding materialization and
expiry remain preparation steps, not missing beneficiary input from the owner.
QA is a credential/environment selection, not proof of sandbox isolation.
The published image supports QA already; the new CSI/deployment YAML is external
configuration and is not activated by an image-only rollout.

## Implemented

- [Preparation CLI](../Tools/runbook-executor/src/prepareFnbR1Eft.ts) produces approval parameters from the exact protected binding bytes without signing or making network calls.
- [Shared validation](../Tools/runbook-executor/src/fnbR1EftRunbook.ts) is reused for preparation and execution; no separate owner-ID, bank-confirmation attachment or backing reference was added as a prerequisite.
- [Deployment wiring](../deploy/k8s/mcp-runbook-executor/deployment.yaml) now declares LIVE credential references and a read-only binding mount with decimal permission mode 288 (0440).
- [Operator instructions](../Tools/runbook-executor/README.md) document preparation, protected configuration and the existing schema-on-readiness behavior. Existing local handler, registration, persistence and deployment edits were preserved.

## Verification

- [R1 tests](../Tools/runbook-executor/src/fnbR1EftRunbook.test.ts): 36 passed after the deployment permission correction.
- Earlier combined R1/persistence/evidence-import run: 66 passed before adding the single manifest test. Complete executor typecheck passed; the final image also compiled the complete executor successfully.
- Actual candidate startup and HTTP health passed with Docker networking disabled and read-only filesystem, correlation `ef01943a-f3d1-4d6a-8bab-f566e0812faf`, timestamp `2026-09-14T05:46:31.759Z`. Production readiness was NOT tested.
- Packaged preparation CLI `--help` passed offline. Local CLI missing-input validation returned structured failure with no request output.
- Candidate: `korenetsacr.azurecr.io/mcp/runbook-executor:r1-preparation-20260914-0546`.
- Registry index digest independently verified with `docker buildx imagetools inspect`: `sha256:587a1d4d3a01c913ce648d88252d0c85492424c6474c359367791637f934d283`.
- Linux/amd64 manifest: `sha256:d52a1fe21c9f8c4e664e69ac1b1e33e475c57cce8f89c9c25a5659bb659d062c`.

## Remaining Live Steps

1. Activate the QA CSI projection `runbook-executor-fnb-r1-qa` and provision `runbook-executor-fnb-r1[binding.json]` via the approved provisioning path. A previous read-only existence query in `akskoreneet/korenet-copilot` returned no binding secret. This does not establish that bank credentials are absent elsewhere. No secret values were retrieved.
2. Materialize the protected binding from the owner-supplied fields and the selected source-account reference; bind an explicit expiry before signing. The [runbook specification](../config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml) remains the transaction scope. Do not ask again for supplied account/date/BIC/branch fields.
3. Preserve existing executor evidence, then deploy the candidate and reviewed configuration through the approved path. Observed live generation 697 was still on `259b37d6cf551b69d2dd60b86ffdd8c18eb90b154a47e49fee7e6e383ab1f597` with two ready replicas and evidence on `emptyDir`. Do not apply the entire dirty manifest blindly or replace pods before evidence retention is verified. The image-only self-rollout does not provision the R1 configuration.
4. Verify schema readiness and the live R1 registry entry. The configured `koreops-pnr` Service exists in namespace `korenet`; this is not evidence of PNR Armed or a clear kill-switch.
5. Prepare and sign separate dry-run/live parameter objects through the existing approval workflow. Payment execution still needs the exact operator confirmation and passing server-side gates. No confirmation or bank approval is asserted by this receipt.

Initial ACR push was rejected (correlation `7c52aaaf-f2e6-44c1-a04b-b91296855acc`). Refreshing the existing Azure CLI registry login succeeded; the same candidate was then pushed and independently verified. No deployment, schema mutation or payment was performed.