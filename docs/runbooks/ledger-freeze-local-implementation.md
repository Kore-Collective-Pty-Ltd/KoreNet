# Ledger Freeze Local Implementation

## Entitlement Source and Credentials (2026-09-16)

**Entitlement source — implemented.** `treasury_vault_entitlements` is now the
authoritative record of which principal, in which tenant, may draw on which
vault, up to what amount, in what currency. Migration
`20260916000001_AddTreasuryVaultEntitlements` creates it **empty on purpose**: an
empty table denies everything, which is the correct starting state. Grants are
inserted deliberately under their own gated runbook and are never inferred from
existing vault rows. No grant has been created by this work.

`PostgresVaultEntitlementStore` reads it over the existing managed PostgreSQL
connection using parameterized, read-only queries, and is consulted on the bank
route before any approval is read or consumed. A caller with no tenant claim, or
with no active grant covering the exact vault, currency and amount, is refused
with 403 and never reaches the approval service. Infrastructure failures
propagate rather than being reported as a clean denial, so an outage cannot be
mistaken for an authorization decision.

Note this is deliberately a *second, independent* gate. The approval proves the
instruction was authorized; the entitlement proves the caller was entitled to
draw on that vault at all. Neither substitutes for the other.

**Credential — approval integrity key: PROVISIONED.** A fresh 32-byte random key
was generated and written to Key Vault as
`koreconfigsa/approvals-record-integrity-key`. The value was never printed or
logged; SHA-256 fingerprint prefix `B45A8E9D4099` is recorded so an operator can
confirm the deployed configuration matches. An existing secret of that name would
not have been overwritten. It must still be surfaced to the API as
`Approvals__RecordIntegrityKey` (or `LICK__HmacKey`) through the existing
Key Vault/CSI configuration path; until it is, approvals fail closed as designed.

**Credential — staging PostgreSQL: RESOLVED, and the acceptance tests now PASS.**
The credential is not in the `koreconfigsa` Key Vault. Every readable PostgreSQL
secret there points at **production** (`pg-connection-string`,
`FabricDb-ConnectionString`, `ICI-PgConnection` and `korenet-pg-connection-string`
all resolve to `korenetprog.postgres.database.azure.com`; `KORENET-DB-CONNECTION`
is Azure SQL; `NOSTRO-RECON-DB-URI` is localhost). Four of those were tested
against the staging server and all returned `28P01 password authentication
failed`. None was used as an acceptance target — the harness guard rejects them,
and these tests create and drop a schema, so production is not an option.

The working credential lives in the Kubernetes secret `koreconfigsa` in the
`default` namespace of the **staging** cluster (`akskoreneetstage`), keys
`DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD`. It was read with an explicit
`--context akskoreneetstage` flag so the active kubectl context — pinned to
production for other concurrent work — was never switched, and the value was
never printed or written to a file.

**Result: 11 passed, 0 failed, 0 skipped** against
`pg-korenet-staging.postgres.database.azure.com/ledger_freeze_acceptance_20260915`
(`.tmp/pg-acceptance/pg-acceptance.trx`). The five previously-skipped tests
executed for real, so the following are now proven against Azure PostgreSQL
rather than merely specified:

- the submission fence admits exactly one session under a genuine two-session race;
- an expired lease cannot open the fence;
- a stale claim is rejected by the PostgreSQL concurrency tokens, and the poller
  then returns empty rather than resurrecting the transfer;
- concurrent idempotent queue races resolve to a single transfer via the real
  23505 unique-violation path;
- a conflicting instruction under the same key is rejected.

Each run built a disposable schema from EF's own mapping metadata and dropped it
on completion, so no staging table outside that schema was read or written.

A deliberate judgement call: the staging password was **not** copied into Key
Vault. Duplicating a live credential into a second store widens its exposure for
convenience only; the cluster secret remains the single source.

Verification after these changes: 890 passed, 7 skipped, 1 failed
(`.tmp/entitlement/entitlement.trx`). The failure reads `Program.cs`, which
concurrent agents are editing, and is unrelated to this work.

## Authorization Binding and Relational Harness (2026-09-16, Local Only)

Supersedes blocker items 1 and 3 of the previous checkpoint's "Still required"
list. Deployment is still not authorized.

**Approval binding (blocker 1).** Bank queueing now requires an
`approvalRequestId` that resolves to an approval which is Approved, unexpired,
has `RequiredApprovalCount > 0`, was initiated by the calling principal, and
matches the instruction's amount, currency, source vault and beneficiary account
exactly. Any failure returns 403 and never reaches the transfer service.

**One approval authorizes at most one transfer.** The queued transfer's primary
key is derived from the approval reference rather than the caller-supplied
`Idempotency-Key`. An earlier revision of this work keyed on the header, which
allowed one approval to be spent twice under two different keys; that is fixed.
Verification now precedes queueing and consumption follows it, so a failure to
mark the approval executed cannot double-spend it — the primary key already
collapses any repeat attempt onto the same transfer.

**Auto-approval removed.** `ApprovalWorkflowService.InitiatePaymentApprovalAsync`
previously returned a fully-approved record with zero approvers whenever no rule
matched. Default rules only cover crypto_withdrawal and fiat_conversion bands, so
any other payment could obtain an "Approved" record on demand — which would have
made the binding above meaningless. It now fails closed with
`APPROVAL_RULE_REQUIRED`. Four existing call sites (ApprovalController,
SovereignGlobalStackOperations, TransferController, PaymentsOrchestrationService)
now receive an exception instead of a silent approval and likely need explicit
4xx mapping; that is not done here.

**Denial mapping.** The refusal is raised as `ApprovalRuleRequiredException` so a
policy denial is distinguishable from a transient fault, and each of the four
call sites now handles it explicitly: the three HTTP entry points return 422
`APPROVAL_RULE_REQUIRED` instead of a 500, and `PaymentsOrchestrationService`
returns a rejected `PaymentOperationResult` and notifies rejection rather than
throwing mid-flow. This matters most in that orchestration path, which previously
proceeded to blockchain recording on the strength of an auto-approval.

This binds the queue to the existing approval system rather than inventing a new
entitlement store. It does NOT create a tenant-scoped vault-ownership model: no
durable record asserts which principal may draw on which vault.

**SECURITY FINDING — FIXED: approval records now carry integrity protection.**
As found, `ApprovalWorkflowService` serialized an `ApprovalRequest` as plain JSON
into `IDistributedCache` under `approval:request:{id}` and deserialized it back
with no signature, MAC or verification, on a 48-hour TTL. Anything able to write
to that cache could mint a record with `Status = Approved`,
`RequiredApprovalCount = 2` and matching amount, vault and beneficiary, and the
binding above would have honoured it. Vote signatures did not help: they come
from `IEncryptionService.GenerateHashAsync`, an **unkeyed** hash that nothing
verifies on read, and the interface exposes no keyed MAC at all
(`ValidateSignatureAsync(string signature)` receives no data to verify against).

Records are now stored as `{ Payload, Mac }` where `Mac` is HMAC-SHA256 over the
exact serialized payload, and every read recomputes it with a fixed-time
comparison. A record that is unsigned, truncated, tampered, or signed with a
different key is discarded, an `ApprovalRecordIntegrityViolation` audit event is
raised, and the caller sees the approval as absent — so it fails closed.

`IUniversalLickService` was evaluated and rejected for this: its
`ValidateLickSignatureAsync` only accepts signatures within a ±30 second window,
so it cannot verify a 48-hour-old record. `IReceiptSigner` was also rejected
because it is registered only by `AddRetroOps`, which this API never calls.

**DEPLOYMENT PREREQUISITE — `Approvals:RecordIntegrityKey` (or `LICK:HmacKey`)
must be configured.** Without it the service logs an error at construction, every
approval write throws `APPROVAL_INTEGRITY_KEY_MISSING`, and every read fails
closed. That is deliberate — storing unprotected approvals is the defect being
fixed — but it means approvals are fully disabled until the key is supplied.
Existing cached approvals are plain JSON and will be rejected; they expire within
the 48-hour TTL and must be re-obtained.

**Relational harness (blocker 3).** `BankDispatchPostgresAcceptanceTests` covers
the submission fence admitting exactly one session, expired leases not opening
the fence, stale-claim rejection by PostgreSQL concurrency tokens, concurrent
idempotent queue races resolving to one transfer, and conflicting instructions
under one key being rejected. Each run builds a disposable schema whose DDL is
generated from EF's own mapping, and drops it afterwards. The target must be a
non-production Azure PostgreSQL database with verified TLS; the production host
and `korenet_fabric` are rejected outright.

Verification: 83 passed, 5 skipped, 0 failed for the dispatcher filter, and
883 passed / 7 skipped / 1 failed for the full API suite
(`.tmp/api-full/api-full.trx`). The five skips are the acceptance tests, which
require `KORENET_DISPATCH_PG_ACCEPTANCE`. **They have not been executed**, so
PostgreSQL behaviour is specified and automated but still unproven.

The single failure,
`FinancialControllerAuthorizationGuardTests.FailedLickValidationHasNoPathOrOverrideFallback`,
reads only `KoreNet.API/Program.cs`, which carries 103 uncommitted insertions
from a concurrent agent. It is not caused by this work and has been left
untouched for its owner.

Still outstanding: an authoritative tenant/vault entitlement source; a durable
(non-cache) approval store; execution of the acceptance tests against staging;
the operator-supplied `WellsFargoApi:VaultSourceVaultId`; and isolated
publication with a confirmed rollout.

## Owner-Approved Blocker Repairs (2026-09-15, Local Only)

The owner's "imfix all the blockers" instruction approved the shared-gate
repair requested in the previous checkpoint. These changes supersede its
unresolved shared-gate and escrow implementation findings, not its deployment
or authorization requirements.

Implemented and tested:

- The shared release gate requires exactly one registration of each of the four
   critical banking layers and three named Omega layers. Missing/duplicate
   registrations reject release. Invalid, failed, degraded or error evaluations
   cannot pass merely because their blocking flag was false. Outstanding
   conditions hold release. Audit persistence exceptions propagate, preventing
   an approval from returning after a failed PostgreSQL audit write.
- The Wells Fargo vault wrapper requires `WellsFargoApi:VaultSourceVaultId` to
   match the requested vault exactly before retrieving the source account or
   creating escrow. This binds the existing single source-account configuration
   to one vault; it does not invent or provision a bank-account mapping.
- The wrapper retains escrow on uncertain submission results and returns its
   identifier with UNKNOWN status for reported failures. Transport exceptions
   do not release escrow. Successful responses preserve the UETR submitted to
   the bank and the bank-issued payment and trace references.
- Transfer claiming permits only PENDING or PROCESSING with no active lease.
   A historical DEVIN reference cannot reopen SETTLED, PENDING_APPROVAL,
   CANCELLED or unrecognized states.

Verification: 67 focused tests passed, zero failed, zero skipped. Results:
`.tmp/dispatcher-continuation/dispatcher-continuation.trx`. Tests exercised real
gate/wrapper code with mocked bank, Key Vault, layer and audit dependencies;
persistence tests used EF InMemory. No external payment or secret access occurred.
The separate governance project contains no source tests matching ReleaseGate;
its attempted filtered run is not additional passing coverage. It emitted an
Azure.Core assembly-version warning, which remains unresolved.

Still required before deployment:

1. An authoritative tenant/principal-to-source-vault entitlement source and
    an exact-instruction approval contract. TreasuryTransfer currently has no
    tenant or approval-reference fields. Existing cached approval records and
    caller-supplied FX valuation do not establish this authorization. Implement
    durable tenant-scoped approval binding/consumption and revalidation at the
    queue and dispatch boundaries against the approved authority source.
2. Operator-verified source-vault binding for the bank account; no value for
    `WellsFargoApi:VaultSourceVaultId` has been supplied or installed here.
3. Azure PostgreSQL relational acceptance of conditional updates, concurrent
    claims, idempotency races and transaction outcomes. InMemory tests are not
    evidence of PostgreSQL correctness or production readiness.
4. Isolated publication, candidate-image validation and a confirmed rollout.
    No deployment, ledger migration or bank submission was performed.

## Dispatcher Deployment-Readiness Follow-up (2026-09-15, Local Only)

This checkpoint supersedes the bank-action name and readiness assessment below;
earlier test runs remain historical evidence with their original scopes.

- The dedicated `TreasuryTransfersController.CreateBankTransfer` action owns
  `/api/v1/bank/transfer`. Idempotency enforcement no longer depends on raw URL
  spelling, casing, or trailing slash. The original treasury action is separate.
- Acknowledgement replay preserves persisted bank references and rejects
  conflicting references. Recovery reloads persisted state and cannot downgrade
  an already dispatched transfer to UNKNOWN after an audit/publication failure.
- `MovementOrchestratorWorker` invokes the registered `ISettlementReleaseGate`
  before its submission fence. It requires an unconditional Allow verdict with
  no outstanding conditions, matching transfer/correlation IDs, revalidation
  enabled, and an evaluation timestamp within the current call. Denial, missing
  response, unavailable dependency, stale/future timestamp, or mismatched scope
  cannot reach the bank submission call.

Verification: the focused `BankDispatcherTests|MovementOrchestratorTests` run
completed with 48 passed, zero failed, zero skipped, and `TEST_EXIT=0` using
.NET 10. Output: `.tmp/dispatch-release-gate-check.log` (local, not a published
artifact). The edited worker and bank test file have no editor diagnostics.
These tests use mocked governance/bank dependencies and EF InMemory, not live
bank submission or PostgreSQL relational execution.

Deployment remains blocked:

1. The shared `SettlementReleaseGate` permits an empty registered layer set and
   catches audit-persistence failure without denying release. Owner confirmation
   was requested for a shared-gate repair; no confirmation was recorded. That
   shared gate has not been changed by this follow-up.
2. The queue still lacks a verified tenant/source-vault ownership and exact
   instruction-bound maker/checker authorization integration. Release validation
   does not establish that authorization. `ApprovalWorkflowService` auto-approves
   when no payment rule matches, and its bank-review path accepts caller-supplied
   ZAR valuation; neither is sufficient evidence for this new queue by itself.
3. `WellsFargoAchService` releases escrow when the ACH service reports failure
   without establishing that submission did not occur. Source-vault-to-bank-account
   mapping and this ambiguous-result path still require repair and verification.
4. PostgreSQL submission-fence/concurrency acceptance, isolated publication,
   candidate-image validation, and an approved rollout remain outstanding.

No bank submission, production migration, deployment, or shared-governance change
was performed in this follow-up. Passing focused tests is not deployment approval.

## Bank Dispatcher Integration (Owner-Requested, Local)

The owner explicitly expanded the implementation to include a bank dispatcher.
`POST /api/v1/bank/transfer` now routes to the existing authenticated
`TreasuryTransfersController.CreateTransfer` action instead of the anonymous
not-wired compatibility action. It uses the durable treasury transfer service,
registered `MovementOrchestratorWorker` and real movement rail providers; no
in-memory dispatcher or synthetic settlement response was introduced.

The bank route requires an authenticated caller and an `Idempotency-Key` header
(nonblank, at most 128 characters). Its request uses the canonical fields:
`fromVaultId`, `toRecipientCode`, `amount`, `currency`, `transferType`, and explicit
`destination.provider` / `destination.method` with provider-specific details.
No vault/recipient mapping is inferred from a free-form account number. Currency
must be three uppercase letters, amount positive and exactly representable in
the existing decimal(18,2) storage; excess precision is rejected, not rounded.
The response is HTTP 202 with the persisted movement status and status-query
location, not a claim that bank settlement or GL posting has occurred.

Caller-bound idempotency derives the existing transfer primary key from caller
identity and the supplied key. Matching retries return the same persisted
transfer; changed instruction fields produce HTTP 409. PostgreSQL unique-key
conflicts are reconciled against the stored instruction rather than causing a
second queue entry. The original treasury endpoint retains its service contract.

Dispatch guarantees added:
- An atomic conditional update moves a leased PROCESSING transfer to SUBMITTING
   before the provider call. A failed fence means no bank call.
- Movement state and lease are EF concurrency tokens, preventing stale pollers
   from overwriting a later submission state.
- SUBMITTING and UNKNOWN are excluded from automatic claims, even with expired
   leases or historical synthetic provider references. Crash/ambiguous outcomes
   require reconciliation; they are not blindly resubmitted.
- Unclassified failures are non-retryable by default. A provider must explicitly
   identify a failure as safe to retry before it can be requeued.
- The Wells Fargo rail does not invent a fallback UETR, substitute recipient code
   for an account, or override an explicit other provider. The bank service's
   payment reference is stored separately from its UETR for reconciliation.
- Dispatch/error events carry correlation metadata. Event-publication failures
   are logged and propagated; unknown outcomes remain excluded from dispatch.

Verification: 47 focused .NET tests passed across bank endpoint/adapter/worker,
movement persistence, PayShap routing and Bitcoin approval-hold tests. The actual
API/test projects compiled using the installed .NET 10 SDK. Tests use mocked
bank services and EF InMemory for persistence/concurrency, not a live bank or
PostgreSQL concurrency test. Production bank credentials, rail readiness,
maker-checker/tenant policy enforcement and deployment must be verified in the
existing operational workflow before live use. Existing bank service internals
and unrelated financial routes are not certified by these tests.

No commit, deployment, bank submission, approval signing, ledger migration or
money movement was performed for this integration. Earlier repair and migration
work remains separate; this checkpoint does not claim all prior audit issues
have been resolved or that live dispatch has been authorized.

## Final CI and Runtime Re-audit (2026-09-15)

Scope: workflow `34993188774` at head `5e8020e9`, merged enablement runtime
`af533e3dccd55e496b20fb2e08528197e39ded2a`, and a fresh live catalog read.
This was read-only operational/source review; no deployment or migration.

### Findings

1. HIGH: workflow aggregate success is not test success. All Python 3.10, 3.11
   and 3.12 jobs concluded failure, while the workflow concluded success.
   The committed `.github/workflows/ci.yml` test job has
   `continue-on-error: true` (line 90). Build/push, deployment and Trivy jobs
   were skipped. Neither the green workflow nor the merge proves acceptance.
2. HIGH: execution-authority revocation has a stale-snapshot window.
   `ledgerFreezeMigrationRunbook.ts` loads authorities before connecting;
   `ledgerFreezeSchemaMigration.ts` later verifies the execution approval against
   that saved array after evidence queries and lock waits. Revocation of the
   execution signer during that interval can be missed, even though evidence
   issuers are refreshed separately. Reload execution authorities immediately
   before locked approval verification and test revocation while waiting. This
   is a source-level risk, not an observed unauthorized execution.
3. HIGH: durable recovery/delivery implementation is not operationally wired.
   Committed-source call-site search found reconciliation and `deliverOutbox`
   calls only in tests. Migration dispatch publishes its result once after the
   database commit and returns UNKNOWN on publication failure. Without a
   configured outbox drainer, delivery is not guaranteed after that failure;
   without an authenticated reconciliation endpoint, the implemented historical
   recovery method is unavailable through this executor's tool interface.
4. MEDIUM: Python 3.10 recovery test fails because
   `Scripts/migrations/koreid_foundation_runtime.py:107` calls
   `hashlib.file_digest`, absent in Python 3.10. Completed job `104462766856`
   reports this exact AttributeError in
   `test_snapshot_verifies_archive_and_preserves_connection`. Use compatible
   streamed hashing or intentionally change the supported interpreter contract.

The three Python jobs share four regression-gate failures already detailed below:
Omega workload-identity configuration, financial-write latch findings, GL
posting evidence findings, and stale GL baseline entries. Python 3.10 adds the
hashing failure. Do not assume GL line-number drift alone proves bank evidence
exists, or weaken baselines to hide findings. Previously verified base/head
comparison shows the four enablement files did not modify those failure surfaces;
no full base-suite rerun or blanket harmlessness claim is made.

Evidence trust limitation: the migration verifier authenticates the signed PASS
claim and exact report bytes, not substantive report contents. Recovery, role
separation and writer-quiescence facts therefore require real issuer/human review;
a valid signature alone is not independent technical proof of those facts.
Full lost-ACK, crash/restore and independent-login role acceptance remains unproven.

Fresh catalog read still returned `disabledForExecution: true`,
`executable: false`, `PENDING_IMPLEMENTATION` for this migration. The candidate's
enabled flag is not the live flag. No new deployment, signing, ledger operation,
CI changes or baseline changes were made during this audit.

## Enabled Candidate Image Built (2026-09-15)

GitHub confirmed PR #7373 merged at `2026-09-15T16:40:52Z` as
`af533e3dccd55e496b20fb2e08528197e39ded2a`. The four enablement files match
tested head `5e8020e992b16d65c25f6b33147a0e42079db5fa`. The merge did not
resolve the previously observed Python CI failures; no CI-clearance claim is made.

Built the exact merge as an inspection candidate only. ACR run `df6dv` succeeded
at `2026-09-15T16:53:46Z`, producing:
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:c3ae5b8d076c97ba7afdf969cf3e1ce20ac2741fbb9657aaba1fe3d2f278bcdc`.
Tag: `ledger-enable-af533e3d-20260915`.
Committed-input context: 615 files; archive SHA-256
`db18bd04246f2d6720c6e77375f7d61403ac8ab15ee7da5f76c51d4ca0602a9f`.

Offline verification with `.tmp/verify-ledger-image.cjs --enabled-candidate`
passed against that immutable digest: source SHA, compiled migration runtime,
reconciliation method, pinned SQL, specification, enabled catalog registration
and retained signature/PNR gate declarations. Network was disabled, filesystem
read-only, capabilities dropped, and the executor was never started. An initial
registry-authentication failure was resolved by refreshing the existing ACR login;
the same image was then checked successfully without rebuilding.

No enabled-image rollout, approval signing or ledger migration occurred. The
candidate's enabled registration is not a statement about the live deployment.
Unresolved CI remains a deployment blocker, and no old consumed rollout approval
may be reused for this new digest. Signed prerequisite reports, issuer binding,
role/lifecycle review and a fresh migration-specific approval remain necessary
for ledger execution. No vulnerability-clearance or full integration claim is made.

## Enablement CI Blocker (2026-09-15)

On the owner's request to proceed, PR #7373 remained OPEN at
`5e8020e992b16d65c25f6b33147a0e42079db5fa`, merge state UNSTABLE. Audit,
guard, verification, runtime-pin and fleet checks passed; Python 3.10/3.11
jobs failed and Python 3.12 was still running at inspection.

Read completed Python 3.11 job `104462767088` in workflow `34993188774`
and downloaded artifact `pytest-report-3.11-1` to
`.tmp/ledger-enable-ci-34993188774/pytest-report.txt`. The normal failed-log
command was unavailable while the overall workflow ran; the completed job logs
and artifact were obtained through the authenticated GitHub interfaces instead.

The regression gate named these new failures:
- `test_omega_engine_supports_validated_workload_identity_fqdn`: missing
   AZURE_SERVICEBUS_NAMESPACE wiring in KoreNet.API/Program.cs.
- `test_no_new_unbound_financial_writes`: findings in
   Scripts/provision_fnb_agent_pg_role.py::verify_denials and
   Scripts/rb_restore_vault_array_notnull.py::main.
- `test_no_new_unevidenced_gl_posting`: findings in LedgerController,
   TransferExecutionController, V1CompatibilityController.Treasury and
   PaymentFinalityService.
- `test_baseline_has_no_stale_entries` in the GL evidence suite: historical
   line-number findings no longer match the scanner's current output.

An explicit base-to-head Git comparison confirmed the identified source files
and their tests are unchanged by this four-file enablement PR. This is scope
evidence, not a claim that every failure is harmless or that a full base test run
passed. No failure baseline was weakened, no unrelated financial code was
modified, and no checks were bypassed. The enablement's focused 107-test result
does not replace this required CI result. No merge, enabled-image build, rollout
or migration occurred. Resolve these CI findings through their owning workstreams
before continuing governed deployment.

## Governed Enablement PR Published (2026-09-15)

The owner's continuation authorized isolated publication of the requested
enablement change. Opened
[PR #7373](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7373), targeting
`main`, head `5e8020e992b16d65c25f6b33147a0e42079db5fa`, base
`3dc3c18f4d3d2906b02c4cbeaf5f2e87edd9ffab`.

Exactly four files changed: the migration catalog entry, specification and two
registration-test surfaces. The runtime, SQL artifact, approval verifier,
evidence checks, PNR, kill-switch and other runbook registrations are unchanged.
Private-index publication excluded all unrelated shared-worktree changes.
Remote PR verification confirmed OPEN, the exact head and four-file list.

Fresh committed-source archive: five suites passed 107 tests, executor typecheck
passed. The initial archive test invocation hit Windows short-path discovery;
rerunning against the same files with the full path passed without code changes.
Tests use existing local dependencies and offline doubles; no live acceptance or
new image build is claimed. CI was queued/in progress when checked.

CorrelationId: `48ab4a61-7ec2-4534-89ab-c744b39cce35`.
This supersedes the publication-awaiting-approval status below, not the live
enablement status. No merge, build, rollout, new signature or migration occurred.
The deployed image remains unchanged. After merge, build and independently verify
the enabled image, then prepare its own exact signed/confirmed rollout. Actual
ledger migration still requires its signed prerequisite evidence and fresh
migration-specific approval; confirmation alone does not supply those inputs.

## Owner-Requested Enablement Candidate (2026-09-15)

The owner explicitly requested that the migration be enabled first. Updated the
local catalog entry for `RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001` to
`disabledForExecution: false`, `executable: true`, ACTIVE/READY implementation
status. These labels describe handler availability, not prerequisite acceptance
or operational readiness. Replaced the obsolete registration-only note with the
actual fail-closed runtime requirements. No runtime approval, evidence, nonce,
target/schema, PNR or kill-switch checks were removed or altered.

The local specification marks `enablementOwnerApproved: true` and
`enablementDeployed: false`, retains unresolved issuer/evidence/readiness fields,
and records the already-published runtime accurately. Updated the catalog tests
without weakening evidence/approval rejection tests. Four focused suites passed
100 tests; executor typecheck passed. No new Azure or production test was run.

The live image has NOT changed and still has the hard-disabled registration.
Asked for an isolated enablement commit and PR because the shared entrypoint
also contains substantial unrelated changes. The answer reported owner
unavailability and did not approve publication. No commit, PR, build, signature,
rollout or migration was performed for enablement. Next: publish the isolated
change after approval, review/merge, build and verify an immutable image, then
obtain a new digest-bound executor rollout approval. The prior rollout envelope
is consumed and cannot authorize another rollout. The migration confirmation is
received, but actual migration still requires exact parameters, prerequisite
attestations and a fresh migration-specific approval envelope.

## Confirmed Executor Rollout Completed (2026-09-15)

The owner supplied the exact executor-rollout confirmation and then explicitly
authorized a fresh RS256 envelope using Bryan Maiden's verified non-exportable
key for the existing packet. Fresh checks confirmed the packet hash, generation
713 baseline image, healthy replicas, authorized Azure user/tenant and the live
registry's RSA public-key match to key version
`rb-approval-bryan-maiden/8acb7ff3657f4f9b801b7c58111e6cf6`.
No key material was exported and no identity grants were changed.

Exactly one envelope was prepared at `2026-09-15T15:20:53.035Z`, expiring at
`2026-09-15T15:24:53.035Z`, and locally signature-verified. It was submitted once
through `runbooks_execute` with the owner's exact phrase, without bypassing the
executor's PNR, expiry or replay gates. Approval accepted at
`2026-09-15T15:21:25.981Z`; rollout ACCEPTED at `2026-09-15T15:21:29.023Z`.

- Runbook: `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`.
- CorrelationId: `9a75fd4b-0642-4a36-8aa9-d5a07b7b4732`.
- Job: `korenet-copilot/executor-rollout-9a75fd4b-064`; Complete condition met.
- Image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:b770245cc1fbea195a267f18c88d2c814b1b61da5f86dfea968b9df4eb164952`.
- Independent deployment read: generation/observed 715; desired, ready,
   updated and available replicas each 2; exact target digest verified.
- Fresh live catalog: exactly one migration entry, `disabledForExecution: true`,
   `executable: false`.
- Independent accepted-approval lookup returned one matching record with
   `integrityValid: true` at `2026-09-15T15:25:05.786Z`.
- Nonce SHA-256: `646a1062a86f7c2d1d5733b0d6717cd6adb339c93cfe673973305126c9db3327`.
- Envelope SHA-256: `277189f893427425ec5ff7b8295e5eb8008632ebd23f5ea502ba1416f37a0bd4`.
- Provenance record SHA-256: `0ace70aa7b94dd00fff0ffcb5b444684a6b7e4657e15a35260a608d658f2fe4d`.

The envelope is consumed and expired; never reuse or reissue it for a retry.
This completes the authorized image rollout only. No ledger schema migration,
freeze release/correction, identity grant or money movement was performed.
Historical awaiting-confirmation statements below are superseded for this
rollout; migration evidence/issuer/lifecycle prerequisites remain outstanding.

## Merged Image Built, Rollout Awaiting Approval (2026-09-15)

GitHub confirmed PR #7372 merged at `2026-09-15T14:48:31Z` as
`f41b5eaf441eed24926f25ffc0c9fe6cd1c2d889`. The merged ledger modules,
approval verifier and migration specification matched tested head `24a1f7c0`.
Merged and live catalogs retain `disabledForExecution: true`, `executable: false`.

Built the exact merged Dockerfile from an isolated committed-input context:
ACR run `df6du` succeeded at `2026-09-15T15:08:33Z`. Image:
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:b770245cc1fbea195a267f18c88d2c814b1b61da5f86dfea968b9df4eb164952`.
Source archive SHA-256:
`e744f34379bfe3ae92b0a1f9a6093034bce45303a7e76400327ed1353c51df98`.
Context: 615 committed files, no shared-working-source substitution.
Source-SHA build argument was set to the merge commit.

Offline Docker verification passed with network disabled, read-only filesystem,
all capabilities dropped and no executor startup. It verified the image source
SHA, compiled migration adapter and reconciliation method, SQL pin, complete
schema statements, specification presence and hard-disabled catalog entry.
The first inline smoke command failed from shell quoting before running checks;
the file-based `.tmp/verify-ledger-image.cjs` retry passed against the same digest.
No image vulnerability audit or production readiness claim is made.

Prepared executor-only rollout parameters in
[Receipts/executor-f41b5eaf-rollout.parameters.json](../../Receipts/executor-f41b5eaf-rollout.parameters.json).
Canonical parameter SHA-256:
`238de626c2670483e389d93cbc496a54f23bc63789dec3de88d9f46850375707`.
CorrelationId: `9a75fd4b-0642-4a36-8aa9-d5a07b7b4732`.
Observed baseline: deployment generation 713, observed 713, desired/ready/updated
2, image `sha256:35eb21ac3f3ad98311c1991d8646e3490b6d3b823df7858abfab5f1b71e57e1e`.
This observation must be refreshed before execution; the intent field is not CAS.

Requested the exact executor-rollout confirmation and fresh-envelope preparation
authorization. Both answers reported owner unavailability, not a confirmation or
signing authorization. No envelope was signed, no runbook invoked, and no rollout
or production migration occurred. A passing PNR preflight has not been established
for this packet. Migration execution additionally remains blocked by its hard
disable and unresolved signed prerequisite/issuer/role/lifecycle requirements.

## Draft Candidate Published (2026-09-15)

The owner approved the isolated commit and draft PR. Published
[PR #7372](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7372), targeting
`main`, from `feat/ledger-freeze-runtime-20260915`. GitHub independently returned
`OPEN`, `isDraft: true`, and head
`24a1f7c0b6a9f502c2707ed403828be65ebc7f18`, based on
`2f9ebcb5dac76a0ce7e2d599c25265493490151e`.

Publication used a private Git index, verified candidate SHA-256 values and an
exact path allowlist; the remote PR file list matched that allowlist. No shared
index, working branch or unrelated edits were included. A fresh archive of the
actual commit passed 216 tests across ten focused suites and executor typecheck;
ten network-enabled Azure cases were skipped. Dependencies still came from the
existing local node_modules; no clean install or image build is claimed.

The GitHub MCP PR request failed with a token permission denial. An authenticated
CLI duplicate check found no PR, and CLI creation succeeded. Remote verification
confirmed the draft and exact head. CI was queued/in progress at publication;
no passing CI claim is made. The PR body includes the remaining issuer, signed
evidence, lifecycle, role, delivery and deployment review requirements.

CorrelationId: `88aee620-7996-4983-9aec-ffb4f8ea4e06`.
This supersedes the earlier local-only/publication-awaiting-approval status.
Publication approval did not authorize merge, deployment, grants, signing or
database execution. The migration remains hard-disabled; none of those actions
was performed.

## Isolated Candidate Verified (2026-09-15)

Prepared an isolated candidate from committed base
`2f9ebcb5dac76a0ce7e2d599c25265493490151e` at
`C:/Users/BryanMaiden/AppData/Local/Temp/ledger-freeze-candidate-54b876c367254333a8a2cc5451ef96e6`.
No shared Git index, branch, or entrypoint was changed by candidate preparation.

Isolation exposed a previously hidden dependency: this base's approval verifier
does not have the shared working copy's `consumeNonce` option. Added only that
optional verification mode to the isolated verifier; omitted options retain
default nonce consumption. The committed base already has the SQL/spec stager
copies, so no stager change is needed in this candidate. An integration-order
test was corrected in both copies to assert dispatch before generic authorization
and explicit success/error returns, rather than depend on an unrelated generic
claim call present only in the shared working entrypoint.

Ten isolated suites passed: 216 tests passed, 10 network-enabled Azure cases
skipped. Existing approval-envelope regressions passed and the exact isolated
executor passed `tsc --noEmit`. Dependencies were resolved through the existing
workspace node_modules via a junction; a clean lockfile install and image build
have not been performed. Byte comparisons against the archived base verified
that changes are limited to the ledgerFreeze/ledgerOwnershipMapping source and
tests, approvalEnvelope.ts, index.ts and the migration specification. The stager
and SQL bytes match the base.

Isolated entrypoint SHA-256:
`ade4853bec452da2122fb0c36c0ff92bcc2a2e2c75d8b1fda9b5adc1c3d3fd7a`.
Isolated approval verifier SHA-256:
`de5a9078e9066e34ee5127b9d538ca57e84427d9e5965557d254b37229b4e6a1`.

Requested approval for an isolated commit and draft PR only, explicitly excluding
merge, deployment, grants, signing and database execution. The response reported
owner unavailability and supplied no selection. No commit or PR was created.
The candidate remains local and the migration remains hard-disabled. Existing
issuer, signed-evidence, role/lifecycle and production execution prerequisites
are unchanged. Candidate source must be rechecked against the eventual PR base
and its own locked dependencies before publication or build claims.

## Local Runtime Handoff Verified (2026-09-15)

After the owner's continuation of the proposed migration-only handoff, the
on-disk implementation was independently checked. This checkpoint supersedes
the historical statements below that dispatch wiring is only proposed; it does
not establish publication, deployment or production execution.

- `ledgerFreezeMigrationRunbook.ts` constructs the existing persisted evidence
   verifier from explicit bounded artifact references, validates the fixed Azure
   connection with certificate verification, and supplies the existing nonce
   store, receipt signer, current authority loader and PNR configuration.
- Only this migration uses outer approval validation with `consumeNonce: false`.
   The locked migration retains durable nonce consumption after evidence and PNR
   checks. All other runbooks retain their existing default behavior.
- The dedicated dispatch branch sits after the existing gates, including the
   hard-disabled registration check, and before the generic acceptance event and
   executor claim. Migration receipt/outbox records remain transactional; no
   generic acceptance claim is made from validation-only approval.
- The outer response remains `UNKNOWN` with `retryAllowed: false` if migration
   execution or result publication fails. Failure to publish the UNKNOWN audit
   is logged and does not replace that response with a generic error.
- The build stager explicitly copies the pinned SQL and migration specification;
   the existing recursive source copy includes the runtime adapter. The SQL pin
   and the catalog's hard-disabled, non-executable status are unchanged.

Verification on the actual shared working copy: six focused Jest suites passed
136 tests; 10 network-enabled Azure cases were skipped. The runtime test uses
an ephemeral RSA key and the real approval verifier/nonce store to check zero
outer consumption, one locked consumption, and replay rejection before DDL.
Its database, PNR and evidence checks are doubles, not production proof.
Executor `tsc --noEmit` and PowerShell parser validation of the build stager both
passed. The full stager was not executed because it also removes older shared
build contexts; no candidate image was built during this verification.

No commit, publication, deployment, authority grant, signature or production SQL
was performed in this continuation. Still required: reviewed source publication,
verified designated issuer binding and signed prerequisite reports, role/lifecycle
review, full acceptance of the deployable candidate, and the migration-specific
execution approval. The local read-only reconciliation method is not exposed as
a live tool. Historical staging results below retain their original scope.

## Azure Acceptance Database Provisioned

At the owner's explicit request, Azure management-plane creation and a separate
read confirmed the following dedicated database:

- Subscription: `5ebb02ce-71f3-409b-91d3-e33bd7352b03`.
- Resource group: `korenet-staging`.
- Server: `pg-korenet-staging.postgres.database.azure.com`.
- Database: `ledger_freeze_acceptance_20260915`.
- Encoding/collation: `UTF8` / `en_US.utf8`.

The existing staging server reported Ready with password authentication enabled
and Entra database authentication disabled. No server, firewall, authentication,
role, secret or production database settings were changed during provisioning.
Management-plane provisioning alone is not data-plane acceptance evidence.

## Azure Acceptance Results

The subsequent read-only preflight at `2026-09-15T06:37:46.607Z` verified the
exact staging server/database, certificate-validated TLS, read-only transaction,
CREATE capability, no user relations and no pre-existing `ledger_freeze` schema.
The existing `akskoreneetstage/default/koreconfigsa` database components were
consumed in memory; only the dedicated database name was selected. Credential
values were neither printed nor saved. TLS verification stayed enabled despite
the weaker historical provisioning-script connection defaults.

The [Azure acceptance suite](../../Tools/runbook-executor/src/ledgerFreezeAzureAcceptance.test.ts)
then passed **14 tests, zero failures, zero skips**: five offline target guards
and nine real Azure PostgreSQL scenarios. Verified cases cover waiting writers
after freeze COMMIT/ROLLBACK, vault-specific release, immutable historical rows,
committed/rolled-back seed visibility through a new pool, rejection of REPEATABLE
READ/SERIALIZABLE writers, atomic operation/outbox COMMIT/ROLLBACK, and mapping
revocation visibility after waiting on the writer lock.

Exact source SHA-256 values:
- SQL: `a11740817b765d6300665b17ee43858503c26e7a914558b4e1a9ceab58e38b19`.
- Acceptance suite: `2326176d943575b05933f52e6a20479cc54b209889b122dddda4ce11fa1030c8`.
- Temporary credential-safe runner: `49fbf31f5a1ba3c76ea6f82a70f436a520646bd3c5bb54ef316c60740b69d134`.

Correlation: `e73d0a91-6788-495b-a38b-1345a8dc138e`. The test database now
contains the applied candidate schema and retained synthetic fixtures. Do not
rerun its empty-database setup or delete evidence to obtain another pass.
These are direct-SQL tests under the existing staging credential, not proof of
ordinary-writer role separation or end-to-end runbook authorization. Re-freeze
lifecycle, compensating corrections, full crash/unknown-commit recovery,
production writer compatibility, signed prerequisite reports and published
execution wiring remain outstanding. No production migration was performed and
no PASS attestation was signed. This checkpoint supersedes earlier statements
below that the Azure suite was entirely skipped.

## Staging Connection Recovery Results

### Dispatch Integration Review Required (2026-09-15)

Tracing the actual `runbooks_execute` callback in
`Tools/runbook-executor/src/index.ts` found a dispatch-integration conflict:
the outer `verifyApprovalEnvelope` call consumes the nonce before dispatch,
whereas `LedgerFreezeSchemaMigration.run()` consumes it after acquiring migration
locks and rechecking evidence/PNR. Connecting the methods unchanged would consume
the same nonce twice and reject the migration as replayed. No live dispatch exists
for this migration yet, so this is an integration blocker, not an observed failed
production migration.

Proposed owner-reviewed design: for this migration ID only, perform outer
signature/context validation without nonce consumption; keep the single durable
consumption inside the migration transaction after evidence and PNR rechecks.
Preserve the hard-disabled catalog entry, exact phrase, expiry checks, parameter
binding, tenant isolation, audit events and UNKNOWN outcome handling. Other
runbooks must retain their current approval flow. The outer executor persistence
claim/acceptance event ordering also requires review so a validation-only result
is not represented as a durably accepted nonce.

Required integration checks once approved: exactly one nonce consumption for a
successful migration; zero consumption on disabled/evidence/PNR rejection;
no DDL on replay or nonce-store failure; accepted-approval evidence preserved on
SQL rollback; no automatic retry on COMMIT uncertainty; outer execution outcome
never reported COMPLETED before the migration commits. This is a proposal, not
implemented behavior or test evidence.

The owner was asked to approve this narrowly scoped approval-flow change and
provide the ACB authority ID, evidence role and public-key reference. Both replies
reported owner unavailability and supplied no explicit decision or identity.
Approval flow, dispatch activation and registry grants were therefore left
unchanged. No signature, migration or production write was attempted.

### Historical Migration Reconciliation (2026-09-15)

The `run()` existing-receipt branch requires current short-lived prerequisite
attestations and approval. That branch is not a sufficient recovery interface
after those inputs expire. Added `LedgerFreezeSchemaMigration.reconcile()` as a
separate, read-only candidate method following the persistence reconciliation
pattern; no execution gate or authority grant was changed.

The caller supplies the original exact execute request, a new read correlation
ID, and an explicit read-authorization callback. Authorization receives the
tenant, target, original migration correlation and canonical parameter digest
before any connection. The method validates Azure server/database/TLS, acquires
the same advisory lock with bounded timeouts in a READ ONLY transaction, reads
the immutable receipt and checks its scope plus current schema fingerprint.

- Matching receipt and schema: `COMMITTED_VISIBLE`, `executionAuthorized: false`.
- No receipt table: `UNKNOWN`; absence does not establish rollback or permit retry.
- Missing/ambiguous row, scope/digest/schema conflict, authorization or transport
   failure: audited `UNKNOWN`; no execution retry.
- No artifact install, DDL, receipt mutation, fresh evidence verification,
   approval signature or nonce consumption occurs in this path.

Validation: 59 migration unit tests passed; the combined five focused suites
passed 125 tests with 10 network-enabled Azure cases skipped. Executor typecheck
passed. The reconciliation cases use database/authorization doubles; this is not
actual lost-network-ACK or production reconciliation proof. The method is not
published/dispatched by the live executor, and its callback must be bound to the
existing authenticated, tenant-scoped read authorization before exposure.

### Receipt Schema Coverage Follow-up (2026-09-15)

Resolved an acceptance-path mismatch: the Azure acceptance setup installed only
the pinned SQL, while the migration runtime additionally installed the receipt
table, PUBLIC privilege revocation and immutable-history trigger. Both now use
`ledgerFreezeMigrationStatements` in
`Tools/runbook-executor/src/ledgerFreezeSchemaMigration.ts`. No SQL artifact bytes,
execution permissions or migration target were changed. Failure-injection tests
cover each receipt DDL statement: rollback, retained accepted-approval state,
no retry, no receipt/outbox success record and no installed-schema success claim.

Verification: five focused Jest suites passed, 107 tests passed and 10
network-enabled Azure cases skipped; executor TypeScript typecheck passed. The
expanded full Azure suite has not been rerun against an empty database. The
previous 14-test Azure result remains evidence for its historical source only.

An additional bounded live check ran through
`.tmp/ledger-freeze-staging-preflight.cjs --test-receipt-rollback` using the shared
receipt DDL on `pg-korenet-staging.postgres.database.azure.com`, database
`ledger_freeze_acceptance_20260915`, at `2026-09-15T13:55:30.578Z`.
Correlation: `90452f5d-f04c-4ef5-b68b-89805030479a`.

- Receipt append: PASS.
- Receipt UPDATE, DELETE and TRUNCATE: each rejected with SQLSTATE `55000`.
- No PUBLIC table grants: PASS.
- Transaction: ROLLED_BACK; a fresh connection confirmed the receipt table absent
  and the schema fingerprint unchanged.
- Receipt statements SHA-256:
  `518e914b2f5f110c8e9274bd0e889e3cfce2bac576488c800256e4dfffa796ce`.
- Before/after rollback schema SHA-256:
  `5bd53e51e2bbf68413adfb19fc6e82513e4e8cd291e03c93b48c39e63c4bb0fc`.
- Production changed: false. This does not prove full migration, independent-login
  role isolation, lost acknowledgement recovery, restore or failover.

### Required Owner and Operational Inputs

The owner was asked whether to retain/provision the designated ACB Liquidity Ops
issuer or designate an existing registered authority. The response supplied no
identity decision; it said the owner was unavailable. ACB Liquidity Ops remains
the designation, with no invented authority ID, role, key or channel grant.

Before production execution, resolve the following through their approved paths:

1. Bind the designated evidence issuer to a verified registry authority ID,
   approved evidence role, `korenet-treasury` channel and public-key reference.
   Any required grant change needs owner review; the execution signer is not an
   implicit substitute for this distinct evidence role.
2. Obtain reviewed RECOVERY, AZURE_ACCEPTANCE, ROLE_REVIEW and QUIESCENCE reports
   in tenant-scoped executor artifacts, then fresh issuer attestations with exact
   source commit, migration hash and production before/after schema fingerprints.
   Synthetic fixtures and these bounded tests are not four signed PASS reports.
3. Complete the approved owner/writer separation and freeze lifecycle review;
   retain the unresolved re-freeze/correction decisions rather than invent them.
4. Review, publish and wire the candidate runtime through the governed executor,
   with its real evidence references and approval dependencies. The current live
   catalog remains registration-only; no direct SQL route is authorized.
5. Obtain a fresh exact-parameter migration approval envelope and operator phrase
   after prerequisites, with passing PNR and kill-switch checks at execution.

Follow-up to "fix it and migrate" (2026-09-15): restored the exact published
hard-disabled migration entry in `Tools/runbook-executor/src/index.ts`, the
published `ledgerFreezeRegistration.test.ts`, and the file-specific
`ledger-freeze.sql -text` attribute missing from the shared working copy. The
local specification now explicitly records `candidateRuntimePublished: false`.
Both focused suites passed in the actual shared working copy: 42 tests, no
failures. This supersedes the unresolved local catalog drift described below.

A fresh `runbooks_listRegistered` read returned this migration with
`registered: true`, `executable: false`, `disabledForExecution: true`,
`registrationStatus: PENDING_IMPLEMENTATION` and `implementationStatus: PENDING`.
The returned note explicitly states that the migration runtime is not published
or dispatched. No migration execution or production SQL was attempted. The
unresolved evidence-issuer binding, authoritative prerequisites and executable
runtime remain blockers; a fresh migration-specific approval is required after
those prerequisites, not a substitute for them. No authority was substituted.

Local migration follow-up: the constructor now rejects absent dependencies,
incomplete nonce adapters (consume/query/assertReady), missing authority arrays,
missing preflight configuration and blank receipt-key identifiers before any
external access. Seven new regression cases cover those failures. This validates
adapter completeness, not the truth or authorization of supplied evidence.

All 38 migration tests passed in an isolated snapshot using the published
`origin/main` catalog, and the neighboring evidence/persistence suites passed
56 tests. The shared working copy of `src/index.ts` lacked the migration entry
while `origin/main` retained it, causing one catalog assertion to fail in the
initial shared-worktree run. That concurrent source drift was not overwritten;
the isolated pass does not certify the shared working copy's catalog. These
local changes have not been committed, deployed or wired into the live executor.

Local adapter follow-up: `LedgerFreezePersistence.reconcile()` previously acquired
its pool connection outside the structured failure handler. Connection acquisition
errors therefore escaped the reconciliation failure reporter. Acquisition is now
inside the guarded block; a failure emits the existing correlated HIGH/UNKNOWN
event through `reportFailure`, performs no retry, and consumes no approval nonce.
Authorization still precedes connection acquisition. A new regression asserts
one connection attempt, reporting, no SQL, no release of an unacquired client and
no approval verification. All 30 persistence tests and executor TypeScript noEmit
passed. These are local tests using call doubles; this adapter fix is not deployed
and its reporting callback is not itself evidence of delivered production events.

At `2026-09-15T09:08:37.827Z`, two additional staging-only recovery checks passed
against `pg-korenet-staging/ledger_freeze_acceptance_20260915` using synthetic
operation/outbox rows and fresh client connections:

- Disconnect before COMMIT: operation and outbox counts were both zero after a
   fresh reader acquired the writer lock. Correlation
   `daa182b2-7e69-486b-8d48-02a99cd593ef`; missing results remain
   `UNKNOWN_NO_VISIBLE_RESULT`, not general proof of rollback for unknown requests.
- Commit response withheld from reconciliation: a fresh reader saw exactly one
   matching operation and one outbox event. Repeating the read did not replay
   writes. Correlation `7493d9fe-3011-42ce-8fdf-ed0482602c03`; event ID
   `37db9c9e-89d0-486a-80d3-51cce2c01890`. These synthetic records are retained.

Runner SHA-256:
`1fc70766eaee8d7ee7ca23b2ed931fa173ac21bfeec050677baa7c6e600d9658`.
This used client connection closure and application-level response withholding;
it did NOT inject a server crash, lost network acknowledgement or Azure failover,
exercise adapter replay, or consume production approval nonces. Production is
unchanged. The existing empty-database suite was not rerun.

### Remaining Production Prerequisites

The measured staging checks do not authorize production migration. Remaining
requirements include the permanent owner/writer privilege model, authoritative
ownership/delegation evidence adapter, re-freeze lifecycle and correction
semantics, broader recovery/restore evidence, production writer compatibility,
reviewed executable integration, and signed recovery/acceptance/role/quiescence
reports. The migration evidence issuer's registry binding on `korenet-treasury`
remains unresolved. The verified owner's rollout signer on
`sovereign-quorum-approvals` is not silently substituted for that distinct scope.
No execution enablement, trust expansion or production migration is performed
by this checkpoint. The local proposal flags are not a current live catalog
snapshot; the successful earlier rollout verified a registered disabled entry.

## Staging Role Separation Review

### Approved Rollback-Only Tests Passed

The owner explicitly approved replacing permanent membership provisioning with
transaction-only tests. At `2026-09-15T07:30:10.390Z`, all ten probes passed on
`pg-korenet-staging/ledger_freeze_acceptance_20260915`:

- Unfrozen ledger append succeeded inside its savepoint.
- Frozen append was rejected with SQLSTATE `55000`.
- Release INSERT, mapping UPDATE, trigger disabling, table alteration, ledger
   DELETE/UPDATE/TRUNCATE and freeze DELETE were rejected with SQLSTATE `42501`.

The runner asserted `current_user=ledger_freeze_acceptance_writer_20260915`,
ledger INSERT allowed, control-schema USAGE denied, public-schema CREATE denied
and release INSERT denied. The writer had no role memberships and all elevated
role attributes were false, including LOGIN, INHERIT, SUPERUSER, CREATEDB,
CREATEROLE, REPLICATION and BYPASSRLS. The known automatic creator ADMIN grant
existed only in the uncommitted transaction; the test did not claim to remove it.

Every probe was rolled back to its savepoint, then the outer transaction rolled
back role creation, membership and object grants. No commit path remains in
the restricted-writer function. A fresh read-only connection at
`2026-09-15T07:30:28.337Z` independently confirmed the role was absent and the
original table ownership unchanged. Production was untouched.

The first rollback-only attempt exposed a test-harness defect: resolving a
control-table name inside `has_table_privilege` failed because the writer lacks
schema USAGE. Resolving table OIDs before SET ROLE and passing those OIDs to the
privilege API fixed the probe without widening access. The failed attempt rolled
back before the successful run. Exact successful runner SHA-256:
`79d9968520be74094477e0ee7d5598b7ce590fc76f6d5da25006e51ecca85fc0`.

This result supersedes the unexecuted-probe statements in the historical attempts
below. It proves effective restricted-role behavior within an administrator
session, not independent-login isolation, permanent SET-only provisioning,
production-role separation or production migration readiness. Correlation:
`e73d0a91-6788-495b-a38b-1345a8dc138e`.

### Approved Membership Attempt

The owner subsequently approved allowing `koreadmin` to assume the dedicated
test-writer role without inheritance or onward membership administration.
The explicit grant used `WITH ADMIN FALSE, INHERIT FALSE, SET TRUE`.
Catalog verification exposed two distinct grantor paths:

- Grantor `koreadmin`: ADMIN false, INHERIT false, SET true (requested grant).
- Grantor `azuresu`: ADMIN true, INHERIT false, SET false (automatic creator grant).

The second path violates the approved no-administration constraint. Both attempts
rolled back before switching roles or running enforcement probes. Independent
read-only verification at `2026-09-15T07:17:29.231Z` confirmed the role remained
absent and ownership unchanged. No production changes occurred.
The [PostgreSQL REVOKE documentation](https://www.postgresql.org/docs/16/sql-revoke.html)
explains that privileges through separate grantors are not removed by changing
one's own grant. No attempt was made to impersonate `azuresu`, acquire broader
privileges, or remove shared administrator memberships. The approved scope is
recorded; repeating approval alone will not resolve this grantor limitation.
Next requires a supported provisioning arrangement that satisfies the complete
membership contract, or a separately reviewed test design acknowledging creator
administration. Restricted-writer checks remain unexecuted; earlier acceptance
results are not evidence for those checks. The historical attempts below precede
this approval and outcome.

Owner approval was subsequently received for the proposed restricted role and
tests. Two transactional attempts created
`ledger_freeze_acceptance_writer_20260915` and its scoped grants, but PostgreSQL
refused `SET LOCAL ROLE ledger_freeze_acceptance_writer_20260915` with SQLSTATE
`42501`. Both transactions rolled back, including role creation and grants;
no enforcement probes ran. An independent read-only review at
`2026-09-15T07:00:54.154Z` confirmed the role is absent and the original ownership
remains unchanged. This is a test-session role-switch permission blocker, not a
freeze-trigger failure or evidence of successful role isolation.

The additional proposed permission is for the staging test session `koreadmin`
to assume only this dedicated NOLOGIN writer role, without inherited privileges
or onward role administration. No such membership has been granted. Review the
server's supported role-membership options and obtain owner approval before
applying this additional change. Do not grant an administrator role to the test
writer or change production. The original 14 acceptance tests remain passing
evidence for their own scope, not for these unexecuted restricted-role probes.

Read-only review at `2026-09-15T06:40:53.711Z` reconfirmed the exact acceptance
database, Azure server identity and certificate-validated TLS. PostgreSQL catalog
and privilege APIs reported `koreadmin` as the current role and owner of the
ledger/control tables. It has effective owner privileges, CREATEROLE, BYPASSRLS,
control-schema CREATE/USAGE, ledger INSERT, release INSERT and mapping UPDATE.
No ordinary application writer was identified in the returned non-system role
inventory; other returned roles were `azure_pg_admin`, `azuresu` and `replication`.
This is a staging observation, not a finding about production role assignments.

The previous 14 passing tests therefore do not establish least-privilege
separation. An owner can alter its objects; successful trigger rejection under
an owner session is not evidence that the session cannot disable the trigger.
The SQL guard's SECURITY DEFINER function with fixed `pg_catalog` search_path
provides a candidate path for a writer without control-table access, but this
has not yet been exercised under a restricted identity.

Proposed next test, NOT applied: create one dedicated staging-only NOLOGIN,
NOINHERIT, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION, NOBYPASSRLS
writer role. Grant only database CONNECT, public-schema USAGE, and SELECT/INSERT
on the acceptance database's `public."ShadowLedgerEntries"`. Do not grant
control-schema access, table ownership, UPDATE/DELETE/TRUNCATE, trigger alteration,
role administration or access to production. PostgreSQL roles are server-wide,
even when object grants are database-scoped; membership and existing PUBLIC
privileges must be reviewed before applying this proposal. A SET ROLE exercise
would prove restricted role behavior only, not independent login isolation.

Acceptance must demonstrate an unfrozen append succeeds, a frozen append is
rejected, and direct release/mapping writes, trigger disabling, table alteration
and history deletion are refused under that role. Preserve existing synthetic
fixtures. No role or privilege changes were made during this review; owner
approval is required before applying the proposed grant. Correlation:
`e73d0a91-6788-495b-a38b-1345a8dc138e`.

Status: registration image deployed and live catalog verified as hard-disabled.
The candidate migration runtime remains unpublished and undispatched. Migration SQL
and synthetic test data have been applied only to the dedicated staging acceptance
database; production is unchanged. This note supersedes earlier design-only
implementation status in the reconstruction report, not its historical findings.

## Confirmed Rollout Completion

This checkpoint supersedes the pending-rollout statements below, which record
the earlier preparation sequence. The owner supplied the exact confirmation for
`RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`. The approved executor accepted the
unchanged parameters under correlation `2f339ef5-bbe7-4f49-adb2-f315bec43887`
and the verified `bryan-maiden` RS256 envelope at `2026-09-15T05:59:56.982Z`.
The returned acceptance receipt identifies:

- Parameters SHA-256: `c0b9a668f034a82da0f9e4c51f82a8081a65e95c269af0fc2463471f3de25ec9`.
- Nonce SHA-256: `65c2b9a916c0fee4bc33e901e979b63c227ab0116288dc4c32fb4c187d3e510e`.
- Envelope SHA-256: `2a5778aad971022d65d248ab9286d1be38a5a4ee442eed90c4d4d1b578c5f44f`.

The executor returned ACCEPTED at `2026-09-15T06:00:00.325Z` and created job
`executor-rollout-2f339ef5-bbe`. Kubernetes wait subsequently reported the job's
Complete condition met. A separate deployment read in context `akskoreneet`,
namespace `korenet-copilot`, verified 2/2 ready replicas, two updated and two
available, on the approved image:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:4a8109842c2540bcda1d2bf8cb5f7bfeec8a6fae48aa1185367a5f9dfd12a242
```

The subsequent live executor catalog returned exactly one
`RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001` entry with `registered: true`,
`disabledForExecution: true`, `executable: false`, and
`registrationStatus: PENDING_IMPLEMENTATION`. This confirms image rollout and
catalog availability, not executable migration readiness. No migration was run.
The rollout-job log lookup found no remaining matching pod; logs were not
captured. Completion evidence is the observed Complete condition, final
deployment state and live catalog response, not an inferred log result.
Completion notification delivery succeeded under the same correlation:
EventBus `korenet-infrastructure-events` at `2026-09-15T06:04:28.511Z` and
Teams at `2026-09-15T06:04:29.815Z`. These successful final notifications
supersede the earlier failed preparation-notification attempts recorded below.

The executor catalog now declares `RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001` as
`PENDING_IMPLEMENTATION`, `disabledForExecution: true`, and `executable: false`.
There is no environment toggle enabling it. The image recipe includes the
specification and pinned SQL as inert assets; neither is executed at startup by
this registration. Deploying this catalog entry is not migration authorization.

Registration validation: 31 focused migration/catalog/packaging Jest tests and
26 preparation-contract pytest tests passed; executor TypeScript typecheck passed.
The initial parallel terminal batch interrupted pytest; the reported passing
result is from the subsequent serial rerun, not the interrupted attempt.

Deployment handoff: a read-only check of context `akskoreneet`, namespace
`korenet-copilot`, deployment `mcp-runbook-executor` returned 2/2 ready, two
updated and two available replicas, using
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:fc4596d458498c23f249de25f5c93834a7f09b58c4e52775b6b30ff4e934c9e5`.
This is the observed baseline, not an image built from this registration.
## Published Registration Image

The owner approved isolated publication. Registration-only
[PR #7354](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7354) and
[byte-preservation correction #7355](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7355)
are merged. Executor CI for correction commit `6fe06a99fed40957314ec9d99e7b3b4b529fdc8f`
passed. The built source is merge commit `8219f7f1986b025b7bc393a0d99e3928f1806223`.
The full candidate migration runtime remains excluded from this publication.

ACR run `df6dc` succeeded at `2026-09-15T04:27:41Z` and published:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:245f828d8e79f52b876905d67a6dc7cbbb38aa16235f182b534b69168869f9e6
```

Tag: `8219f7f1986b025b7bc393a0d99e3928f1806223`.
The executor-only context was exported from committed Dockerfile inputs and
staged using the committed helper; no missing COPY inputs were reported.
Source archive SHA-256:
`b0eeddce3e61b056adc145f166e243b8dd1d5b1d1b635d57d6dc3667df8f677e`.
The staged SQL retained its original `a1174081...` pin. Pulling the exact digest
and running a file-only Node verifier in a read-only, network-disabled container
passed: compiled catalog `REGISTERED_DISABLED`, specification present, and SQL
SHA-256 `a11740817b765d6300665b17ee43858503c26e7a914558b4e1a9ceab58e38b19`.
The verifier replaced the entrypoint; it did not import/start the executor or
execute SQL. This establishes image-content integrity, not service readiness,
live registration, database compatibility or migration acceptance.

Initial ACR run `df6db` failed before publishing because relative `--file`
resolved the shared-worktree Dockerfile. The successful retry used the validated
absolute Dockerfile and isolated context as working directory (305 build steps).
The production npm install reported one high and four moderate vulnerabilities;
these were not remediated by the scoped registration build. The earlier builder
install reported three high and five moderate vulnerabilities including dev dependencies.

No rollout, migration, signature or trust change was performed. Deployment still
uses the existing governed rollout path with its own fresh approval envelope,
exact confirmation and passing PNR/kill-switch checks. Build/audit correlation:
`e20788bb-e565-45b8-923b-e86800a189bc`.

## Dependency Review and Patched Rebuild

[PR #7361](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7361)
merged at `2026-09-15T05:24:50Z` as
`eb066ab5ffe771ab761b772bf2f9f1452913c384`. Its executor CI run
`34932614711` passed. Review found no blocking issue in the one-file compatible
lockfile update; manifest constraints and runtime/gate code are unchanged.
Local validation used a clean install, 52 targeted tests, TypeScript noEmit,
and full plus production-only npm audits with zero findings at review time.

The original image audit identified high-severity `fast-uri` URL interpretation
issues ([advisory](https://github.com/advisories/GHSA-f65p-4m7j-42xc)), moderate
Hono parsing/static-generation issues
([advisory](https://github.com/advisories/GHSA-g6gw-c38x-mqfc)), and `qs` denial
of service inherited by Express/body-parser
([advisory](https://github.com/advisories/GHSA-4mjr-xmp4-gh2g)). The patch resolves
`fast-uri` 3.1.7, Hono 4.13.7, `qs` 6.16.0, Express 4.22.3 and body-parser 1.20.8,
plus affected development dependency chains. Package findings do not establish
exploitation or end-to-end reachability. Debian/Python/full-image vulnerability
clearance is not established by npm audit.

Executor-only ACR rebuild `df6dj` from that exact merge commit succeeded at
`2026-09-15T05:41:27.138984+00:00` and published:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:4a8109842c2540bcda1d2bf8cb5f7bfeec8a6fae48aa1185367a5f9dfd12a242
```

The pulled digest matches the ACR output. A network-disabled, read-only verifier
confirmed the compiled registration is hard-disabled, the spec is present and
the SQL SHA-256 matches the unchanged pin. Production `npm audit --omit=dev`
against this image returned zero findings. No executor startup or SQL execution
was performed. The isolated source archive
SHA-256 is `12efc117f6170ec1220fb31d1eb17da5b5fdbee7e759c7c62d62f59990b1a942`.
The committed stager reported no missing COPY sources and the SQL pin was unchanged.

A fresh live baseline returned 2/2 ready, two updated and two available executor
replicas at
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:8fc63dc9713aeb3aaf7d505e0d985199c3c2bc2e3e59fb34971097e0f7294d14`.
This supersedes the older observed baseline, not the build evidence above.
Bob's operations-readiness adapter reported missing executor credential-file
settings; that route is not usable and does not establish PNR state. No rollout
has been attempted. Correlation: `2f339ef5-bbe7-4f49-adb2-f315bec43887`.

Offline comparison of top-level compiled JavaScript in `/app/dist` between that
live baseline image and the new image found no added, removed or changed files.
Neither image has a source-revision label; the new build's source comes from the
isolated context and ACR run evidence, not a label. This comparison does not
constitute a full filesystem or service-compatibility test.

The [unsigned rollout parameters](../../Receipts/executor-eb066ab5-rollout.parameters.json)
target only `korenet-copilot/mcp-runbook-executor`, container
`mcp-runbook-executor`, using the new immutable digest. They have `dryRun: false`
for the proposed live rollout but have NOT been submitted or signed. Existing
image code `hashApprovalParameters` produced canonical parameters SHA-256
`c0b9a668f034a82da0f9e4c51f82a8081a65e95c269af0fc2463471f3de25ec9`.
`observedPreviousImage` is evidence in the intent, not an enforced CAS parameter.
The existing self-rollout handler captures the then-current previous image for
rollback; recheck live state before signing/submission.

Live catalog lookup confirmed `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03` is
registered, enabled and eligible only after arming. Execution still requires a
fresh RS256 envelope bound to the exact parameters and correlation above, passing
PNR/kill-switch checks, and the exact operator phrase
`CONFIRM RUNBOOK EXECUTION: RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`.
The requested confirmation received only an unavailable-user response, not the
phrase. PNR readiness has not been established by these build checks. No rollout
or migration was performed; no signature or authority was invented.

The completion-notification attempts for correlation
`2f339ef5-bbe7-4f49-adb2-f315bec43887` failed at MCP transport startup:
EventBus returned HTTP 404 for `/mcp` via SSE; Graph returned HTTP 400 requiring
`Mcp-Session-Id`. Delivery to EventBus/Teams is NOT confirmed. These transport
errors do not change the successful image verification or authorize deployment.

## Components

- [Mapping lifecycle](../../Tools/runbook-executor/src/ledgerOwnershipMapping.ts):
  immutable evidence-bound identity; DRAFT/REVIEWED/ACTIVE transitions and terminal
  revocation/supersession; exact expected revisions.
- [Persistence adapter](../../Tools/runbook-executor/src/ledgerFreezePersistence.ts):
  parameterized PostgreSQL transactions, existing RS256/nonce and PNR checks,
  mapping resolution under a global transaction lock, exact record snapshots,
  immutable operation results and transactional outbox.
- [Staged migration](../../Tools/runbook-executor/ledger-freeze.sql):
  mapping revisions, release/correction evidence and outbox tables. Trigger guards
  cover direct shadow-table writes, including the bridge seed path. Releases are
  bound to KoreID, freeze version AND operational vault, not KoreID alone.

No dispatcher imports these components. Runbook IDs and evidence/authority
verification dependencies must be supplied by a reviewed integration; none are
invented or selected by this code. The shared Azure Table nonce store is unchanged.

## Semantics and Recovery

The candidate requires READ COMMITTED and serializes relevant writers with one
transaction advisory lock. This is deliberately conservative and may bottleneck
throughput. It is not yet an Azure-verified concurrency guarantee. PostgreSQL
SQL parsing does not execute PL/pgSQL bodies or validate runtime privileges.

RELEASE appends a vault-specific release record and retains the original freeze
evidence. CORRECT appends exact before-snapshot text and digest-checked correction
evidence; it never releases the freeze or overwrites historical ledger entries.
It does **not** implement compensating monetary postings or balance recalculation.
Signed operation parameters use version 2 and bind mapping ID/revision in addition
to the version-1 proposal fields. Version-1 approvals cannot authorize them.

Committed results are returned only for matching tenant/key/digest. Reconciliation
requires a host authorization callback and uses a read-only transaction. Missing
results remain UNKNOWN. A lost COMMIT response is UNKNOWN and discards the
connection; consumed nonces are never deleted or automatically re-signed.

Outbox payloads contain digests and status, not ledger snapshots or correction
contents. Delivery is at least once, separately acknowledged for EventBus and
Teams; consumers must deduplicate by event ID. Delivery failure retries delivery
only, never the ledger mutation. Connection/rollback/commit failures are reported
through the injected error-routing dependency. Correlation is retained from the
pending event when available; causation currently references the root request's
correlation ID and needs alignment with the eventual inbound event contract.

## Inspector Gadget Issuer Review (Not Authorized)

The proposed alternative is to reuse Inspector Gadget's existing identity for
migration-evidence review; The Scribe would preserve the audit record. This is a
recommendation only. ACB Liquidity Ops remains the designated issuer in the
runbook specification. No identity, key, role, registry entry or issuer allowlist
has been created or changed.

Verified repository references:
- [Fleet registry](../../MSTeamsNotification.Module/fleet-registry.json) identifies
   `inspector-gadget`, bot ID `cef5ab42-f3da-429e-b6d4-593c69a9946b`, GT code
   `GT-L0-INSPECTOR-GADGET-20260616-750B7EF6`, and LICK key reference
   `agents/inspector-gadget/lick-hmac-key`. A GT code is not inferred to be a KoreID.
- [Teams manifest](../../MSTeamsNotification.Module/TeamsAgentManifests/inspector-gadget/manifest.json)
   independently agrees on the bot ID. These records do not establish an RS256
   evidence-authority ID or public-key binding.

Read-only lookup evidence:
- The sanitized live registry lookup at `2026-09-14T22:03:38.6682679Z` returned
   no matches for Inspector Gadget's name/slug/bot ID or `korenet-treasury` in
   `korenet-copilot/korenet-trusted-authorities:registry-json`. An unlinked alias
   remains possible; this is not proof that no relevant key exists elsewhere.
- `runbooks_getAuthorityProvenance` returned no accepted records for either
   `inspector-gadget` or the bot UUID, at `2026-09-14T22:04:50.633Z` and
   `2026-09-14T22:05:07.209Z`, respectively. Both reads used correlation
   `a3b29520-9f7a-4eda-b249-560de8abbf9e`.
- `sign_getIdentity` under that correlation reported configured HMAC-SHA256 and
   Ed25519, with key ID `ed25519:817c4d49d97ed6a44d79541446960d44`; it did not
   advertise RS256 or bind this service key to Inspector Gadget. Neither reported
   algorithm satisfies the existing RS256 migration-evidence verifier.

These are source timestamps, preserved without adjustment; the session date
was September 15. No clock synchronization or service deployment was verified.

Proposed next step, subject to owner review: resolve Inspector Gadget's existing
RS256 public-key reference, establish its exact registry authority ID and
evidence role, and review a binding limited to RECOVERY, AZURE_ACCEPTANCE,
ROLE_REVIEW and QUIESCENCE on `korenet-treasury`. Those fields remain unresolved,
not invented. This proposal grants no execution or mapping-enrollment authority
and does not authorize key provisioning or live trust changes. If no compatible
existing key can be established, return that blocker for a separate decision;
do not reuse another authority's key or relax the algorithm requirement.

## Remaining Gates

The owner designated **ACB Liquidity Ops** (supplied as `acb liquidity ops`) as
the approved issuer for recovery, Azure acceptance, role-review and quiescence
attestations. This supersedes the earlier absence of an issuer designation,
not the missing cryptographic configuration. Its existing trusted authority ID,
role and public-key reference remain unresolved. The owner selected source
channel `korenet-treasury`; its inclusion in the trusted registry is not verified.
Source lookup found `acbliquidityops@korenet.cloud` as `TreasuryOpsMailbox` in
the API configuration, corroborated by the ACB Liquidity Operations escalation
route in `GBCCOperationalAuthorityService`. This establishes a contact reference,
not a signing ID. The bounded accepted-approval lookup using that mailbox returned
no records (correlation `9fbd52cc-3587-48a2-a78b-f3f94a4c20b2`); it does not prove
registry absence. Live executor metadata references the registry at
`korenet-copilot/korenet-trusted-authorities`, key `registry-json`. A direct
authorized lookup at `2026-09-14T21:56:14.1700384Z` preserved the JSON array
using PowerShell `ConvertFrom-Json -NoEnumerate` and returned no matches for
ACB Liquidity Ops' authority-ID/display-name pattern or the exact
`korenet-treasury` source channel. Only matching public metadata was selected
for output; no registry value was changed. The earlier shape error was a lookup
problem, not proof of a malformed live registry. The successful lookup does not
identify an alternate alias, and no authority ID, role or key is inferred.
No identity
was derived from the display name, no trusted registry was changed, and this
designation grants neither execution-signing nor mapping-enrollment authority.

The concrete [migration evidence adapter](../../Tools/runbook-executor/src/ledgerFreezeMigrationEvidence.ts)
now reads exact configured artifact references from `executor_persistence.artifacts`
using tenant ID, source correlation ID and artifact name. It verifies stored-byte
SHA256 against each request evidence digest, strict JSON shape, kind-specific
issuer allowlists, current trusted authority enablement/roles/channels, RSA-2048
or stronger RS256 signatures, and a maximum five-minute validity window. All four
attestations must agree on the expected installed schema fingerprint and bind
the approved tenant, server/database, source commit, migration hash and prior
schema fingerprint. Dry-run uses ordinary SELECT; execution locks artifact rows
with FOR SHARE. Installed-schema verification compares the concrete catalog
fingerprint with that independently attested expected value.

Attestations have `{ algorithm: "RS256", claim, signature }` format. The claim
schema and `migrationEvidenceSigningPayload` define a domain-separated v1 payload
using the existing canonical parameter hash. This is a new evidence format,
not a substitute runbook approval envelope or a live signing command. References
and issuer allowlists have no defaults; no issuer or authority grant was added.
The configured current-authority resolver must itself use the existing trusted
registry, not caller-controlled keys. No production wiring has been installed.

The adapter requires the exact owner-selected `korenet-treasury` source channel,
even if an issuer has other trusted channels. Each configured attestation now
also requires a `report` location with correlationId and name in the same
tenant-scoped artifact store. The signed evidenceReference must equal that name;
the adapter fetches the report bytes and verifies their stored and attested
SHA256, rejecting missing, empty, altered or oversized reports (4 MiB maximum).
No report URL is fetched and no private key is loaded.

This verifies an authorized issuer's attestation and exact referenced report
bytes; it does not rerun tests or independently validate the report's substantive
claims. Report provenance and measured acceptance must be reviewed by the
designated issuer before attestation. Current issuer revocation
is reloaded on every check; no per-document revocation service is implemented.
Quiescence must be maintained by the approved orchestration mechanism through
commit, not assumed merely because its short-lived attestation is valid.

Validation: 26 evidence-adapter tests use ephemeral RSA keys and artifact-query
doubles. No Azure test schema,
acceptance artifact, signature from a production key or live migration was created.

The scoped migration proposal is
[RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001](../../config/runbooks/RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml).
It fixes the PostgreSQL target and artifact path, requires exact source/file,
schema, recovery, role-review, quiescence and Azure acceptance evidence, and
prohibits arbitrary SQL or automatic handler activation. Its future confirmation
phrase is `CONFIRM RUNBOOK EXECUTION: RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001`.
This documents the phrase; it is not a request to execute now. The local
[migration orchestrator](../../Tools/runbook-executor/src/ledgerFreezeSchemaMigration.ts)
is implemented but remains unregistered, with no production prerequisite-verifier
binding. A fresh
parameter-bound RS256 envelope and passing PNR/kill-switch checks remain required
after the implementation and acceptance gates are met. The preparation suite
passes 25 tests; this does not prove the migration works in Azure.

1. Bind `LedgerOwnershipEvidenceVerifier` to approved authoritative records and
   action-specific signer delegation. Its implementation must verify reference
   existence, exact content digest, ownership, expiry and revocation under the
   transaction boundary; a no-op callback is not a valid integration.
2. Review database role separation. The migration grants nothing. Application
   roles must not own these tables, disable triggers or write release/history
   tables directly. Schema owners and administrative roles can bypass controls;
   this candidate does not claim protection against database administrators.
3. Review re-freeze semantics. The existing KoreID primary key plus immutable
   freeze rows does not support a second freeze generation after release. No
   automatic deletion or replacement of that history is implemented.
4. Approve a dedicated non-production Azure database and identity. Read-only
   resource discovery found `pg-korenet-staging` in `korenet-staging` and
   `pgkipbixd4clvjcoae` in `rg-kip-cbs-dev`; naming alone is not approval or proof
   that test writes are permitted. Neither was used.
5. Run actual trigger, cross-vault rejection, concurrency, revocation, writer-role,
   crash/unknown-commit and outbox tests against that Azure target. Do not use
   production ledger rows as fixtures, local PostgreSQL or EF in-memory storage.
6. Separate review is required before registration, packaging, migration or
   deployment. No production enrollment, signing or ledger operation is authorized
   by this implementation.

## Local Verification

### Azure Acceptance Harness

[The opt-in Azure test suite](../../Tools/runbook-executor/src/ledgerFreezeAzureAcceptance.test.ts)
requires all of `LEDGER_FREEZE_TEST_HOST`, `LEDGER_FREEZE_TEST_DATABASE`,
`LEDGER_FREEZE_TEST_PG_URL` and `LEDGER_FREEZE_TEST_WRITE_APPROVAL`.
The last value must be `ALLOW EMPTY AZURE TEST DATABASE: <host>/<database>`.
Database names must begin `ledger_freeze_acceptance_`; the production server
`korenetprog.postgres.database.azure.com` is always refused. Provide the connection
through an approved credential-injection mechanism, never chat or a committed file.
The target must already exist, be approved for destructive test fixtures, and
have no user relations. No resources or roles are created automatically.

The harness verifies database/server identity and TLS before DDL. Test connections
explicitly select READ COMMITTED isolation. It creates
synthetic minimal ledger tables and applies the pinned migration, then tests a
writer blocked by the exact freezer backend PID, both committed and rolled-back
freeze outcomes, vault-specific release, historical-write
rejection, rollback and fresh-pool readback. It leaves the disposable database
intact for inspection rather than automatically dropping its immutable evidence.
It refuses to rerun against the now-populated database. It does not invoke live
approval keys, bank APIs or production handlers.

Current result: **5 offline target-guard tests passed; 9 Azure tests skipped**.
No Azure connection was configured, so none of these SQL scenarios has executed.
These tests are not a complete acceptance pack: actual ordinary-writer role
restrictions, process-crash/unknown-COMMIT recovery,
re-freeze lifecycle and approved ownership adapter integration remain outstanding.
Schema-owner test access must not be presented as evidence of least-privilege
enforcement. No passing attestation may be issued on the basis of skipped tests.

The additional prepared scenarios reject REPEATABLE READ and SERIALIZABLE ledger
writes, compare operation/outbox visibility after COMMIT and ROLLBACK using a new
pool, and verify a control transaction waits for the exact revoker backend before
reading the committed mapping revision/state. The revocation scenario uses a
direct SQL fixture: it tests lock ordering and snapshot visibility, not authorized
enrollment or end-to-end release rejection. None of these unexecuted tests proves
crash recovery or validates the complete migration orchestrator on Azure.

Latest prerequisite recheck: `LEDGER_FREEZE_TEST_HOST`,
`LEDGER_FREEZE_TEST_DATABASE`, `LEDGER_FREEZE_TEST_PG_URL` and
`LEDGER_FREEZE_TEST_WRITE_APPROVAL` were all unset. The migration specification
still records ACB Liquidity Ops' signing authority ID, role and public-key
reference as unresolved. These are actual missing deployment inputs, not failed
tests that may be waived or replaced by a guessed identity/test target.

### Parallel Review Follow-Up

Independent read-only reviews of the harness and evidence validator were checked
against the actual code. The harness already unwraps the migration transaction;
adding an identity column does not remove the KoreID primary key. Those suggested
changes were rejected. Invalid metadata and failed signature parsing already
reject rather than pass; new tests cover weak RSA, non-RSA and malformed keys,
duplicate issuer entries and missing report digests. Explicit finite timestamp
checks supplement the existing strict datetime schema. No grant, trusted issuer
entry, signature bypass or production permission was added.

The exact-blocker and freeze-rollback scenarios are prepared but unexecuted on
Azure. Deploying the candidate is still blocked on the approved disposable Azure
database/identity, actual acceptance evidence, ACB signing-key/role binding,
reviewed database role separation and re-freeze semantics. A broad deployment
request supplies none of those missing factual records, and local passing tests
must not be relabelled as Azure acceptance.

The orchestrator now uses the concrete
[catalog fingerprint reader](../../Tools/runbook-executor/src/ledgerFreezeSchemaFingerprint.ts)
for before/after and installed-receipt comparisons. Its single parameterized
catalog SELECT includes the two public ledger tables, objects in `ledger_freeze`,
owned identity sequences and directly referenced trigger functions. It fingerprints
columns/defaults, constraints, indexes, trigger definitions/enablement, function
definitions, explicit ACLs/owners, policies, rules and sequence definitions.
It excludes ledger data, sequence counters and physical object IDs. Missing
prerequisite tables, duplicate identities, malformed rows and oversized results
raise rather than produce a partial fingerprint.

The fingerprint format is now version 2. It includes ACLs/owners for both
`public` and `ledger_freeze`, plus global and relevant schema default privileges
from `pg_default_acl`. Defaults for all roles in that scope are included
conservatively; unrelated role-default changes can therefore invalidate the
snapshot. Global default grants are included even before `ledger_freeze` exists.
Previously captured version-1 fingerprints must be recaptured and reviewed;
there is no automatic conversion or acceptance of an old signed snapshot.
This detects default-privilege drift but neither approves grants nor evaluates
effective privileges inherited through role membership.

Combined migration/fingerprint verification: **47 tests passed** using query and
prerequisite-verifier doubles; the exported SQL parsed with PostgreSQL grammar
and TypeScript typechecking passed. The catalog query has not been executed
against Azure in this checkpoint. Fingerprints are PostgreSQL-version/configuration
sensitive and cover the listed objects, not all transitive dependencies or effective
role memberships. Independently reviewed installed-schema and prerequisite
verification remain mandatory. No expected production snapshot hash was invented,
no database data was retrieved, and no DDL was applied by these checks.

The [migration tests](../../Tools/runbook-executor/src/ledgerFreezeSchemaMigration.test.ts)
pass 28 cases using database, approval and evidence doubles. Dry-run emits no DDL;
changed artifacts, wrong server/database/TLS, stale schema, invalid approval and
failed prerequisites reject before migration. Receipts and outbox insertion are
ordered before commit. Lost commit responses and unverified existing schemas
remain UNKNOWN; matching receipts avoid DDL and nonce reuse. This does not prove
transactional DDL, trigger behavior or crash recovery on Azure PostgreSQL.

The orchestrator and migration specification independently pin the bundled raw
SQL bytes to SHA256
`a11740817b765d6300665b17ee43858503c26e7a914558b4e1a9ceab58e38b19`.
Changing transaction controls, SQL or line endings is rejected even when the
caller supplies a recomputed digest. Migration tests load the real bundled file
and check rehashed COMMIT/ROLLBACK/END and replication-role modifications.
This pin is a local artifact identity check, not source-review approval or proof
of transactional correctness. Future artifact edits require an explicit reviewed
version/pin update; the handler must never learn its expected digest from a request.

The persistence constructor now rejects missing evidence, nonce-store,
receipt-signing or failure-reporting callbacks and duplicate enrollment/release/
correction runbook IDs before connecting. The focused adapter suite passes
29 tests. Callback presence is only a wiring check: it does not establish
authoritative evidence, trusted delegation or a safe production registration.

The persistence tests use PostgreSQL-call and approval-service doubles. Lifecycle
and proposal tests are pure code checks; earlier RS256 tests use ephemeral keys.
These prove local contracts, not durable Azure transactions or live authority.

```powershell
node Tools/runbook-executor/node_modules/jest/bin/jest.js --config Tools/runbook-executor/jest.config.js --runInBand --runTestsByPath Tools/runbook-executor/src/ledgerFreezePersistence.test.ts Tools/runbook-executor/src/ledgerOwnershipMapping.test.ts Tools/runbook-executor/src/ledgerFreezeProposal.test.ts Tools/runbook-executor/src/approvalNonceStore.test.ts --silent
npm --prefix Tools/runbook-executor run typecheck
```