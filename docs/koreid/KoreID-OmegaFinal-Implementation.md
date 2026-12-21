# KoreID OmegaFinal Implementation

Owner direction: KoreID is the sovereign identity chain for entities, liquidity,
actions, events, name/value pairs and identifiers. Missing coverage is a priority
implementation defect, not a reason to omit a feature or invent an association.

Internal candidate: `7.7.7+omegafinal`. This is a version label, not a claim of
unlimited capability, complete coverage, deployed readiness or cryptographic certification.

## Implemented Foundation

- [Pairing service](../../KoreID.Module/Services/KoreIdEntanglementService.cs) uses
  a required durable store instead of per-instance memory. Existing identifiers
  are preserved; creating a relationship does not grant access to either entity.
- [PostgreSQL store](../../KoreID.Module/Services/PostgresKoreIdEntanglementStore.cs)
  partitions relationships by configured tenant, uses parameterized commands, and
  commits relationship mutations and audit evidence in one transaction.
- [Migration](../../Fabric.Data/Migrations/20260910000100_KoreIdDurableEntanglements.sql)
  enforces immutable binding fields, permanent revocation evidence and append-only
  audit. Concurrent revocations serialize through row locking; retries preserve
  the first successful revocation reason and timestamp.
- Audit records use the existing `KoreIdEventEnvelope`, including their own event
  KoreID, the configured publisher's KoreID, correlation and causation identifiers.
  Pairing tokens are excluded from audit payloads.
- New tokens use a domain-separated JSON encoding before HMAC-SHA256 to eliminate
  delimiter ambiguity. Legacy version-one records remain verifiable; unknown
  versions fail closed. This is conventional cryptographic binding, not a claim
  of physical quantum entanglement or post-quantum signature certification.
- `/health/ready` checks storage, required mutation/audit triggers, table permissions
  and signing-key configuration. Failure returns 503 and attempts the existing
  infrastructure EventBus error route; routing errors are logged, never converted
  into readiness success. Other legacy diagnostic endpoints are not evidence of
  complete identity-chain coverage.

## Activation Requirements

Apply the migration through the approved migration pipeline before rollout.
The application does not create or repair production tables during requests.
Configure these through approved identity and secret-reference mechanisms:

| Setting | Requirement |
| --- | --- |
| `ConnectionStrings:KoreId` or `KORENET_PG_CONNECTION_STRING` | Dedicated configured PostgreSQL connection; no default or memory fallback. |
| `KoreId:TenantId` or `AZURE_TENANT_ID` | Valid configured tenant UUID; production uses the authorized KoreNet tenant. |
| `KoreId:ServiceKoreId` | Registered publishing-service KoreID, not a fabricated predecessor. |
| `KoreId:EntanglementHmacKey` or `KOREID_ENTANGLEMENT_HMAC_KEY` | Existing signing material via Key Vault reference; do not rotate without a compatibility plan. |
| `KoreId:EventsTopic` | Provisioned Service Bus topic and authorized consumers; no auto-creation or missing-topic tolerance. |
| Service Bus namespace / identity configuration | Existing shared client-factory settings, preferring Workload Identity; no inline credentials. |

The runtime database principal must not own tables or be able to disable triggers.
The store commits audit evidence and a pending outbox row in one transaction.
The hosted publisher uses tenant-scoped leased claims, creation-before-revocation
ordering, bounded retry delay, and stable event KoreIDs across retries. Delivery is
at least once: a crash after broker acceptance but before the local completion write
can redeliver; consumers must deduplicate by event KoreID. The strict transport uses
the shared Service Bus client factory and encryption service, sets broker MessageId
to the event KoreID and propagates missing-topic failures without the shared bus's
tolerance branch. End-to-end Teams and production consumer verification remain open.
Existing in-memory relationships cannot be recovered from absent
records; import only captured and verified evidence, never regenerate identities
and claim they are the same relationship.

## Coverage Priorities

1. Complete the shared registry contract for every entity, action, liquidity record,
   event, identifier and name/value attribute. Preserve full KoreID and display-ID
   resolution through the existing two-tier registry. Attribute values need explicit
   subject identity, name, type, provenance and privacy classification.
2. Add typed, directed relationships where missing: ownership, delegation, account
   participation, issuance and event predecessor are different meanings. Do not use
   generic pairing, shared prefixes, email similarity, UETR or correlation alone
   as an authorization grant. Validate referential integrity and revocation.
3. Wire producers to register their records and lineage atomically with domain work
   and durable events. Cover missing entity types and fields, not just the banking UI.
   Report absent references, conflicting links and unpublished events explicitly.
4. Correct the banking BFF's unscoped transaction and statement queries using
   authoritative KoreID account participation plus authenticated subject and tenant.
   The existing ledger-wide SQL remains an unresolved defect; this pairing-storage
   upgrade does not fix it or authorize exposure through a new route.
5. Apply the same contract to payroll employee identity, escrow, insurance, nostro,
   vostro, treasury/liquidity, CRM, NCD, KoreOne, merchant services and event consumers.
   Do not invent historical ownership. Reconcile and backfill with evidence, retaining
   unresolved records as exceptions rather than silently assigning an owner.
6. Verify cross-service propagation, immutable provenance, authorization negatives,
   replay and idempotency, key rotation, outage recovery, migration compatibility,
   CI inclusion, signed artifacts and governed deployment before marking complete.

This document describes product implementation. It does not change agent grants,
RBAC assignments, execution gates or the owner's kill switch.

## Verification

Follow-up local verification: 33 tests passed with zero skipped, using disposable
PostgreSQL 16 and a mocked Azure SDK transport. Added coverage includes simultaneous
outbox claims, predecessor ordering, cross-tenant/stale-lease rejection, broker-failure
retention, stable-ID retries, encrypted transport, and propagated missing-topic errors.
The KoreID operation service no longer acknowledges arbitrary operations: it implements
`validate-format`, `get-pairing`, and `verify-pairing`, requires correlation, redacts
pairing tokens from lookups, and checks storage for health. Format validation is not
registry validation or an authority grant. Legacy capability-health aliases now
redirect to measured readiness; unverified quantum/integration claims were removed.

[Foundation verification workflow](../../.github/workflows/koreid-foundation-verify.yml)
uses manual dispatch and read-only repository permissions, runs the PostgreSQL test,
rejects skipped tests, and retains TRX/migration evidence. It has not been dispatched.
Apply the [outbox migration](../../Fabric.Data/Migrations/20260910000200_KoreIdEntanglementOutbox.sql)
after the durable-pairing migration and before rolling out the hosted publisher.
Existing durable audit rows with event KoreIDs are enqueued by the migration without
changing those identifiers; it does not invent missing event identities.

On 2026-09-10, 24 KoreID tests passed with zero skipped using a disposable PostgreSQL
16 database on loopback. Tests covered repeated migration application, cross-instance
reads, tenant isolation, concurrent revocation, immutable audit, audit-failure rollback,
readiness, signature compatibility/tampering, cancellation and configuration failure.
No production database, registry, relationship, signing key or deployment was changed.

Run the service tests with:

```powershell
& 'C:\Program Files\dotnet\dotnet.exe' test KoreID.Module.Tests/KoreID.Module.Tests.csproj --no-restore --verbosity quiet -tl:off -m:1
```

The PostgreSQL test is explicitly skipped without `KOREID_LOCAL_TEST_PG`. It only
accepts a loopback host and database name `koreid_isolated_test`; use a disposable
database because the test installs a temporary audit-failure trigger. No local
fixture result establishes fleet coverage or production readiness.

## Attached Acceptance Requirements

The owner supplied two diagrams on 2026-09-10: "Vector Zulu x KoreOracle -
Mirror-Token Value & Vault Cashing" and "KoreID - The Assurance Factor in
Manageable AI Autonomy". They are target requirements, not evidence of deployed
functionality, bank funding, oracle availability or signed chain receipts.

| Area | Required acceptance evidence | Current foundation boundary |
| --- | --- | --- |
| Source-payment identity | Preserve the original payment UETR through mint, settle, redeem, burn-sell and close; distinct action/event KoreIDs reference that same payment rather than minting a replacement UETR. | Durable pairings alone do not validate payment provenance or lifecycle links. |
| Oracle valuation | Value originates only from authenticated, fresh, provenance-verified KoreOracle feeds; preserve asset, currency, units and observation time. No invented price or assumed 1:1 FX rate. | No valuation adapter or live feed verification in this slice. |
| Mirror amount | Prove 1:1 backing against the identified real payment; check exact base-unit amounts, asset precision, duplicates and cumulative issuance. | No minting or financial execution introduced. |
| Vault redemption | Ring-fenced vault authorization, exact available headroom, reservations, dual approval and issuer authorization where required. | A pairing is not funds, ownership, a reservation or approval. |
| Bank fund base | Verify the initial US-bank funding source and reconciled backing before cash-out; add other banks only with separate verified evidence. | No bank identity, available funds or external settlement has been verified here. |
| Attribution | Each action resolves to its authenticated actor KoreID and the action's own KoreID, with typed lineage and evidence-bound scope. | Publisher and paired entity IDs are retained; actor/authority resolution needs integration. |
| Audit and anchoring | Verify LICK signatures and actual KoreChain/GENESIS-07 anchor receipts for the same payload hash, identifiers and timestamps. | Local HMAC pairing tokens and PostgreSQL audit records are not LICK or chain-anchor receipts. |
| Bounded authority | Enforce trusted scope, expiry, delegation, policy and existing PNR/runbook gates for AI actions. Encoded identity data is not self-authorizing. | Existing gates were not changed or bypassed. |
| Revocation | Permanent evidence plus cross-service propagation, cache invalidation and denial after revocation; owner kill switch takes precedence. | Store-backed pairing revocation tested; fleet-wide propagation and kill-switch effects not verified. |
| Failure | Deny absent identity/evidence or failed gates, retain correlated audit and notify through established error routing. | Readiness errors use EventBus; durable outbox and end-to-end Teams verification remain open. |
| Vector Zulu credentials | Separate authenticated VZ identity and least-privilege service access; no shared KoreNet secret distribution. | No credential or grant changes made. |

The diagram's "reversible-on-failure" statement requires domain-specific
compensation semantics: an image rollback cannot reverse a completed bank payment,
token transfer or external settlement. Never label an irreversible effect undone
without authoritative reversal or compensation evidence.

## Deployment Preflight (2026-09-10)

- Read-only Kubernetes rollout status reported `default/koreid` successfully rolled
  out on context `akskoreneet`. This is the existing workload baseline only; its
  digest, new schema, new configuration and attached acceptance criteria were not
  verified by that status response.
- The live executor registry exposes `RB-KOREID-REGISTRY-MIGRATE-001` for reference
  data. Its [script](../../Scripts/migrations/apply-koreid-registry.sh) lists only
  the base lookup and Tier-2 registry SQL, not the durable entanglement migration.
  Do not use it as authorization for the new schema or expand it silently.
- No matching foundation build/rollout entry was found in the returned live
  registry. The candidate service files, tests and migration remain uncommitted
  locally; there is no verified release-image digest or matching deployed receipt.
- The checked-in [deployment](../../KoreID.Module/k8s.yaml) uses a mutable `latest`
  image and bulk secret references, not a verified immutable candidate and explicit
  new setting references. No secret values were read and no live wiring is inferred.

Required release handoff: review and register a narrowly scoped foundation migration
and rollout path; capture source SHA, build/tests, SBOM/provenance and immutable image;
verify the existing database/tenant/service identity/key references and least-privilege
database role; snapshot and migrate; verify constraints; roll out with health gates
and a restorable prior digest; verify all claimed consumers and publish a receipt.
Execution requires the registered runbook's exact operator confirmation, a valid
signed approval envelope and passing PNR preflight. No production mutation or
deployment has been performed by this preflight.