# KoreNation Sovereign Grade - Internal Acceptance

Scope: the [Option 3 service inventory](../../config/fleet/service-inventory.option3.yaml), [shared contract](../../config/fleet/hybrid-shared-contract.option3.yaml) and [adapter profiles](../../config/fleet/service-adapter-profiles.option3.yaml). This is an internal engineering acceptance record, not external certification. OMEGA_FULL is an operating-mode designation only where implemented; it is not proof of feature completeness, permissions or readiness.

## Required Evidence Per Release Unit

Use PASS, FAIL, MISSING or UNKNOWN for each requirement. A missing result is never PASS. Bind each result to the service, tenant, exact source and image digest, timestamp and correlation ID.

| Requirement | Required evidence |
|---|---|
| Contract and implementation | Supported operations, adapter-specific tests, no claimed unsupported capability |
| Identity and tenancy | Correct issuer/audience/subject, permitted authentication, tested tenant isolation and human RBAC |
| Security | Secret hygiene, dependency review, least privilege, negative authorization tests |
| Data correctness | Approved-source records, deterministic calculations, no synthetic financial assertions |
| Messaging | Correlation/causation, audit/error routing, idempotency and failure handling |
| Runtime | Meaningful live/ready/startup checks and authenticated workflow probes, not login-page availability alone |
| Build provenance | Exact source-to-digest build receipt and packaged runtime verification |
| Recovery | Bounded execution, conflict detection and tested rollback or explicit ambiguous-write reconciliation |
| Publication | Isolated reviewed diff, CI outcomes and exact merged revision |
| Deployment | Confirmed runbook, fresh bound approval, PNR preflight, observed rollout and post-deployment checks |

## Fleet Assessment Coverage

These rows track coverage, not operational health. No complete fleet-wide live assessment was performed in this workstream.

| Inventory domain | Acceptance state |
|---|---|
| identity-admin-tenant | UNKNOWN: Graph federation repair is the first scoped release unit below |
| portals | UNKNOWN: parallel workstream results must be linked and independently validated |
| payments-settlement | MISSING: reconciliation, reserves, custody and authorized release evidence remain required |
| routing-bridges | UNKNOWN: adapter-specific connectivity and interoperability evidence required |
| crypto-chain | UNKNOWN: finality, custody and provenance evidence required; no asset movement authorized here |
| telemetry-analytics | UNKNOWN: endpoint and event completeness evidence required |
| messaging-trading | UNKNOWN: isolated Service Bus startup regression is not estate-wide delivery proof |
| agent-os-foundation | UNKNOWN: identity and runtime evidence required |
| compliance-observability | UNKNOWN: source-linked audit and alert-consumption evidence required |

## First Release Unit: Graph Federation Repair

[RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001](../../config/runbooks/RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml) implements one fixed Entra application/issuer/service-account subject/audience. It is dry-run by default and requires an operator-attested shared-service-account review reference. Execution requires a signed observed federation snapshot and rechecks for drift. It never grants Graph roles, rotates secrets, deploys a workload or sends a payment.

Local evidence: 32 offline Jest tests passed, covering input rejection, exact trust creation, no-op idempotency, drift, conflicting records, pagination confinement, HTTP request shape, sanitized ambiguous failures, executor registration and packaging. Executor TypeScript typecheck and production-file lint passed. The lint tool reports that TypeScript 5.9.3 is outside its advertised supported range; test files are typechecked by Jest and excluded from the production ESLint project.

Live acceptance remains MISSING: no invocation of this new handler, live federation creation, token exchange, mailbox authorization, rollback exercise or target deployment was performed. Existing Mail.Send assignment metadata is not a new permission grant and is not token-exchange proof. The shared-account inventory is not independently verified by the handler; reviewReference is an operator assertion, not a fetched approval document.

The Graph API has no transaction spanning the metadata read and create. Post-create verification checks preservation of other trust records, but cannot prevent every concurrent mutation. A timed-out create may have succeeded remotely: report reconciliationRequired and inspect exact server state; never blindly retry or delete a potentially pre-existing trust. Removal, if needed, requires a separate reviewed exact-record operation.

## Release Sequence and Blockers

1. Publish the bounded repair and its tests as an isolated PR. Evaluate CI and shared-account review before merge; do not treat a green local unit suite as fleet certification.
2. Build and deploy the reviewed executor using a separate governed request. A successful build does not establish live handler availability.
3. Verify live registration, run the reviewed dry run, obtain its snapshot hash and review the shared service-account exposure.
4. Execute only after the exact runbook confirmation and fresh parameter-bound signature, with PNR enforced server-side. Then verify federation metadata and permitted token exchange without exposing tokens.
5. Separately assess corrected application runtime and worker effects before any application rollout.
6. Complete each remaining inventory domain using its adapter profile. Create components only for demonstrated missing contracts; do not scaffold speculative services or claim blanket certification.

APPROVAL-RESTORE-001 remains NO_GO until its original evidence and signatures are complete. See the [incident handoff](APPROVAL-RESTORE-001.md) and [runtime assessment](APPROVAL-RESTORE-001-runtime-assessment.md). This document changes no production settings or agent authority.