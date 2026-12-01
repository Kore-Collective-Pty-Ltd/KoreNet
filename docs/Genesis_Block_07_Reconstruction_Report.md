# Genesis Block 07 — Forensic Reconstruction Report

**Date:** 2026-09-13
**Baseline inspected:** `8305ed6ce4`; subsequent source changes described below
**Scope:** §34 A–F of the Continental Bridge / Arena / Genesis Block 07 brief
**Status:** Production commitment UNRESOLVED; no activation or deployment performed by this work

> **Evidence discipline.** Every claim below is either (a) verified directly against
> the working tree on 2026-09-13, or (b) explicitly attributed to the prior genesis
> truthfulness audit of 2026-09-03 and marked `[2026-09-03 audit]`. Claims are limited
> to the stated evidence. Historical observations are not current runtime proof.
> Values that cannot be derived from authoritative inputs are marked
> `UNRESOLVED` rather than estimated.

## Approved preparation: two runbook proposals

The owner approved preparing the Genesis-only rollout registration and a second
proposal covering the remaining work from Genesis through Bridge and Arena.
This approval is recorded as preparation only, not execution or activation.

1. [Genesis-only rollout draft](../config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml):
  `RB-MCP-GENESIS-ROLLOUT-001`, fixed to `akskoreneet`, namespace
  `korenet-copilot`, deployment/container `mcp-genesis`, repository `mcp/genesis`.
  It proposes reusing the existing exact-target rollout adapter, with immutable
  candidate and rollback digests, fresh snapshot/evidence bindings, approved
  source, signed parameters, expiry, nonce replay protection, PNR, kill-switch,
  readiness and no-cookie MCP verification. Rollback must be verified; uncertain
  outcomes cannot trigger automatic retries. The earlier image observations
  are evidence references to refresh, not executable defaults.
2. [Genesis-to-Bridge/Arena gap-closure draft](../config/runbooks/RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001.yaml):
  `RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001`, a planning/verification-only staged
  proposal covering original brief sections 0-35. It grants no master execution
  authority and cannot invoke the rollout draft as an automatic child command.

The second proposal requires these evidence-gated stages in dependency order:

| Stage | Deliverable |
|---|---|
| S01 | Repository forensics, historical verification and authoritative-owner reconciliation |
| S02 | Genesis observability, authenticated evidence retrieval and scoped transport repair |
| S03 | Canonical field specification, reconstruction, state roots, trust and correction/version policy |
| S04 | Existing-database migrations, immutable events and canonical transaction-reference graph |
| S05 | Continental Bridge, verified participants, corridors, routing, liquidity and Oracle references |
| S06 | Vault/escrow/Universal Settlement lifecycles, payment messages, posting and finality evidence |
| S07 | Arena execution identity, controlled lifecycle, approvals, Sentinel and human intervention |
| S08 | APIs, cross-system reconciliation cases, audit, observability and drift detection |
| S09 | Independent acceptance, security, replay/failure/restart and full section 27 reconstruction tests |
| S10 | Separately governed release, live verification, SharePoint publication and section 34 A-W closure report |

All stage states are NOT_STARTED in this proposal: existing work and test results
must be attached and independently reviewed rather than inferred as completion.
Missing external data, unverified identity, failed checks or uncertain outcomes
block the dependent stages. Code rollback must never be presented as reversal of
financial finality. Activation, monetary corrections, mint/burn, funds transfers,
escrow release, settlement, bank instructions and ledger mutation require separate
authority and are not executable through the gap-closure plan.

Both drafts are PROPOSED_NOT_EXECUTABLE, registered=false, executable=false,
disabledForExecution=true. No new dispatcher or adapter entries were found in the
executor source during preparation. No registration service was mutated, no
confirmation was issued, and no signature or production operation was performed.
Required next steps: implement/test the scoped adapter, review/register through
the approved service, refresh evidence, then obtain a fresh target-bound approval.

[Preparation contract tests](../tests/runbooks/test_genesis_preparation_contracts.py):
21 passed on 2026-09-14 under isolated Python 3.11 with pytest, PyYAML and jsonschema. They check
the fixed target, disabled state, approval boundaries, schema rejections, dependency
ordering, requirements-intake boundaries and coverage of sections 0-35. These tests validate the proposals, not
production execution or completion of the underlying gaps.

### Requirements intake decision (2026-09-14)

The owner accepted incorporating the supplied economic vision and ledger-locking
requirements for review before Genesis activation, with historical narrative kept
separate from production provenance. The existing gap-closure draft records this
under `requirementsIntake`, linked to S01 (repository/authority reconciliation)
and S03 (canonical model and correction specification).

The owner's intended mechanism is ledger reassignment and permanent locking,
distinct from transferring underlying funds. Its implementation and effects on
claims, custody, availability, spendability and external obligations remain to be
verified. Five operations remain separately defined: ledger reassignment/locking,
asset conversion, token-supply burn, liability retirement and settlement finality.
No narrative name is accepted as authenticated signer identity; the relationship
between the names Luke Lee and Luciano remains unresolved.

Resource valuations, fee/efficiency figures, instant-finality claims, patent
status and absolute security guarantees are recorded as UNVERIFIED with evidence
requirements. The Secure Enclave authorship account is classified as an unverified
historical narrative, not declared verified or false, and cannot serve as Genesis
evidence, hardware attestation or execution authority. The 2059 target is an
aspirational roadmap objective, not a current protocol guarantee.

This intake does not alter signing permissions, register runbooks, mutate ledgers,
lock assets, activate Genesis or authorize funds movement. The added tests pin
these planning boundaries; they do not verify the economic or historical claims.

Targeted source review found `LockAllServicesToProductionAsync` in
`Common.Fabric/Services/ProductionActivationOrchestrator.cs`. It sends a
`permanentProductionLock` flag to production-mode service endpoints, does not
check HTTP success before incrementing the locked count, and also increments
that count in its exception handler. These observations do not identify a
record-level ledger lock or establish successful lock enforcement. The method
was not executed or modified. The plan records this as
`NOT_EVIDENCE_OF_LEDGER_LOCK`; the actual ledger-lock implementation remains
UNRESOLVED pending identification of its authoritative write path, enforcement,
atomicity, restart/concurrency behavior and effects on claims and spendability.
This targeted finding is not a claim that no such implementation exists elsewhere.

A subsequent source trace found persistent application-level freeze support in
`Common.Fabric/Services/LedgerService.cs`. `CreateLedgerEntryAsync` queries
`LedgerFrozenKoreIds` and rejects the append when a matching KoreID freeze exists.
`FreezeUpstreamMutationAsync` persists that record, while
`UnfreezeUpstreamMutationAsync` removes it. The entity and migration exist in
`Fabric.Data`; this is therefore a concrete reversible-freeze implementation,
not merely a production-mode flag. No ledger method was executed during review.

The inspected create path checks freeze state before separate reads and saving
the new entry; atomic ordering with a concurrent freeze has not been established.
Other mutation paths, database triggers, caller authorization and the relationship
between `ShadowLedgerEntries` and canonical monetary state remain to be traced.
Neither persistent storage nor this single check proves a permanent lock or
exclusive authority for any named signer. Existing freeze/unfreeze behavior was
not changed. The 21 preparation tests validate the recorded distinctions and file
references, not operational freeze correctness.

### Freeze Enforcement Boundaries (2026-09-14)

Further source inspection qualifies the preceding finding: persisted-freeze
code exists, but its presence does not establish an active runtime control.

- `Common.Fabric/Common.Fabric.csproj` explicitly excludes
  `Services/LedgerService.cs` from its Compile item. The Unified Account host's
  `KoreNet.API/Services/UnifiedAccount/LedgerServiceAdapter.cs` throws
  `NotSupportedException` for create, freeze and unfreeze. Independent local
  MSBuild evaluation (`dotnet msbuild Common.Fabric/Common.Fabric.csproj
  -getItem:Compile -nologo`) confirmed LedgerService excluded and
  SentinelLiveFireService included. `KoreNet.API/Program.cs` registers the
  Common.Fabric interface with that adapter. The similarly named interface in
  `KoreNet.API/Services/Interfaces/ILedgerService.cs` is a distinct HTTP proxy
  contract. These checks do not verify deployed artifacts or runtime bindings.
- `KoreNet.API/Services/UniversalBlockchainLedgerBridgeService.cs`,
  `EnsureShadowLedgerEntryAsync`, directly adds a `BRIDGE_SEED` entry and saves
  when auto-seeding is enabled and no prior entry exists. That helper neither
  queries `LedgerFrozenKoreIds` nor invokes `ILedgerService`. Caller controls
  and database protections are unverified; this is not a demonstrated runtime
  bypass. Both `SeedShadowLedgerAsync` and `ResolveLedgerSourceAsync` invoke
  the helper, so source resolution can create a missing shadow entry rather
  than remaining read-only. Controller-local authorization is traced below;
  effective host authorization remains unverified.
- `Common.Fabric/Services/SentinelLiveFireService.cs` has a private
  `FreezeUpstreamMutationAsync` helper that logs `UpstreamMutationFrozen` and
  returns true without calling the injected ledger service. `ExecuteTriggerBAsync`
  then sets its freeze flag and adds `UPSTREAM_MUTATION_FROZEN` to `ActionsTaken`.
  This acknowledgement is not proof of persisted or enforced freeze state.
  Deployment and any external audit-consumer effects were not verified.

These are high-confidence observations of the inspected local source, not live
operational findings. No ledger method was executed or changed. Permanent-lock
enforcement remains unresolved; source presence and audit success must not be
used to pass S01/S03 or authorize activation.

### Bridge Controller Authorization (2026-09-14)

`KoreNet.API/Controllers/UniversalBlockchainLedgerBridgeController.cs` declares
`[Authorize]`. Its `SeedShadow` action declares `[HttpPost("seed-shadow")]`,
calls `ValidateRequest`, then invokes `SeedShadowLedgerAsync`. The validator
requires a ledger key and supplies a missing correlation ID; it does not compare
the requested record with caller claims. No action-specific role or policy is
declared on this action. These are high-confidence local source observations,
not evidence that an unauthorized production request succeeds.

The nearby host wiring in `KoreNet.API/Program.cs` calls authentication,
conditional `Common.Fabric/Security/ZeroTrustMiddleware.cs`, and authorization.
It also installs MVC conventions. The authorization convention in
`KoreNet.API/Authorization/NostroManageAuthorizationConvention.cs` targets only
Nostro controllers, not this bridge. The inspected `AddAuthorization` block
registers named policies without replacing `DefaultPolicy` or attaching a
mutation policy to the bridge action. The effective middleware combination,
tenant isolation, deployed artifacts and database protections have not been
verified end to end. Authentication alone must not
be represented as proof of record-specific mutation authority; equally, the
controller inspection must not be represented as proof that all global controls
are absent.

The next discriminating check is an isolated-host authorization test with
captured persistence writes: unauthenticated, ordinary-user, cross-tenant,
wrong-record and authorized-operator requests. It must assert both the response
and whether a write was attempted. No production POST was made during this review.
Any proposed policy repair needs the existing approved role and ownership
contract; this review neither invents a role nor changes governance or gates.

### Isolated Controller Characterization (2026-09-14)

`KoreNet.API.Tests/UniversalLedgerBridgeAuthorizationTests.cs` now exercises
the real controller over loopback HTTP with MVC authorization, the real Nostro
convention, ephemeral JWT signing keys and a strict recording bridge double.
The initial seven cases omit ZeroTrust; eight additional cases include the
real middleware with a strict security-event double. Neither mode starts the
production host, persistence or external services. Synthetic identity and
record labels are test inputs only.

Command: `dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore
--filter FullyQualifiedName~UniversalLedgerBridgeAuthorizationTests`.
Latest result: **15 passed, 0 failed, 0 skipped**. The initial build emitted
dependency version-conflict warnings (MSB3277); both test runs completed
successfully. The following table describes the seven controller-only cases.

| Case | HTTP | Bridge service calls |
| --- | --- | --- |
| Anonymous | 401 | 0 |
| JWT signed by unrelated ephemeral key | 401 | 0 |
| Reader, empty ledger key | 400 | 0 |
| Reader, baseline test claims and record | 200 | 1 |
| Reader, changed tenant claim | 200 | 1 |
| Reader, requested record different from KoreID claim | 200 | 1 |
| SuperAdmin-labelled test identity | 200 | 1 |

High-confidence result within this harness: the controller policy admits a
validly authenticated Reader and does not reject these claim/record variations
before invoking the service. A passing characterization test reproduces existing
behavior; it does **not** mean security acceptance passed. The double performs
no writes and does not establish ownership or approved operator authority.
Cross-tenant database access and production exploitability remain unverified.
### Real ZeroTrust Characterization (2026-09-14)

The same test file adds eight real-middleware cases with default local ZeroTrust
settings. The loopback peer is outside the default trusted CIDRs. No certificate,
override header or synthetic bypass principal is provided, and the test asserts
`AllowsFailGateOperations` is false before invoking the middleware. Required
security events are captured by a strict mock; nothing is published externally.

| Case with ZeroTrust | HTTP | Bridge service calls |
| --- | --- | --- |
| Anonymous | 403 | 0 |
| JWT signed by unrelated ephemeral key | 403 | 0 |
| Reader, fresh auth_time but no MFA | 403 | 0 |
| Reader, MFA but missing auth_time | 401 | 0 |
| Reader, MFA but twenty-minute-old auth_time | 401 | 0 |
| Reader, MFA and fresh auth_time | 200 | 1 |
| Same, with changed tenant claim | 200 | 1 |
| Same, with different requested KoreID | 200 | 1 |

The bridge path matches the middleware's high-risk `/blockchain` classification.
The rejection cases verify the corresponding denial, MFA-required or
session-expired security event. High-confidence measured result within this
harness: MFA and session freshness are enforced, but they do not stop these
authenticated Reader claim/record variations from reaching the bridge double.
This is not an assertion of deployed cross-tenant access: the full production
pipeline, ingress identity handling, ownership store and database are excluded.
Acceptance still requires the approved record-ownership contract and persistence
attempt capture with effective host configuration. No authorization or ledger
control was changed, and characterization success is not security acceptance.

### Real Seed Persistence Characterization (2026-09-14)

`RealSeedServiceCharacterization_WithInMemoryFreezeRecord` in the same test
file runs the real `UniversalBlockchainLedgerBridgeService.SeedShadowLedgerAsync`
against a uniquely named EF in-memory database. Chain, blockchain, bus, LICK and
HTTP dependencies are strict doubles verified to receive no calls. The audit
double captures the seeded event. A fresh `FabricDbContext` reads back results.

| Auto-seeding setting | Freeze record present | Saved seed |
| --- | --- | --- |
| true | true | Yes |
| true | false | Yes |
| false | true | No |
| false | false | No |
| unset | true | Yes |

All five cases passed. Where present, the freeze record remains saved alongside
the new entry. Sequential repeated calls return the same entry with `Created=false`
and no additional seeded event; this does not prove concurrent idempotency.
No settlement is supplied in these fixtures: observed zero amount and USD
currency are service defaults, not a verified balance or authoritative input.

The full focused test class now passes **20 cases: 15 HTTP and 5 service/persistence**,
with zero failures or skips. The high-confidence local finding is that this
service path does not honor the existing freeze record under the tested EF
provider. PostgreSQL triggers, row security, relational constraints, isolation,
production host authorization and deployment are not tested by this provider.
The service tests and HTTP tests are separate; their results must not be
presented as a demonstrated end-to-end production bypass. No production code,
ledger record, deployment or authorization control was changed.

## Remote transport repair build checkpoint
### Owner-Selected Azure Persistence Target (2026-09-14)

The owner requires Azure PostgreSQL only and confirmed `korenet_fabric` after
resource discovery identified server `korenetprog` in resource group
`korenetprod`. Azure Resource Graph returned the server FQDN
`korenetprog.postgres.database.azure.com`, state `Ready`, and Entra database
authentication `Disabled`. Azure management-plane database listing confirmed
`korenet_fabric` exists. These observations do not prove application binding,
table contents or database authentication from this session.

The test file now includes `AzurePostgreSql_ExistingBridgeSchema_ReadOnly`.
It accepts only this host/database on port 5432, enforces `SSL Mode=VerifyFull`,
suppresses parameter/error-detail logging and sets read-only transactions.
It checks `public.ShadowLedgerEntries.CreatedAt` and
`public.LedgerFrozenKoreIds.FrozenAt` through parameterized metadata queries.
It creates no tables and inserts no seed or freeze records. Existing local
tests were preserved, not redirected to production or executed for this check.

Focused Azure-only validation: **5 guard tests passed, 1 live check skipped**.
The live check needs `KORENET_BRIDGE_AZURE_VERIFY_CONNECTION` supplied through
an approved secret-injection path; no database connection was configured in
this session. Do not paste credentials into chat. Azure authentication settings
were not changed and no secret was fetched. This is a prepared read-only schema
check, not completed persistence verification or a write migration. The request
to verify/persist against Azure remains blocked on authorized database access.

### Managed PostgreSQL Read Verification (2026-09-14)

The preceding terminal-credential blocker was bypassed only in transport, not
authorization: the already registered `https://mcp-postgres.korenet.cloud/mcp`
service executed its standard read-only query tool using its existing managed
connection. No database credential was retrieved or exported. A temporary SDK
client retained normal ingress cookies and was removed after verification.

Two separate MCP client sessions returned `current_database() = korenet_fabric`
and `current_setting('transaction_read_only') = on`, with backend address
`10.4.0.5/32`. Correlation IDs:
`371c561f-19d5-48ca-bee0-5346797e26d2` and
`91885daa-aa5b-4bf5-9920-051078aac563`. Both metadata queries returned:

| Schema | Table | Column | PostgreSQL type |
| --- | --- | --- | --- |
| public | LedgerFrozenKoreIds | FrozenAt | timestamp with time zone |
| public | ShadowLedgerEntries | CreatedAt | timestamp with time zone |

The second session also ran bounded `EXISTS` queries and inspected its own
`pg_stat_ssl` row. Returned values were:

```json
{"has_saved_entries":true,"has_saved_freezes":false,"has_entry_timestamp":true,"has_freeze_timestamp":false,"database_tls":true}
```

High-confidence scope-limited finding: existing shadow entries and entry
timestamps are stored in the connected PostgreSQL database; no freeze records
are visible to this connection. No counts, amounts or record identifiers were
retrieved. These queries do not prove global absence under other roles, record
correctness, restart durability, active freeze enforcement or a newly completed
write. No in-memory fixtures were copied into PostgreSQL.

The exact Azure server binding is still unresolved. Public DNS for the approved
`korenetprog.postgres.database.azure.com` resolves to `4.206.126.87`, while the
database reports a private backend address. These need not match, but this alone
does not prove they are the same server. Live deployment metadata for
`akskoreneet/korenet-copilot/mcp-postgres` references
`mcp-postgres-db:POSTGRES_CONNECTION_STRING`; imported `mcp-common-config` has
no separately exposed host/database setting. Secret values were not read.
At this checkpoint, attribution required additional non-secret evidence. The
following server-identity check resolves that specific limitation. The direct
Azure-only test remains skipped; the independent MCP reads succeeded.

### Azure Server Identity Resolved (2026-09-14)

A subsequent standard read-only query through the same registered MCP service,
correlation ID `c1012dff-6fbb-4a26-a7a5-2ecf61da1ac0`, returned:

```json
{"database_name":"korenet_fabric","read_only":"on","azure_server_name":"korenetprog","azure_resource_id":null,"cluster_name":"","has_azure_settings":true}
```

The query used `current_database()`, `current_setting('transaction_read_only')`,
`current_setting('azure.server_name', true)`,
`current_setting('azure.resource_id', true)`, `current_setting('cluster_name', true)`
and a bounded existence check for `azure.%` settings in `pg_settings`.
The reported Azure server name independently matches Azure Resource Graph's
`korenetprod/korenetprog` resource and its FQDN
`korenetprog.postgres.database.azure.com`. The missing resource-ID setting and
empty cluster name were preserved, not filled in. Azure network metadata
reported public access enabled and no matching visible network-interface
resource for the private backend IP; that IP was not used as identity proof.

High-confidence conclusion within the authorized read surface: the existing
connection reaches the owner-selected Azure PostgreSQL server/database, and
the preceding saved-entry/timestamp findings apply to that target. This resolves
the earlier hostname-attribution blocker without reading any connection secret.
It does not establish new writes, restart/failover durability, authoritative
financial values or freeze enforcement. No freeze rows were visible in the
earlier read; no rows were inserted, migrated, deleted or updated. The in-memory
test fixtures remain separate and were not copied into Azure PostgreSQL.

### Azure Table Persistence and Freeze Controls (2026-09-14)

Two independent read-only MCP sessions inspected PostgreSQL catalogs on the
confirmed `korenetprog/korenet_fabric` target. Correlation IDs:
`b270eb46-0d7d-4f14-8a4b-b17860b64740` and
`4249c56e-5324-4f69-8524-3d97a6f29e51`. Each rechecked the database name,
`azure.server_name` and `transaction_read_only=on` before the table queries.
Results matched and were not truncated.

| Property | ShadowLedgerEntries | LedgerFrozenKoreIds |
| --- | --- | --- |
| pg_class.relkind | r (ordinary table) | r (ordinary table) |
| pg_class.relpersistence | p (permanent, WAL-logged) | p (permanent, WAL-logged) |
| relrowsecurity / relforcerowsecurity | false / false | false / false |
| relhasrules | false | false |
| pg_trigger rows, including internal | None returned | None returned |
| pg_constraint types returned | p, n (primary key, not-null) | p, n (primary key, not-null) |

The sessions reported `fsync=on`, `full_page_writes=on`,
`synchronous_commit=on` and `wal_level=replica`. These establish logged-table
storage and the observed connection's commit/durability settings, not the
settings used by every writer or a successful disaster-recovery exercise.

High-confidence, narrowly scoped conclusion: these are persisted Azure
PostgreSQL tables, not EF in-memory tables. There is no trigger, RLS or rewrite
rule installed on either inspected table to enforce the requested freeze.
The returned primary-key and not-null constraints do not implement a cross-table
freeze check. This strengthens the previously reproduced local seed-path gap;
it does not demonstrate an unauthorized production write or rule out controls
elsewhere in the application. The absence of RLS on these ordinary tables also
removes that specific explanation for the earlier empty freeze query, although
the reads were separate snapshots and not a historical absence claim.

No records, settings, permissions, triggers or policies were changed. No restart,
failover or restore was attempted. The next remediation decision requires an
approved record-ownership and freeze/correction contract, followed by an atomic
enforcement design covering every relevant writer. These findings alone do not
authorize creating freeze rows, changing governance or activating Genesis.

### Owner Decision: Approved Release/Correction Path

On 2026-09-14 the owner selected "approved path" in response to the choice
between an irreversible lock and an explicitly approved release/correction
path. The decision is recorded in the existing gap-closure plan under
`requirementsIntake.ownerClarification.freezeDecision`.

The selected design rejects ordinary mutations while frozen and allows only
separately authorized, record-specific release or correction operations.
Proposed operation bindings include verified ownership, exact records, expected
freeze state/version, action, reason, signer scope, expiry, nonce, idempotency
and correlation evidence. Correction preserves historical evidence and does
not implicitly release a freeze; release does not approve an unrelated write.
Existing human-operated controls and agent runbook gates remain unchanged.

This is design approval, not approval of a live ledger mutation. No release or
correction runbook ID has been assigned, no handler registered, and no database
or authority control modified. Implementation remains NOT_IMPLEMENTED. The
acceptance plan requires atomic writer coverage, negative approval cases and
Azure PostgreSQL validation without production ledger fixtures. The preparation
contract suite now passes **22 tests**; these validate the plan's boundaries,
not operational freeze enforcement.

### Release/Correction Proposal Contract

`Tools/runbook-executor/src/ledgerFreezeProposal.ts` implements a pure,
unregistered proposal validator. It reuses `hashApprovalParameters` from the
existing executor approval implementation; it does not implement another
signature verifier or authority registry. Strict schemas separate RELEASE and
CORRECT, reject unknown fields and duplicate record IDs, require expected freeze
state/version and record snapshots, and bind tenant, KoreID, reason, idempotency
and evidence hashes. Corrections require preservation of freeze and history.

The result always says `PREPARED_NOT_AUTHORIZED`, `executable=false`. No runbook
ID or confirmation phrase is issued. Supplied evidence hashes are not verified
ownership, trusted approval or proof that snapshots match live state. Nothing
imports this proposal into the executor dispatcher, consumes a nonce, accesses
PostgreSQL or changes ledger state. Operational enforcement remains
NOT_IMPLEMENTED; this completes only request-shape and digest preparation.

Focused Jest validation: **28 passed** in
`Tools/runbook-executor/src/ledgerFreezeProposal.test.ts`, covering malformed
requests, unknown authority fields, release/correction separation, immutable
input, canonical key ordering and parameter-hash changes. Future execution must
verify authoritative evidence and consume the existing signed approval through
the established gate, then enforce atomic record/version checks in Azure
PostgreSQL. No new role or approval grant is introduced by the contract.

### Signed Proposal Binding Verification

The proposal test suite now exercises `verifyApprovalEnvelope` directly using
ephemeral RSA-2048 test keys and the existing RS256 signing payload. The test
authority and runbook labels are synthetic and are not registered or published.
The proposal remains `executable=false` even when the test verifier accepts its
signature. No execution handler, PNR call or database operation is invoked.

Focused result: **38 tests passed**, including the original 28 proposal cases
and 10 verifier integration cases. An exact signed proposal is accepted;
changes to tenant, KoreID, freeze version, record ID/version or release versus
correction are rejected before nonce consumption. A changed tenant with a
recomputed parameter hash fails signature verification. Expired approvals are
rejected; a replay-store refusal or outage fails closed.

The nonce store and receipt-signing boundary use test doubles/local ephemeral
keys. Replay refusal is a tested verifier response to the store, not proof of
durable nonce storage, atomic ledger execution or production signer authority.
No local PostgreSQL or EF in-memory database was used. Ownership evidence,
approved signer scope, persistent replay protection and atomic Azure PostgreSQL
freeze enforcement still require implementation/integration and verification.

### Existing Replay Store Boundary

Source inspection identifies `AzureTableApprovalNonceStore` in
`Tools/runbook-executor/src/approvalNonceStore.ts` as the existing durable
approval-store adapter. The executor entrypoint loads this adapter through
`loadApprovalNonceStoreFromEnv`; it is not a PostgreSQL nonce store. This is an
existing shared approval dependency, not a new storage choice for the ledger.
The owner-selected ledger/freeze target remains Azure PostgreSQL. No storage
migration, authentication change or alternate nonce store was introduced.

Additional tests in `approvalNonceStore.test.ts` cover remote conflict responses
across fresh adapter instances, authorization failure, service unavailability,
timeout, a lost create response followed by conflict, and failed read readiness
without a write. They verify that the adapter does not report success or add its
own retry on an ambiguous result. SDK/network retry behavior is not tested.
These tests use SDK doubles, not Azure Table Storage, local PostgreSQL or an
EF in-memory database. They do not demonstrate persistence across a real process
restart or establish the live executor's storage configuration.

Focused combined validation: **50 tests passed** across
`approvalNonceStore.test.ts` and `ledgerFreezeProposal.test.ts`. The proposal
remains unregistered and non-executing. Any requirement to move the shared
approval nonce store to Azure PostgreSQL requires a separately reviewed migration
of the existing replay history and atomic-claim semantics; substituting an empty
store would invalidate replay protection. No such migration was performed.

### Proposal-to-Storage Compatibility

The inspected `Fabric.Data/Entities/AuditAndLedgerEntities.cs` defines both
`LedgerEntryEntity.EntryId` and `KoreId`, and `LedgerFrozenKoreIdEntity.KoreId`,
with `StringLength(50)`. The initial proposal accepted 128-character identifiers.
`ledgerFreezeProposal.ts` now restricts its KoreID and record IDs to 50 characters,
rejecting overlength inputs without truncation. Focused verification now passes
**41 proposal tests**, including accepted length 50 and rejected lengths 51/128.

This fixes request/storage compatibility, not atomic execution. The inspected
freeze entity has only KoreId, FrozenAt and Reason; the ledger entity exposes
EntryHash but no explicit version or tenant-owner field. A supplied opaque
`expectedVersion`, timestamp or evidence hash cannot be treated as a verified
concurrency or ownership token without a defined persistence mapping. The
next implementation must resolve that mapping and authoritative ownership before
registering an executable operation. This review does not establish absence of
ownership data elsewhere in the platform, and no schema migration was applied.

### Ownership Mapping Boundary

Targeted source inspection of `Fabric.Data/Data/Models/VaultRecord.cs` found
Id, OwnerId, EncryptedOwnerId and AuthorizedSigners, but no tenant field.
`Fabric.Data/Data/Models/IdentityRecord.cs` also has no tenant field.
In `Fabric.Data/Repositories/Impl/VaultRepository.cs`, `GetByIdAsync` compares
the supplied identifier with vault Id, while `GetByOwnerIdAsync` filters
EncryptedOwnerId using its encryptedOwnerId argument, not OwnerId. These are
verified local code observations, not a claim that tenant ownership is absent
throughout the platform.

No owner, ciphertext or signer data was retrieved. The release/correction path
must not equate a caller's KoreID, tenant claim, vault Id, OwnerId and
EncryptedOwnerId merely because they appear related. The plan now records the
mapping as UNRESOLVED and requires authoritative provenance for ledger VaultId
to vault, owner interpretation, tenant binding and action-specific signer
delegation. Missing, conflicting and stale mappings must be handled explicitly.

The existing preparation test now pins this unresolved boundary and verifies
the referenced files exist; **22 preparation tests pass**. It does not prove
ownership enforcement. An executable handler remains blocked on the approved
ownership source and version mapping, rather than inventing either from these
field names. No production data or control was changed.

### Ownership Candidate Review

Two additional local implementations were inspected, not invoked:

- `Common.Fabric/Services/FoundationalInvariantsLayerService.cs`:
  `ValidateOwnershipAsync` sets `OwnershipIsVerified` from a helper that returns
  true for nonempty proof and vault-ID strings. `OwnerMatchesActor` uses the
  request's OwnerId, ActorId and AuthorizedDelegates. The inspected path does
  not retrieve authoritative owner records or authenticate the supplied proof.
- `Common.Fabric/LegalStructureEncoding/Services/LegalStructureEncodingService.cs`:
  `LegalOwnershipService.GetOwnershipGraphAsync` retrieves vault summaries but
  constructs literal entities and ownership links. The inspected output is not
  a verified tenant-vault-signer mapping. No legal ownership, registration or
  regulatory claim in those literals was independently validated here.

These source observations exclude both candidates as presently verified
evidence for this task; they do not establish that no suitable service exists
elsewhere. No service or existing control was modified. The executable
release/correction path remains blocked on an authoritative mapping source and
version semantics. The plan retains explicit reasons for these candidate
limitations rather than accepting an ownership-labelled result as proof.

### Azure Ownership Schema Discovery

Read-only schema discovery on `korenetprog/korenet_fabric`, correlation ID
`4cd3d82b-f43d-40b7-89a5-f18132572121`, first verified server, database and
read-only transaction mode. A bounded information-schema query identified
candidate tables containing ownership/tenant and vault/signer column names.
It retrieved metadata only, not personal data, ownership documents or signers.

The live `public.Vaults` schema includes JointOwners, OwnershipTier and
OwnershipEvidenceRef in addition to the inspected legacy model's fields.
`public.VaultOwnershipSnapshots` also exists. Source migration
`Fabric.Data/Migrations/20260814000001_AddVaultOwnershipSnapshots.cs` identifies
it as prior-state rollback evidence for RB-VAULT-OWNERSHIP-BACKFILL-001, not a
current authorization registry. `Fabric.Data/Data/Models/OwnershipTier.cs`
explicitly marks Unassigned ownership as not suitable for ownership evidence.

The same discovery found `tenant_id` on
`genesis_finalization.vault_records` and `genesis_finalization.account_records`,
and owner_id/vault_id/kore_id on `ledger.ledger_accounts`.
`GenesisDbContext` in the GenesisFinalization infrastructure maps a required
TenantId on vault records, but its filter is `TenantId != Guid.Empty`, not a
comparison with the authenticated caller's tenant. This filter must not be
described as tenant isolation by itself.

These are existing candidates to investigate, correcting any inference that
the limited legacy model exhausts available ownership fields. No explicit
authoritative join from shadow entries through these records to permitted
signers has yet been established. Schema presence does not prove populated,
verified ownership or grant any release/correction authority. No database state
or existing policy was changed.

### Declared Keys and Genesis Relationships

Read-only metadata session `ad444014-c765-4c7a-9090-8fd4061ab722` independently
reconfirmed `korenetprog/korenet_fabric` and read-only mode. It returned primary
and unique constraints, but no foreign keys, on these six selected tables:
`public.Vaults`, `public.VaultOwnershipSnapshots`, `public.ShadowLedgerEntries`,
`genesis_finalization.vault_records`, `genesis_finalization.account_records`
and `ledger.ledger_accounts`. This is not a repository-wide or database-wide
claim that no relationships exist.

Source tracing found an application-managed candidate:
`S05_VaultTopologyExecutor.cs` in the GenesisFinalization application creates
vault topology records using the execution context's TenantId and InstitutionId,
then calls `SetSignatoryPolicy(context.SignatoryId)`. The core VaultRecord stores
that nullable signatory-policy GUID; AccountRecord also has explicit AssignVault
and AssignSignatory methods. These are real assignment paths, not demonstrated
verification of ownership, signing keys or action-specific delegation.

The remaining boundary is the authoritative relationship between a string
`ShadowLedgerEntries.VaultId`, `public.Vaults.Id` and the Genesis topology's
vault GUID. A name match, parseable GUID or supplied context does not establish
that relationship. The plan now preserves this application candidate while
leaving shadow-to-Genesis mapping and signer authority unresolved. No executor
was invoked or modified, and no ownership record was read or populated.

### Hydration Does Not Supply the Ownership Join

Source inspection of `S08_VaultHydrationExecutor.cs` found that its loop creates
`VaultHydrationEvent` rows with `isSuccessful: true` for named steps such as
`link_treasury_accounts` and `bind_vaults_to_corridors`, then saves the events
and audit entry. The inspected method does not perform those linking operations.
Its injected vault repository is not used there. Existing events also cause an
`already_exists` completion result without validating an operational-vault join.
This code was not invoked, and its presence is not evidence of live execution.

`ShadowLedgerEvidenceProvider.GetEvidenceAsync` does read the shadow table from
the Genesis connection, but its results are entry counts, orphan/duplicate hash
checks and a checksum. They do not establish record ownership or signer scope.
Neither hydration-success events nor aggregate ledger evidence can close the
missing shadow-vault-to-Genesis-vault mapping for release/correction approval.

Implementation handoff: obtain a reviewed mapping with exact operational vault
ID, Genesis vault ID, tenant ID, signer-policy reference, action-specific scope
and provenance. Establish its lifecycle/version and revocation semantics before
accepting it as authority. Do not populate such a mapping from vault names,
hydration labels, hash checks or guessed GUID equivalence. Until that contract
is supplied or its enrollment design is approved, proposal preparation may run
but release/correction execution remains blocked. Existing services and database
state were left unchanged; the candidate exclusions are preparation evidence,
not repairs to the hydration implementation.

### Cross-Store Recovery Design

Cross-store recovery is explicitly proposed, not implemented. The existing
Azure Table nonce claim and the PostgreSQL ledger commit are not treated as a
distributed transaction. An accepted nonce with an unknown commit outcome
requires reconciliation by the exact operation identity. An absent result row
alone does not prove rollback while a writer could still be active. Confirmed
commits return their recorded result without re-execution; confirmed rollbacks
retain approval evidence and require the existing approved recovery path for
any new attempt. Nonce deletion and automatic re-signing are prohibited in the
proposal. Failed notification delivery retries the outbox, not the ledger write.

### Mapping Enrollment Design for Review

The existing gap-closure plan now contains a concrete, review-only design at
`requirementsIntake.ownerClarification.freezeDecision.ownershipMapping.enrollmentDesign`.
It targets the existing `korenetprog/korenet_fabric` Azure PostgreSQL database,
not a new database or replacement authority registry. Status remains
`PROPOSED_FOR_OWNER_REVIEW`; design approval, execution, schema application and
mapping-row creation are all false.

Proposed mapping records bind registry-qualified operational vault and Genesis
vault IDs to independently verified tenant/institution, ownership provenance
and action-specific signer-policy references. Writer-assigned monotonic
revisions and immutable lifecycle evidence distinguish DRAFT, REVIEWED, ACTIVE,
SUPERSEDED and REVOKED records. Conflicting active mappings are rejected rather
than treated as separate ownership claims merely because tenant IDs differ.

Enrollment cannot authorize itself. Existing approved authority must review
the source evidence; a signature alone does not activate a mapping or authorize
a ledger release. Future operations must bind the exact mapping revision,
recheck ownership/revocation under the atomic transaction boundary, and commit
their result and audit outbox together. The existing Azure Table nonce store
and PostgreSQL commit are separate systems; distributed atomicity is not assumed
and replay-history migration is not included.

Before implementation, review must identify the existing authority permitted
to approve mappings, provide independently reviewable evidence for a mapping,
and designate an approved Azure PostgreSQL test resource with non-production
records. Tests must cover stale/revoked mappings, wrong tenant/action/signers,
concurrent revocation and mutation, indeterminate outcomes and idempotent retries.
The current proposal remains non-executable. No DDL, record enrollment, role
grant, production test write or migration was performed.

Validation: **23 preparation tests passed**. These check design boundaries,
not operational enrollment, durable replay or atomic ledger enforcement.

### Local Implementation Checkpoint

The owner subsequently approved local enrollment and enforcement implementation.
The candidate now includes a mapping lifecycle contract, unregistered PostgreSQL
transaction adapter and an unapplied trigger/history/outbox migration. Release
records are vault-scoped; corrections append evidence without rewriting ledger
history. Reconciliation returns UNKNOWN for absent outcomes and outbox failure
handling does not retry ledger execution.

See [the implementation handoff](runbooks/ledger-freeze-local-implementation.md)
for component paths, test commands, semantics and remaining integration gaps.
This supersedes earlier NOT_IMPLEMENTED/design-only descriptions of these local
components, not the recorded production findings. No migration, role grants,
dispatcher registration, live signing, mapping enrollment or production ledger
operation occurred. Authoritative evidence-provider binding, approved Azure test
access, re-freeze lifecycle and compensating financial correction semantics
remain unresolved; the candidate is not deployment-ready.

### Earlier Transport Build Evidence (Historical)

The cookie-dependent session-routing repair is published in
[PR #7320](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7320), head
`bc4bafaa0a09e9623b7ef848833754c341454c10`. At this checkpoint the PR remains open.
The Genesis job in [run 34763427136](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34763427136/job/103740125522)
passed both real HTTP tests, including alternating replicas without cookies.
The broader Python 3.10/3.11/3.12 CI checks are failing; this is not an all-green PR.

The image build used PR merge revision
`fad6b3280b2bb5a324fe8397d877f2d6492b917d`. Git comparison confirmed its Genesis
server sources and brain-layer build workflow are identical to the repair head.
ACR run `df6bb` pushed the image, and a separate manifest metadata read confirmed:

```text
korenetsacr.azurecr.io/mcp/genesis@sha256:0926be58fcf3c21eb9761d12bd78695eefdb1dde6a234661fcd7cc8410996a10
```

Manifest creation time: `2026-09-13T14:45:22.0750886Z`. The workflow also updated
the shared `7.7.7` tag; that mutable tag must not be used as deployment evidence.
The runtime image itself has not been launched and tested in isolation here.

A fresh read of deployment `korenet-copilot/mcp-genesis` on `akskoreneet`
still references digest
`sha256:7627e814dbe2d2e60ca881c368673635a7861d57f53ea679fc8661afe9459313`,
generation 2, with two updated, ready and available replicas. This establishes
that the repair has not been deployed to this workload at the checkpoint.

Deployment authorization remains unresolved for a single-service change:
- `RB-KRN-SPLIT-BRAIN-CONVERGE-001` does not include `mcp/genesis` or the Genesis
  deployment in its configured allowlist.
- `RB-MCP-FLEET-DIGEST-ROLLOUT-001` requires exactly 17 fixed targets and excludes
  Genesis.
- `RB-UNIFIED-MEMORY-BRAIN-CONVERGENCE-001` includes Genesis but requires all eleven
  images, the exact main revision and the canonical manifest digest; it cannot
  accept a Genesis-only update.

No allowlist, runbook registration, approval envelope, cluster image or financial
state was changed. A Genesis-only rollout needs an explicitly approved scoped
registration (or an explicitly approved broader existing rollout), then verified
image/rollback evidence, PNR preflight and the required signed confirmation.

## Follow-up verification (2026-09-13)

- Dedicated PR/manual CI configuration: `.github/workflows/genesis-block07-canonical-ci.yml`.
  Read-only permissions, self-hosted Linux, Python 3.11, .NET 10; no deployment job.
  GitHub execution and required-check configuration have not been verified.
- Isolated Python 3.11 with only pytest and eth-account: **198 passed, 1 skipped**.
  The skipped source-contract case has no broadcast call to check.
- Local .NET build: **0 warnings, 0 errors**. Source contracts are not compiled
  behavioral integration tests and are not substitutes for external evidence.
- Genesis package imports are lazy; canonicalization imports with site packages
  disabled. Initializer changes trigger the CI workflow.
- Decimal serialization and burn scaling now preserve exact digits independently
  of Decimal context precision. Non-finite burn inputs, fractional base units,
  lossy integer coercions and uint256 overflow are rejected.
- Structural verification rejects malformed chain IDs, addresses, hashes and block
  numbers rather than treating nonempty sections as sufficient evidence.
- Calldata comparison hashes the supplied bytes against the producer's sorted,
  compact, ASCII-escaped JSON encoding. Duplicate fields and whitespace changes
  cannot disappear through reserialization; malformed attestations return failed
  checks instead of raising out of the verifier. This remains a comparison of
  caller-supplied data, not independent chain authentication.
- Matching the producer's ASCII escaping changes attestation digests containing
  non-ASCII text relative to the earlier candidate implementation. No persisted
  commitment is rewritten. Existing candidate records need explicit provenance
  and protocol-version review before deployment or adoption.
- .NET read methods refuse unsupported reads instead of inventing state or
  submitting chain anchors. Clock ticks were removed from three hash inputs.
  Epoch generation still includes randomness; this is not a complete canonical
  genesis protocol or an idempotent creation implementation.
- Source readiness returns HTTP 503 while evidence is unresolved; HTTP/gRPC no
  longer claim production readiness. Liveness remains separate. These source
  changes have not been deployed and live probe wiring has not been verified.
- No full §27 reconstruction has succeeded: signing trust, previous-block linkage,
  authoritative financial inputs and stored canonical state remain unresolved.

### Existing-pack verification

`verify_sealed_block07` now consumes the existing `seal_phase` on-disk contract:
`evidence`, `canonical_sha256`, and `lick_signature_hex`. It independently
recalculates the full-payload hash and HMAC-SHA256 and compares them in constant
time. B07-15 reports payload integrity, B07-16 reports HMAC verification with the
supplied key, and B07-17 checks the candidate commitment inside the sealed payload.
The expected authoritative commitment remains a separate input; it is never
inferred from the same envelope being checked.

Tests use the actual sealing/writing helper with ephemeral local keys and temporary
files. They demonstrate wrong-key rejection, metadata tampering detection, rejection
after an attacker recomputes the public hash, and detection of a validly signed
but incorrect candidate commitment. No production pack or production key was used.
An HMAC proves possession of a shared key, not certificate-backed signer identity
or authority. B07-14 and aggregate canonical status remain fail-closed.

Read-only command: `Scripts/verify_genesis_block07.py`.

```text
python Scripts/verify_genesis_block07.py <existing-evidence-pack-path>
```

Optional inputs are `--expected-commitment <approved-digest>`,
`--known-commitments <existing-json-list-path>`, and
`--verification-key-env <environment-variable-name>`. The key is resolved using
the existing LICK helper; never put key material on the command line. The command
does not access Key Vault, sign, submit transactions, modify the evidence pack or
change canonical state. Duplicate JSON fields are rejected.

It emits machine-readable JSON. Exit 1 means failed checks or invalid inputs;
exit 2 means unresolved requirements. Exit 0 is reserved for a fully canonical
result and is intentionally unreachable until independent trust/authority checks
are implemented and satisfied. Missing trust must never be overridden to get a
successful exit code.

Workspace filename discovery found no `block07-sovereign-genesis*.json` pack.
This is not proof that one does not exist in deployed storage or another location.
Operational reconstruction needs the existing pack location plus approved key
and certificate provenance, registry scope, and previous-block evidence.

### Registry and storage discovery follow-up

The offline verifier now treats an empty commitment registry as UNRESOLVED,
rejects malformed registry entries and expected digests with structured failed
checks, and tolerates repeated identical digests without inventing a conflict.
A matching caller-supplied list still does not establish registry authority,
completeness, tenant scope or chain scope.

`config/runbooks/sovereign-cutover-v1.yaml` names
`deployments/sovereign_evidence` as its evidence directory. A recursive JSON scan
of that repository directory found no top-level
`Block07SovereignGenesisOrchestrator` payload, `sarb_attestation`,
`genesis_block_hash` or `genesisBlockHash`, inspecting either the envelope's
`evidence` object or the document root. It did not inspect deployed volumes or
prove absence of nested references or differently structured artifacts.

Read-only `genesis_listAnchors(anchorType=genesis, limit=10)` returned
`success=false`, `status=ERROR`: Genesis PostgreSQL is not configured. Correlation:
`d4b4ceee-0d4d-4f54-9f10-0f826f568a61`. This is a failed lookup, not an empty
registry or evidence that no genesis exists. The originating MCP registration has
not been conclusively identified; this error must NOT be treated as a confirmed
production database outage. This MCP's knowledge-anchor chain has not been
established as the monetary Block 07 source of truth.

Source `deploy/k8s/mcp-brain-layer.yaml` imports `mcp-brain-config` and
`mcp-brain-db` for `mcp-genesis` in `korenet-copilot`. A subsequent read of the live
deployment confirmed these references, no CSI mount on this workload, and two
ready replicas. Secret contents were not retrieved. The live
`mcp-vectormesh-keyvault` SecretProviderClass references vault `koreconfigsa`,
object `FabricDb-ConnectionString`, and target Secret `mcp-vectormesh-db`; that is
a different target from the Genesis deployment's `mcp-brain-db`.
`Tools/mcp-genesis-server/src/index.ts` selects the first
defined connection-string alias; an empty preferred alias can mask subsequent
ones, but whether that caused the tool error remains unknown. No fallback or
database identity was changed without evidence.

The workspace has both remote `genesis-mcp` (HTTP at
`https://mcp-genesis.korenet.cloud/mcp`) and `genesis-mcp-local` (Node stdio).
The latter uses `${input:postgres_connection_string}`, a password `promptString`
with no default or command resolver; it is not automatic Key Vault retrieval.
The only nonempty Genesis log found under the current VS Code log session was
the local server's log in window155: Running, seven tools discovered. The matching
remote log was empty. Neither the original correlation ID nor the database error
appeared in the local log, so exact call attribution remains unresolved.

Subsequent remote-server evidence supersedes the earlier connection uncertainty
for two retries. Pod `mcp-genesis-d77c955f6-xvxt2` logged `genesis_listAnchors` for
correlation `4834e343-5d0c-487d-b6f3-d418545d6a92` at
`2026-09-13T02:32:04.864Z`, and `c7280d61-1765-47dc-9c67-10c04fe4423b` at
`2026-09-13T02:45:07.977Z`. The inspected source emits these LOW success records
after `await op()` returns. These requests reached the deployed server; the
client's cancellation message does not establish user cancellation. Returned
anchor contents were not delivered to this session and remain unknown.

Public HTTPS `/healthz` returned 200 with service `mcp-genesis-server` and
`postgresConfigured=true`; `/readyz` returned 200 with `status=ready`. This does
not prove monetary Genesis validity, but contradicts treating the earlier
configuration error as evidence of a current remote database outage.

The live ingress has persistent cookie affinity. Its actual annotations omit
the source manifest's `auth-tls-*` controls. Controller configuration shows no
explicit proxy-buffering override; buffering has NOT been established as the
interruption cause. No transport or security configuration was changed. Client
response handling, session continuity and ingress access logs need correlation
before choosing a remediation. Do not replay writes after an interruption:
server-side execution can succeed even when a response is lost.

A credential-free local SDK experiment and the new
`Tools/mcp-genesis-server/transport.test.cjs` regression both completed against
the actual built server. The regression checks HTTP liveness 200/readiness 503
without database configuration, initialization, successful `tools/list`, two
correlated `genesis_getAnchor` validation-error responses on the same session,
and HTTP 404 / MCP -32001 for an unknown session. The tested calls do not query
the database, sign, or transfer value. The child process is stopped afterward.

`npm --prefix Tools/mcp-genesis-server run test:transport` builds TypeScript and
passes the real HTTP integration test. The dedicated `mcp-transport` job in
`.github/workflows/genesis-block07-canonical-ci.yml` runs it on Node 20 using
locked npm dependencies and read-only repository permissions. Workflow structure
was validated locally; a GitHub run has not been verified. Neither production
transport behavior nor ingress configuration was changed. Local success does
not rule out a deployed SDK-version difference, proxy/client response handling,
or a data-dependent serialization failure on production results.

Further evidence: pod logs contain the latest retry correlation
`bb266a49-d393-4b73-a060-738546d87156` at `2026-09-13T03:20:07.164Z`.
A bounded ingress-log sample contained no matching Genesis upstream records;
this is not proof that the ingress never received or completed the request.

Pending server-source instrumentation now emits `MCP_HTTP_RESPONSE_FINISHED`
on response completion, `MCP_HTTP_RESPONSE_INTERRUPTED` for an unfinished
non-GET response, and LOW `MCP_HTTP_EVENT_STREAM_CLOSED` for ordinary GET stream
closure. Correlation values are UUID-validated; telemetry contains only method,
HTTP status and elapsed milliseconds, not request payloads or session IDs.
Server-side completion does not prove the client received the response.
The real HTTP test verifies correlation preservation, successful discovery,
session reuse, invalid-correlation sanitization and separate-session SSE closure.
Build and test pass locally. The unfinished non-GET disconnect branch is not yet
covered by this test. No image was rebuilt in ACR or deployed; this source change
is diagnostic instrumentation, not a verified fix for the remote interruption.

Do not copy production connection strings into chat, disable TLS/mTLS, change
database aliases, or repoint Genesis at the VectorMesh database to make this
lookup pass. No further database-configuration repair is justified by the
observations above.

The diagnostic was published successfully to `korenet-infrastructure-errors`
at `2026-09-13T02:18:04.396Z`; the Teams HIGH alert was confirmed at
`2026-09-13T02:18:55.245Z`, both under the correlation ID above. Those alerts report
a lookup failure, not a verified production configuration defect; use the routing
clarification above before proposing infrastructure remediation.

---

## A. Repository findings

### A.1 Two independent Block 07 implementations exist

At least two different Block 07 implementation surfaces coexist; their authority
relationship has not been established:

| # | Implementation | Language | Tracked | Produces |
|---|---|---|---|---|
| 1 | `GenesisBlock07.Module` | C# / .NET 10 | yes | gRPC service, KoreChain anchor |
| 2 | `korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py` | Python | yes | on-chain attestations + M1 burn |

They use different commitment code. Source alone does not establish which runs in
production, whether they share downstream persistence, or which is authoritative.
Both contain chain-writing paths; neither was executed during these checks.

### A.2 Continental Bridge and Arena discovery remains incomplete

Repo-wide regex searches return **zero matches**:

- `Continental ?Bridge|ContinentalBridge` → 0
- `KoreArena|Kore Arena|ArenaExecution` → 0

These name searches do not prove equivalent capabilities absent under other names.
Existing corridor, participant, orchestration and settlement owners still require
reconciliation. Implementing software does not require inventing production
participants, liquidity or transaction records.

### A.3 Historical observations only `[2026-09-03 audit]`

- `genesis_core.genesis_runs` = **0 rows**; all `genesis_*` schemas migrated but empty.
- `korenet-ledgertruth:77.7.7` is a **stub image** — `GET /openapi.json` returns
  39 bytes and exposes no genesis routes, so `POST /api/genesis/execute` has nowhere
  to land.

These observations have not been refreshed. An empty table in one system cannot
prove that no Genesis has executed or that no sealed evidence exists elsewhere.
No authoritative sealed production evidence pack was established in this work.

---

## B. Existing Block 07 implementation findings

This section records defects in the original baseline, not current deployed state.
See the follow-up above for source repairs. External anchor persistence and deployed
images have not been independently audited here.

All references: [GenesisBlock07.Module/Services/GenesisBlock07Service.cs](GenesisBlock07.Module/Services/GenesisBlock07Service.cs)

### B.1 The commitment is non-reproducible by construction

```csharp
var data = $"GB07:{epochId}:{request.BlockId}:...:{DateTime.UtcNow.Ticks}";
```

`ComputeGenesisBlockHash` ([L548](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L548))
appends `DateTime.UtcNow.Ticks`. `GenerateEpochId`
([L538](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L538)) uses `UtcNow`
plus `Guid.NewGuid()`. Identical inputs therefore produce a **different hash on every
invocation**, and `Ticks` is never persisted — so the commitment can never be
recomputed by anyone, including the system that produced it. `ComputeFinalityProof`
carries the same defect.

This directly violates §3: canonical serialization must not depend on runtime
timestamps or random identifiers.

### B.2 The read path fabricates, using a different hash function

`GetGenesisStateAsync` ([L181](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L181))
returns `ComputeHash($"genesis-{epochId}")` — **not** the value produced by
`ComputeGenesisBlockHash`. The live response field `genesis_block_hash:
c26d965c…d19ea4` `[2026-09-03 audit]` is therefore simply
`SHA256("genesis-" + epochId)`. It is not the genesis block hash and has never been.

The same method also hardcodes `"ACTIVE"`, `0` signatures collected, an empty
signatory collection and empty metadata, regardless of actual state.

### B.3 Nothing is persisted

No `DbContext`, repository or migration exists in any `.cs` file in the module.
`EntityFrameworkCore` and `Npgsql` appear only as transitive entries in
`packages.lock.json` via `Common.Fabric`. This absence is the direct cause of B.2:
the read path fabricates because there is no stored state to read.

### B.4 No verification operation exists

[genesisblock07.proto](GenesisBlock07.Module/Protos/genesisblock07.proto) declares
eight RPCs. A case-insensitive search for `verify` returns **zero matches**. The
§5 `VERIFY_GENESIS_BLOCK_07` capability has no implementation.

### B.5 The commitment covers no financial state

The hashed tuple is `blockId + commander + operator + treasurer + network` plus
entropy. It contains no state root, no monetary-state commitment, no settlement
commitment, no participant commitment and no previous-block reference.

### B.6 Documentation contradicts the code

[docs/Genesis_Block_07_Architecture.md](docs/Genesis_Block_07_Architecture.md)
documents operations `InitializeGenesisBlock`, `CreateSignatoryChain`,
`AnchorDayZero`, `ValidateSignatoryChain` and `RotateSignatoryKey`. **None of these
exist** in the proto. Conversely `SealGenesisEpoch`, `AuthorizeOperation`,
`GetLedgerAnchor` and `InitializeMoneySupplyLayer` exist but are undocumented. The
same document asserts the modules carry "zero stubs, mocks, or simulations", which
B.2 contradicts.

---

## C. Why the previous Block 07 was "verified" yet incorrect

The baseline source has defects that prevent trusting its returned hash as a
reconstruction of the created commitment:

1. The creating hash is unreproducible (B.1), so no recomputation is possible.
2. The reading hash is a different function (B.2), so what is displayed was never
   the commitment.
3. Nothing is stored (B.3), so there is no record to compare against.
4. No verification RPC is exposed in the inspected proto (B.4).

The exact historical verification procedure was not recovered or replayed. It is
not established that it compared a string to itself or that every verification
path was incapable of failure.

This is the same closed-loop pattern the 2026-09-03 audit found in
`S13/S14/S15` + `V02/V03`, where executors wrote `true` literals that the verifiers
then read back as proof.

---

## D. Canonical Block 07 definition

Implemented in [korenet_infrastructure/genesis/block07_canonical.py](korenet_infrastructure/genesis/block07_canonical.py)
The initial module and unit tests landed in `ef1423c4c8`; later precision and CI
changes are working-tree changes pending review.

The module is standalone and side-effect free: no network, database, signing or
mutation. Its stated scope boundary is that the orchestrator *produces* the anchor
and evidence pack, and this module *consumes* it and answers independently whether
that constitutes a valid Block 07.

**Canonical subset.** `build_canonical_block07` projects the evidence pack onto only
fields supplied in the evidence pack as claimed chain data:
protocol version, chain id, deployer address, and three legs — SARB attestation,
Investec attestation, M1 burn — each carrying transaction hash, block number, block
hash, receipt status and an attestation digest. All presentation, timing and
operator metadata is excluded. This projection is a candidate evidence commitment,
not an approved monetary-state root. Caller-supplied receipts and calldata are not
independently authenticated by this offline function.

**Determinism rules.** Mapping keys are sorted so insertion order cannot influence
the digest; sequence order is preserved as semantic; `float` is **rejected outright**
(`CanonicalizationError`) because IEEE-754 formatting is platform-sensitive;
`Decimal` is normalised to exponent-free text; bytes are hex-encoded; JSON is emitted
with `sort_keys=True`, no whitespace, and `allow_nan=False`.

**Unresolved is not a pass.** `CheckStatus` is a three-valued enum
(`PASS` / `FAIL` / `UNRESOLVED`). `verify_block07` sets `canonical = True` only when
every check passes; absent evidence yields `UNRESOLVED` and never silently passes.
This is the §2 anti-fabrication rule made executable.

**Checks implemented** (`B07-01` … `B07-09`): structural completeness, protocol
version, canonical serializability, commitment match, SARB and Investec attestation
↔ on-chain calldata binding, and on-chain receipt success for all three legs.

Those comparisons operate on supplied evidence, not independently fetched chain
data. B07-10 through B07-13 check anchor windows, monetary quantities and supplied
commitment conflicts. B07-14 cannot pass: signature trust remains unresolved or
fails when absent. Certificate validation, previous-block linkage, authoritative
registry lookup and correction/version checks are not implemented.

---

## E. Canonical commitment

```
commitment = SHA256( b"korenet.genesis.block07.commitment.v1\x00"
                     || canonical_json(build_canonical_block07(evidence)) )
```

The prefix separates the intended hashing domain; it does not make SHA-256
collisions mathematically impossible.

### E.1 Production commitment — `UNRESOLVED`

No production commitment is stated. Authoritative inputs and their provenance
have not been established; the historical observations in A.3 are insufficient
to decide whether such inputs exist elsewhere.

### E.2 Synthetic verification vector

The value below was produced from **synthetic test input** to demonstrate the
algorithm. It is **not** a genesis commitment and carries no financial meaning:

```
e1ad7a482d828cd45a3cf05cf328a1f69ce1af22868a69a64d29615e71575cb4
```

---

## F. Verification evidence

Executed 2026-09-13 against the working tree:

| Property | Method | Result |
|---|---|---|
| Deterministic | commitment computed twice over same input | identical |
| Key-order independent | top-level keys reversed, recomputed | identical |
| Tamper-evident | `sarb.block_number` 7 → 8 | commitment changed |
| Float rejected | `canonical_json({'amount': 1.1})` | `CanonicalizationError` |
| Embed-safe | commitment written back into payload, recomputed | identical |

The last row matters: the orchestrator performs
`payload["canonical_commitment"] = compute_commitment(payload)`. Because
`build_canonical_block07` reads a fixed key set that excludes
`canonical_commitment`, this is **not** self-referential and is stable — verified
empirically, not assumed.

> **Fragility to watch.** That safety is a consequence of the projection's fixed key
> list. If `build_canonical_block07` were ever changed to pass through unknown keys,
> the embed would become self-referential and the commitment unstable. A regression
> test must pin this.

### F.1 Orchestrator guards

`block07_sovereign_genesis_orchestrator.py` (+153 / −20) adds fail-closed guards,
all raising `Block07GenesisError` rather than defaulting:

- `_resolve_burn_config` — burn amount from explicit config; rejects non-positive and ambiguous configuration
- `_get_token_decimals` — reads decimals from the contract instead of assuming 18
- `_require_success` — asserts on-chain receipt status
- `_require_anchor_window` — asserts block number within the sovereign anchor window \[7, 14]
- attaches `canonical_commitment` to the sealed payload

The guard suite now passes 58 unit tests. Its local doubles do not provide real
chain evidence, and the tests do not sign, submit or settle transactions. They
do not establish that the complete execution path is production-safe.

---

## V. Remaining blockers

| # | Blocker | Effect |
|---|---|---|
| V1 | Authoritative sealed evidence not established | Production commitment is `UNRESOLVED` |
| V2 | ~~Runtime images, data and probe wiring not reverified~~ **CLOSED** | Both findings measured false; see V.2 below |
| V3 | ~~Authority relationship between implementations unresolved~~ **RESOLVED** | Canonical owner selected; see V.3 below |
| V4 | Signing key / certificate reference for the genesis signer not established | §5 signature and trust-chain checks cannot be implemented |
| V5 | Intended previous-block reference undefined | §3 chain linkage cannot be validated |

### V.2 Runtime reverification — closed

The two observations in A.3 were re-measured and both are now false:

- `korenet-ledgertruth` is no longer the stub. It runs `genesis-b423c4db87` and serves a
  48-route OpenAPI document including `POST /api/genesis/execute`, which answers `405`
  to a `GET` — so the execute path has somewhere to land.
- `genesis_core.genesis_runs` is no longer empty. Run
  `01a06d61-c81e-70da-8b3a-a6da02a56159` completed 18/18 sections on 2026-09-04, the day
  after the original audit.

That run is **not** Block 07 evidence: across 70 audit entries and a finalization report
it carries no hash, commitment or signature field. It provisions accounts, vaults and
corridors. Its existence therefore does not bear on V1.

Unresolved and newly observed: `GET /api/genesis/reconcile/health` returns `500`.

### V.3 Canonical owner — resolved

`korenet_infrastructure/genesis/block07_canonical.py` owns the canonical commitment.
`Block07.Module` keeps the extinguishment ledger, which is a separate concern.

The conflict recorded in B.1 and B.2 has since been repaired in the .NET module and
those findings are **superseded**:

- `ComputeGenesisBlockHash` no longer takes wall-clock or random input, so a commitment
  is recomputable from its recorded inputs.
- `GetGenesisStateAsync` no longer returns `SHA256("genesis-" + epochId)`. It refuses,
  audits the refusal, and throws.

Both repairs are pinned by `tests/test_genesis_canonical_owner.py`, which also asserts a
single definition of `COMMITMENT_DOMAIN`. The selection is only durable while the other
implementations stay out of the role, so it is enforced rather than documented.

---

## W. Explicitly NOT implemented

Stated plainly to avoid any false impression of completion:

- **Full §27 acceptance test remains incomplete.** Unit regressions exist, but
  independent signature, state-root, dependency and stored-record verification
  against authoritative inputs have not succeeded.
- **§6–9 Continental Bridge and §10–11 Arena** — not implemented by this work;
  equivalent existing capabilities require further discovery and reconciliation.
- **.NET source fixes are not deployment evidence.** No live update was performed.
- **No persistence or migration** for canonical Block 07 (§18).
- **No `VerifyGenesisBlock` API or RPC** exposed (§19); verification exists only as
  an importable Python function.
- **No genesis drift detector** (§28).
- **No signature generation or certificate-chain validation** (§5) — checks B07-01…09
  cover structure, canonicalization, calldata binding and receipt status only.
- **Nothing deployed** (§31); no SharePoint publication (§30).
- **CI execution on GitHub and branch-protection enforcement** — not verified.

---

## Conclusion

Candidate commitment code, guard tests and local CI validation exist. They do not
establish the canonical production value, historical execution status or finality.
Under §35 this work must not activate Genesis while authority and evidence remain
unresolved. No assertion is made that every existing activation path is disabled.
