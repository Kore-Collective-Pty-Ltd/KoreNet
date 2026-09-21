# KoreKYC OMEGA_FULL / OmegaFinal

Runtime mode is `OMEGA_FULL`; the shared product fabric retains its established
`OMEGAFINAL` profile. These are operating labels, not readiness or authority claims.

## KoreVaults Base

The upgrade now uses **KoreVaults as its portal base**, through the existing
`services/vault-dashboard` implementation. Its authenticated `/kyc` entry point
launches the independently authenticated KoreKYC workspace. `/api/kyc-workspace`
reports missing or configured-but-unverified integration, never inferred readiness.

Set `KOREVAULTS_KYC_ORIGIN` on the vault dashboard to the approved HTTPS workspace
origin (no path, query, credentials or nonstandard port). There is no production
default. Requests cannot override this destination. Redirects forward no session,
bearer token, applicant identifier or vault identifier, and use `no-referrer`.
KoreKYC still enforces its own delegated OIDC roles and maker-checker rules.

This first integration anchors the upgrade in KoreVaults without moving identity
evidence into financial vault records. The existing encrypted KYC store remains the
evidence owner. The KoreVaults MCP facade remains read-only; financial vault, ledger,
balance and transfer interfaces are unchanged. Shared identity registration, shared
evidence custody and live dashboard-to-workspace acceptance require separate verified
contracts. A portal launch link does not claim those migrations are complete.

## Shared Contract

`config/shared-contracts.json` is generated from the repository's canonical EventBus
schema and product-fabric contract by `npm run sync:contracts`. It retains source paths
and SHA-256 hashes. Packaged-source builds use the snapshot and explicitly do not claim
upstream freshness. Tests validate emitted envelopes against that schema.

| Surface | Implemented routing | Evidence boundary |
| --- | --- | --- |
| Web and Android | Shared applicant/reviewer UI plus reviewer-only Operations panel | Local browser and build checks; physical-device acceptance remains required |
| Case orchestration | Consent, capture, submit, review, holds, withdrawal, checkpoint recovery | Human RBAC and maker-checker; no financial execution |
| Service Bus trunk | Encrypted transactional outbox to canonical `operations-events` or mapped error topic | Sender acceptance measured; external consumer delivery not inferred |
| Control plane | Optional `control-plane-events` fan-out; `/health/live`, `/health/ready`, `/api/operations` | No live fleet registration or deployment performed |
| Mesh | Optional `global-mesh-events` fan-out | KoreMesh subscriptions and routing unverified |
| Teams and Graph | Existing error-topic consumers can receive mapped error envelopes | No Graph credentials, subscription changes or live Teams delivery asserted |
| Fabric | Canonical audit envelopes available to an approved consumer | No unapproved personal-data ingestion, lakehouse writes or live sink configured |
| M365/GitHub Copilot, chat | Read-only integration descriptor in authenticated operational status | No agent tool grants, frontmatter, authority or tenant app registrations changed |
| Verification gateway | Managed-identity-authenticated reference-bound create/poll with encrypted checkpoints | Vendor SDK, active liveness capture, evidence retrieval grant and provider acceptance still required |

## Signal Semantics

- The worker processes a bounded batch of 50 events every 30 seconds. Empty outboxes
  generate an audit-only service heartbeat. Concurrent runs share the current run.
- Every destination must accept before acknowledgement. Retried deliveries retain
  the same broker message ID; consumers deduplicate at least-once delivery.
- Outage logs remain visible; only the first consecutive outage adds an error event
  to avoid recursive outbox growth. Existing pending events remain durable.
- The operations panel reports `PASS`, `FAIL`, `MISSING`, or `UNKNOWN`. A PASS for
  publication is not a PASS for Teams, Fabric, a mesh or a verification provider.
- Readiness freshness is 120 seconds. A recent authenticated request is required,
  so a dormant service can intentionally report 503 without being dead. Configure
  authenticated synthetic monitoring separately; never bypass authentication to green it.
- No event carries raw documents, photos, names, addresses, bearer tokens or caller
  authority claims. Tenant IDs route the event; case IDs are replaced by keyed references.
- Failure, health and metadata reads do not approve KYC or issue a KoreID.

## Bounded Repeated Validation

Run `npm run validate:omega` after the build/source changes settle. It performs ten
isolated backend/provider/storage/operations/package test runs and records source hash,
correlation, timestamps, counts and output hashes in `release/omega-validation.json`.
Any failure or source change stops the run. Repetition measures local repeatability,
not ten successful deployments, ten biometric submissions or production certification.

`node scripts/validate-omega.mjs --repeat 20 --parallel 40` requests twenty passes and a
maximum of forty concurrent Node test-file processes. The receipt records both the
ceiling and the actual number of available test files; this is not forty fleet agents.
The vault-base tests run separately in `services/vault-dashboard/tests/test_kyc_workspace.py`.

Run browser acceptance and Android JVM/build checks separately. Deploy only after the
release checklist's identity, privacy, gateway, signing and governed rollout requirements
are fulfilled. Outbound fan-out requires explicit approved topic configuration and
Workload Identity permissions. No fallback writes to arbitrary endpoints are implemented.