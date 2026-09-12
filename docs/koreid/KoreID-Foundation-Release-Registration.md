# KoreID Foundation Release Registration Proposal

Status: DRAFT, NOT REGISTERED IN PRODUCTION. Prepared with owner approval on
2026-09-10 for a scoped release PR. A tested migration runtime and executor adapter
are now included for review. This document is not permission to execute scripts
outside the executor, and build/rollout adapters remain outstanding.

Tenant: `c44685be-fd01-4433-a3b6-c46d3e11b82c`.
Candidate: `7.7.7+omegafinal`.
Production target under review: context `akskoreneet`, namespace `default`,
deployment `koreid`. Confirm the actual container and GitOps owner before binding.

## Proposed Registrations

| Proposed runbook ID | Bounded effect | Required evidence |
| --- | --- | --- |
| RB-KOREID-FOUNDATION-BUILD-001 | Build the approved source only; no deployment or database writes. | Exact reviewed main SHA, passing no-skip PostgreSQL/SDK tests, vulnerability policy, immutable image digest, SPDX/CycloneDX SBOM hash, provenance and correlated receipt. |
| RB-KOREID-FOUNDATION-MIGRATE-001 | Apply only the two reviewed KoreID foundation SQL migrations to the approved identity database. | Exact database identity, immutable migration hashes, snapshot receipt, schema compatibility, runtime-role restrictions, record-count/constraint verification, approved import policy for captured legacy pairings. |
| RB-KOREID-FOUNDATION-ROLLOUT-001 | Roll out only the approved foundation digest and reviewed existing configuration references. | Migration receipt, image/build receipt, manifest hash, namespace/container/selector match, existing service KoreID, tenant, signing-key reference, database reference, provisioned events topic, previous immutable digest and rollout baseline. |

Every proposed registration requires independent reviewer approval, tested executor
adapter, strict parameter schema, immutable script hash, expiry, signed approval
binding, correlation/causation IDs, exact confirmation, and existing PNR preflight.
No registration is added to the live executor by this PR. Do not reuse the existing
reference-data migration runbook for these effects.

Exact confirmation phrases, usable only after registration and proposal review:

```text
CONFIRM RUNBOOK EXECUTION: RB-KOREID-FOUNDATION-BUILD-001
CONFIRM RUNBOOK EXECUTION: RB-KOREID-FOUNDATION-MIGRATE-001
CONFIRM RUNBOOK EXECUTION: RB-KOREID-FOUNDATION-ROLLOUT-001
```

## Migration Allowlist

Apply in order, with `ON_ERROR_STOP` and a transaction covering migrations plus
their migration-history receipts. Snapshot failure, hash mismatch, unknown database,
missing prior migration, or verification failure must stop execution.

1. [Durable relationships](../../Fabric.Data/Migrations/20260910000100_KoreIdDurableEntanglements.sql)
2. [Durable outbox](../../Fabric.Data/Migrations/20260910000200_KoreIdEntanglementOutbox.sql)

No customer balances, payment state, settlement state, vault assets, or bank
instructions may be written. Never synthesize missing historical pairings. Preserve
event IDs when enqueueing prior verified audit records. Runtime database credentials
must not own tables or bypass the mutation guards; grants remain separately reviewed.

## Health and Rollback

Require readiness to confirm the actual foundation version and persistent-store
checks; root HTTP 200 or a legacy diagnostic alias alone is insufficient. Verify
broker delivery and an authorized consumer against a correlated non-financial test
event, including same-event retry deduplication. Verify Teams error delivery in an
approved test channel and verify consumers fail closed on revoked relationships.

On rollout failure, restore the captured immutable image/configuration only through
the executor, then verify readiness and deployed digest. Retain additive schema and
audit records; do not delete evidence or run destructive down-migrations. Check old
image compatibility with version-two pairings before accepting it as a rollback.
If compatibility cannot be proved, stop before rollout and require a reviewed
recovery plan. Software rollback does not reverse external financial effects.

## Unmet Release Gates

- Migration runtime and source registration are implemented for review. Build/rollout
  adapters, live executor registration and signed approval remain incomplete.
- No foundation image digest, registry SBOM/provenance receipt or production
  database migration receipt has been verified.
- Production service identity, key reference, table-role restrictions, topic and
  authorized consumer provisioning have not been verified.
- Consumer integrations, LICK/chain-anchor receipts, typed ownership mapping,
  ledger-query isolation and the attached mirror-token acceptance requirements
  remain incomplete. This release proposal does not describe them as complete.
- Dedicated foundation verification run `34656605317` passed on source
  `361da481a0aef31b05521a45c43fc4fbbcc5c94c`: 33 passed, 0 failed, 0 skipped.
  PR #7258 merged this verified repair as `8c6ce13913659285ef6b73bb16a55d7a38fa7252`.
  This verifies the foundation test suite, not a built or deployed production image.

## Migration Core Preparation (2026-09-12)

[Migration core](../../Scripts/migrations/koreid_foundation_migration.py) implements
fixed-file SHA-256 validation, strict target/tenant/intent parameters, side-effect-free
dry-run, an advisory transaction lock, snapshot-receipt identity checks, a second
authorization check immediately before DDL, schema/trigger postconditions, and a
transactional `koreid.foundation_migration_receipts` record. It does not expose a
standalone command or production connection implementation.

The migration runtime provides real `authorize`, `connect` and `snapshot`
implementations. Authorization uses a subprocess handshake with the executor's
accepted signed approval, exact confirmation, expiry and immediate PNR checks at
both boundaries. Connections require the approved host/database and `verify-full`
TLS; options that cannot be preserved by the backup connection are rejected.
Snapshots use the locked connection's exported PostgreSQL snapshot, `pg_dump`,
archive listing/full decoding and two SHA-256 reads. Existing evidence is never
overwritten. No production runtime registration or database mutation has occurred.

[Focused tests](../../tests/scripts/test_koreid_foundation_migration.py): 23 passed
with a disposable loopback PostgreSQL 16 database, including actual DDL rollback
and receipt persistence. Authorization/snapshot callbacks were test doubles, not
live approval or backup evidence. Tests otherwise skip the database case unless
`KOREID_MIGRATION_LOCAL_TEST_DSN` selects the isolated `koreid_migration_test`
database on `127.0.0.1`. The fixture was removed after testing.

Live preparation remains blocked: `bob_prepareFleetPromotion` returned HTTP 404
on version discovery, and the live catalog still lacks foundation-specific build,
migration and rollout registrations. The infrastructure error was published with
correlation ID `4ae8e79d-cf28-443a-a7c6-180fb259d49d`. No production mutation occurred.

## Runtime Verification (2026-09-12)

- 55 executor tests passed across migration protocol, accepted approval and PNR.
  Receipts require matching event type, timestamp, causation, database, migration
  hashes and verified snapshot identity. Missing/altered evidence and early completion
  are rejected. Dry-run does not request mutation authorization.
- Executor typecheck passed, including the integrated registry dispatch result.
- 23 Python runtime tests passed in a disposable PostgreSQL 16 container using real
  `pg_dump` and `pg_restore`. The decoded archive retained pre-export data and excluded
  a concurrent later insert. Local TLS/production credentials were not tested there.
- The combined non-database Python run passed 44 tests; its two real-database tests
  are explicitly opt-in. This is not a substitute for the recorded database runs.
- Packaging tests cover both the executor Dockerfile and PowerShell context stager,
  including Python runtime/core, both SQL migrations and PostgreSQL 16 clients.
  The complete executor container image has not yet been built or deployed.

Registration changes remain subject to PR review and the existing approval envelope,
nonce, confirmation and PNR controls. No approvals were minted and no live runbook
was invoked during this verification. Consumer integration and release gates above
remain open; these tests do not establish full-platform completion.

## Packaging Follow-Up

The compiled adapter now resolves the Python runtime from `REPO_ROOT` or its
working directory (`/app` in the executor image), rather than assuming the source
tree's directory depth. Missing runtime files fail before spawning a subprocess.
The regression suite passes 56 executor tests and typecheck. Both Python database
suites ran together with actual PostgreSQL backup clients: 46 passed, zero skipped.

The foundation verification workflow now runs the executor protocol checks and both
real PostgreSQL Python suites, requires the expected integration tests without skips,
and uploads their JUnit results alongside the .NET evidence. This is test-only CI,
not image publication or production deployment.

A local full-image staging attempt could not complete: the review snapshot omitted
tracked packaging inputs, and a full committed-source export exhausted temporary
disk space. The temporary archive/extraction and test container were removed, and
disk headroom was recovered. No successful full-image build is claimed.

Read-only cluster checks found the existing executor rollout stable but no PVC named
`runbook-executor-evidence` in `korenet-copilot`. This does not prove which volume the
running pods use. Verify and preserve their evidence through the approved storage
procedure before any executor rollout. No live evidence, migrations or workloads
were modified by this work.

## Merged Verification and Local Image (2026-09-12)

PR #7261 merged as `44a319237f69c71b8dc7e101a10285bd76a0ae1e`.
[Verification run 34661477896](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34661477896)
completed successfully on that exact commit: 33 .NET tests (zero skipped),
56 executor tests plus typecheck, and 46 Python tests with real PostgreSQL
migration and snapshot coverage (zero skipped). CI uploaded TRX/JUnit evidence
and removed its isolated database. This supersedes the earlier pending CI status.

The full executor image also built locally from that commit. Only committed
Dockerfile COPY sources were exported, then the canonical Python stager and
context validator ran successfully with `missing_copy_sources=0`. Local image ID:
`sha256:674d9c505dc6302c8da393d1e9ef4dbd0a402bc039e8297689c3572f7ebd6a5f`.
This is a local image identity, not an ACR manifest digest or release receipt.

The image ran as `mcpuser` with networking disabled, a read-only root filesystem,
all capabilities dropped and no-new-privileges. The compiled adapter resolved
`/app/Scripts/migrations/koreid_foundation_runtime.py`; the runtime returned a
matching `PLANNED`, `executed:false` receipt and verified both migration hashes.
Both packaged backup clients reported PostgreSQL 16.15. No registry publication,
production TLS/database verification, SBOM policy verdict or deployment is claimed.
This successful bounded build supersedes the earlier full-export packaging failure.

Read-only inspection confirmed `sovereign-evidence` is an `emptyDir` mounted at
`/var/lib/runbook-executor/evidence` on `akskoreneet`, namespace `korenet-copilot`,
deployment `mcp-runbook-executor`. It reported two ready replicas and image
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:5d37d13082e0792eae38d6e06ec36dd489fe07e0023e6f91a533cd2d49a9fac1`.
No inference is made about evidence contents. Before replacing any pod, an
authorized human must preserve and independently verify durable exports from
every current pod following the [storage procedure](../../deploy/k8s/mcp-runbook-executor/README.md).
The missing verified export is a rollout blocker; no production change was made.

EventBus and Teams acknowledged the blocker alert with correlation/causation ID
`3e50806e-5208-4a81-8cda-831bcf2a9a05` on 2026-09-12. Approval, durable storage,
registry publication, migration, rollout and the broader product gates remain open.