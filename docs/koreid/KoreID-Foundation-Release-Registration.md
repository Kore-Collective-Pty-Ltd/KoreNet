# KoreID Foundation Release Registration Proposal

Status: DRAFT, NOT REGISTERED, NOT EXECUTABLE. Prepared with owner approval on
2026-09-10 for a scoped release PR. This document is a review contract, not a
runbook implementation or permission to execute scripts outside the executor.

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

- Release adapters, live registration and signed approval have not been completed.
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

The future reviewed executor adapter must provide real `authorize`, `connect` and
`snapshot` functions. `authorize` must validate the signed approval, exact phrase,
scope and immediate PNR result and return literal `True`; `connect` must bind the
approved host/database with configured credentials; `snapshot` must generate and
verify the recoverable artifact it attests. This dependency boundary is deliberately
not wired to permissive defaults. No runtime registration has been added.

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