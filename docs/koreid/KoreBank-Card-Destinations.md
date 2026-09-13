# KoreBank Card Management Destinations

## KoreNation Shared UI Verification

The shared KoreBank shell now presents KoreNation as the primary brand, with
Sovereign / KoreBank product context. Accounts, cards, payroll, vault and related
views using that shell retain the existing green/gold palette, role-scoped primary
navigation and module sidebar. Login uses the same brand and no longer labels
unprobed backend services as Live or Connected. This wording is not a security,
banking-license, insurance or compliance certification.

Local synthetic previews of cards, payroll, accounts and login were checked at
1440px and 390px widths on 2026-09-12: no horizontal document overflow; login's
token-form toggle worked; the employee card directory retained 26 links.
Preview data is synthetic and is not financial or production-health evidence.

Ten fresh-process passes each completed 99 portal view/contract tests and 74
payroll card-vault policy, application-wiring and rollout/convergence tests.
The 20 JUnit reports under `.tmp/korenation-validation-isolated-10x` record
1,730 test executions with no failures, errors or skips. Earlier combined-process
attempts failed the candidate-health metadata test; separating service suites
resolved the run interaction without changing production health behavior. Retain
those earlier reports; this is not a claim that mixed-service collection is fixed.

This verification covers the named offline suites, not every possible path.
External card applications have not all been rebranded, and their authentication,
Passport/Symbolic integration, event delivery, hardware and financial backing are
not established by these checks. The internal version remains
`2.0.0+omegafinal`; the name does not declare full release completion. No deployment,
financial action, live fan-out or repeated production mutation was performed.

The authenticated `/cards/management` directory is part of the Cards module.
It provides navigation only: target systems enforce their own authentication,
authorization and card-operation approvals. No credentials, card numbers or
customer identifiers are attached to outgoing links. No POST/action API is
invoked by the directory. External availability is not asserted.

## Sources

- [Fleet inventory](../../config/fleet/service-inventory.option3.yaml): Cards,
  Card Issuance and the OneKore hub.
- [Pipeline domain map](../../config/pipeline-project-domain-map.yaml): KCM2.
- Read-only ingress snapshot, context `akskoreneet`, captured 2026-09-12 via
  Kubernetes MCP `get ingress --all-namespaces`. The observed records below
  establish declared routes, not successful authentication or correct page content.

| Host or page | Observed ingress owners |
| --- | --- |
| cards.korenet.cloud | default/ai-chat-cards; korenet/cards-portal |
| cardportal.korenet.cloud | default/cardportal; korenet/cardportal; korenetprod/cardportal |
| cards-portal.korenet.cloud | korenetprod/cards-portal |
| kcm2.korenet.cloud | default/korenet-kcm2 |
| korevirtualcardmanager.korenet.cloud | default/korevirtualcardmanager |
| virtualcards.korenet.cloud | korenet/korenet-akskoreneet-korevirtualcardmanager; korenet-umbrella/korenet-akskoreneet-korevirtualcardmanager |
| card-pairing.korenet.cloud | korenet/card-pairing-portal; korenetprod/card-pairing-portal |
| card-issuance.korenet.cloud | korenet/korenet-akskoreneet-koreone-card-issuance |
| korecard.korenet.cloud | default/korecard; korenet/korecard; korenet/korenet-akskoreneet-korecard |
| cardcorrespondence.korenet.cloud | default/cardcorrespondence |
| correspondence.korenet.cloud | korenet/korenet-akskoreneet-cardcorrespondence; korenet-umbrella/korenet-akskoreneet-cardcorrespondence |
| cardprocessor.korenet.cloud | default/cardprocessor; korenet/korenet-akskoreneet-cardprocessor |
| cardtokenvault.korenet.cloud | default/cardtokenvault; korenet/korenet-akskoreneet-cardtokenvault |
| korecardgateway.korenet.cloud | default/korecardgateway |
| cardgateway.korenet.cloud | korenet/korenet-akskoreneet-korecardgateway; korenet-umbrella/korenet-akskoreneet-korecardgateway |
| cardorchestrator.korenet.cloud | default/korenet-cardorchestrator; korenet/korecardorchestrator |
| liquiditycard.korenet.cloud | korenet/liquiditycard; korenet/korenet-akskoreneet-liquiditycard |
| korecard-grpc.korenet.cloud | default/korecard-grpc; korenet/korecard-grpc; korenet/korenet-akskoreneet-korecard-grpc |
| card-issuance-grpc.korenet.cloud | korenet/korenet-akskoreneet-koreone-card-issuance-grpc |
| api.korenet.cloud/cards-dashboard.html | default/teams-static-tabs-api-host, Exact path |

gRPC destinations are explicitly labeled as endpoints, not browser dashboards.
Multiple owners are unresolved routing conflicts; adding a link does not repair
them. Recheck ingress class, path precedence, Service selectors, EndpointSlices,
SPA/API content, workload identity and authentication before rollout. No ingress
was modified for this directory. This is coverage of identified records, not proof
that every possible card application or authenticated deep page is inventoried.

Local links include card details, linked wallets, payments, vault and profile
only when the authenticated user's module set permits them. The directory remains
available independently of the card-data backend so a failed data read cannot
hide navigation to another authorized destination.

## Expanded Deployment Scope

Owner requested inclusion of the other identified card modules on 2026-09-12.
These are additional deployment candidates, not additions to the already confirmed
seven-image payroll build. Do not modify that runbook's fixed target set or treat
its confirmation as approval for these deployments.

| Release component | Included surfaces | Deployment status |
| --- | --- | --- |
| Card portals and management | Cards, alternate Cards portal, CardPortal/KCM2, Virtual Cards, Virtual Card Manager, Card Pairing | Included for preparation; canonical workload selection and immutable image/rollback attestations pending |
| Card lifecycle services | Card Issuance, KoreCard, Card Processor, Card Orchestrator, Liquidity Card | Included for infrastructure preparation only; issuance, activation, funding and transfer actions are not authorized |
| Custody and gateways | Card Token Vault, KoreCard Gateway, Card Gateway | Included; vault identity, dependency and permission verification pending |
| Communications and dashboard | Card Correspondence, Correspondence, Cards Dashboard | Included; actual producer/consumer and authenticated page checks pending |
| Protocol and hub dependencies | KoreCard gRPC, Card Issuance gRPC, OneKore | Included for protocol/hub verification; do not assume each URL is a distinct deployment |

The [KCM2 rollout contract](../../config/runbooks/rb-kcm2-cardportal-rollout-001.yaml)
targets only `default/cardportal`, container `cardportal`, with an allow-listed
source/image pair. It cannot deploy the other components. Its current live
registration, image allowlist and rollback attestation must be checked before use.
For each other component, bind the actual Deployment/StatefulSet owner, container,
Service selector, EndpointSlice target UID, service account, identity federation,
node, ports, ingress class and source-controlled route to a reviewed deployment
adapter. An ingress name is not evidence of Deployment ownership.

Require exclusive canonical ingress ownership, correct SPA and API content,
HTTP/gRPC compatibility, authenticated access, negative authorization tests,
verified event delivery to intended consumers and dashboard freshness. Wildcard
fallbacks and alias hosts must be tested, not mistaken for additional healthy
copies. Deployment is NOT_READY until those checks and the required approval,
PNR, immutable images and recoverable rollback evidence pass.

## Proposed GBP Human Approval Policy

Owner clarification on 2026-09-13 defines a GBP-equivalent threshold per
transaction, not 200 million units of each currency or asset:

- Positive GBP equivalent up to and including GBP 200,000,000: maker-only,
  with no additional checker under the proposed threshold rule.
- Above GBP 200,000,000: one distinct authenticated human checker, selected
  from Guy, Millicent, Bryan, Buddy or Zaheer. The maker cannot check their
  own transaction. Display names alone are not identity or role grants.
- Intended scope: payroll disbursement, card funding, treasury transfers,
  settlement submission and ledger adjustments, across USD, ZAR, EUR, CAD,
  AUD, GBP, African currencies, cryptocurrencies and digital assets supported
  by a verified asset/rail registry. This intent does not establish provider support.

[AssessGbpProposal](../../KoreNet.API/Services/DelegatedAuthorityApprovalPolicy.cs)
implements the exact-decimal threshold assessment. It rejects nonpositive
values, preserves supplied precision and reports `PROPOSED_NOT_ACTIVE`,
`ValuationVerified=false`, `CheckerIdentityVerified=false` and
`FinancialExecution=false`. A zero additional-checker count is not permission to
move funds, change a ledger, bypass compliance or ignore account ownership.
The existing `Resolve(amountZar)` production policy remains unchanged.

`AssessQuotedGbpProposal` additionally calculates GBP equivalent from a supplied
quantity and explicit GBP-per-unit quote. It checks exact tenant/asset binding,
quote currency, positive inputs, quote ID/source, observation/expiry times and
caller-supplied maximum age. GBP itself requires a unit rate of one. Exact integer
coefficient arithmetic rejects decimal overflow and precision loss rather than
rounding across the approval threshold. Quote provenance and freshness settings
are still supplied inputs, not authenticated provider evidence or active policy.
The result retains the quote and reports `SUPPLIED_QUOTE_NOT_AUTHENTICATED`;
financial execution and verified valuation remain false. The focused policy suite
passes 46 tests, including invalid quotes, exact boundaries and rounding refusal.

Activation still needs authoritative currency/asset identifiers, verified GBP
valuation with rate direction, timestamp and acceptable freshness, tenant-bound
maker/checker identities and roles, and integration with each reviewed transaction
workflow. Missing, stale or ambiguous valuation must not be treated as below the
threshold. No conversion rates, checker account IDs or production grants were
invented. No handler consumes this proposal as active authorization yet.

The proposal is independent of AI/runbook signature, PNR and kill-switch controls.
It does not change the payroll image-build runbook or authorize live financial
execution. Boundary and existing-policy tests are in
[DelegatedAuthorityApprovalPolicyTests](../../KoreNet.API/Tests/DelegatedAuthorityApprovalPolicyTests.cs).

## Escrow, Insurance and Master Vault Backing

Owner requested that all payments and transfers be backed by escrow and insurance
vaults and mirrored both ways with the master vault. This is a release acceptance
requirement, NOT a statement that the existing estate satisfies it. No live funds,
insurance contract, escrow reservation or master-vault linkage was verified here.

Interpret two-way mirroring as bidirectional event acknowledgement and
reconciliation against authoritative records, not automatic two-way fund movement.
Mirrored entries must never increase spendable money or be counted as independent
collateral. Insurance is contingent cover, not cash available for settlement.

Required evidence for every payment/transfer path, including card funding, internal
book transfers, payroll, bank rails and cross-currency/cross-border transfers:

1. An authenticated tenant/actor with the required delegated authority, maker-checker
  approval and verified ownership. Preserve the payment KoreID, original UETR where
  applicable, source/destination vault IDs and correlation/causation chain. Do not
  infer ownership or authorization from an identifier or generic pairing.
2. A named, tenant-bound master vault and escrow vault for each currency, with legal
  ownership/custody and source-of-funds evidence. Explicit approved mappings must
  distinguish master treasury, escrow and insurance vaults; never silently use one
  role as another. Do not synthesize balances, vaults or historical mappings.
3. Authoritative funded-escrow evidence and an exclusive reservation bound to the
  exact amount, currency, fees, transaction and idempotency key. Enforce concurrent
  utilization and prevent double allocation. FX requires approved sourced rates
  and explicit currency accounting, not silent rounding or conversion.
4. Verifiable insurer/policy identity, signed policy evidence, covered parties and
  risks, effective dates, exclusions, deductibles, per-event/entity and aggregate
  limits, current utilization, and an authorized coverage decision. An internal
  insurance-fund balance or matching claim row alone is not proof of insurance.
5. Forward and reverse mirror receipts for master-vault, escrow and insurance
  evidence, tied to one authoritative operation and version. Use an outbox/inbox,
  stable event IDs, idempotent consumption, origin/causation and anti-loop handling.
  Reject stale, conflicting, cross-tenant, cross-currency or unlinked evidence;
  missing acknowledgements remain pending, not green.
6. Reservation lifetime appropriate to actual rail finality. An in-flight or
  unknown-outcome payment must not release backing solely because a local TTL
  elapsed. Authenticated terminal bank evidence drives reconciliation; late,
  duplicate and out-of-order acknowledgements must not double-post or release funds.
7. Audited discrepancy handling and recovery preserving original evidence. Use
  approved compensating records rather than overwriting history. Route failures
  through EventBus and Teams; require per-stage timestamps and freshness on health
  indicators. A successful publish is not proof that every consumer received it.

### Current Evidence Limits

- [Insurance evidence assessment](../../KoreNet.API/Services/InsuranceEvidenceService.cs)
  returns `CoverageVerified = false` and explicitly lists document authenticity,
  concurrent reservations, policy conditions and vault/transaction linkage as
  unverified. Do not change that flag without implementing and verifying its evidence.
- [Treasury reservation service](../../KoreNet.API/Services/TreasuryReservationService.cs)
  uses a default 15-minute TTL. Its local locking/idempotency logic does not prove
  every payment path reserves backing, that the backing is bank-held cash, or that
  insurance and mirrors are integrated.
- [Escrow settlement service](../../KoreNet.API/Services/EscrowSettlementService.cs)
  has currency-based master-vault configuration. Configuration alone does not prove
  legal custody, funded escrow, coverage or bidirectional mirror finality.

A release test matrix must enumerate every producer, approval path, dispatch path,
acknowledgement handler and mirror consumer. For each require positive evidence and
negative tests for missing/expired cover, insufficient or reused escrow, wrong tenant,
revocation, stale mirrors, concurrent requests, duplicate events and uncertain finality.
Until the matrix and source-backed receipts are complete, report backing as
UNVERIFIED and the financial release as NOT_READY, never universally guaranteed.

This document authorizes no payment, policy purchase, vault mutation or automated
transfer. Human financial approvals remain separate from AI/runbook deployment
controls. Existing controls must not be bypassed to satisfy these requirements.

## Read-Only Backing Record Assessment

[PaymentBackingEvidence](../../KoreNet.API/Services/PaymentBackingEvidence.cs) is
integrated into the existing `POST /api/banking/insurance/record-assessment`
response through [InsuranceEvidenceService](../../KoreNet.API/Services/InsuranceEvidenceService.cs).
The optional `backingRecords` request property carries a tenant/payment identity,
three distinct vault-role IDs, operation/version, required reservation horizon,
escrow reservation, insurance record and exactly four mirror receipts:
master to escrow, escrow to master, master to insurance, insurance to master.

The assessor compares exact decimal amounts without rounding, record identity and
currency, escrow status and expiry, loaded insurance claim/coverage/fund IDs,
coverage dates and recorded limits, hash-reference consistency, mirror direction,
unique event IDs, operation/version and freshness. Mirror observations must not be
future-dated or precede reservation creation. The current record-consistency
threshold is five minutes, returned as `maximumMirrorAgeSeconds: 300`; it is not
evidence of an externally agreed SLA. Assessment time must be UTC.

Results are `EVIDENCE_MISSING`, `RECORD_DISCREPANCIES`, or
`SUPPLIED_RECORDS_CONSISTENT`. Every result explicitly reports
`evidenceSource: SUPPLIED_RECORDS_NOT_AUTHENTICATED`, `backingVerified: false`
and `financialExecution: false`. The insurance response continues to report
`coverageVerified: false`. Hash syntax and matching references are not signature
verification. Supplied tenant/vault/operation fields are not authenticated ownership.
Insurance record checks remain separately visible and must not be replaced with
the supplied-record consistency result.

The existing controller audit and event publication include backing status and
failed check codes, not the supplied evidence bundle. Existing authentication and
no-store response handling are retained. No new payment execution endpoint,
reservation mutation, insurer approval, mirror publisher or bank call is added.
Payment and transfer dispatch paths do not yet enforce these checks. Authoritative
read adapters, ownership bindings, signature checks, durable mirror delivery and
finality-aware reservation lifecycle remain requirements before operational use.

Verification: 54 tests in `InsuranceWrapServiceTests` passed with zero skips,
including missing backing, expiry/horizon, tenant/payment/currency conflicts,
amount discrepancies and malformed/duplicate/stale mirror evidence. The API
compiled successfully. A temporary local compile filter excluded the unrelated
`TreasuryReservationServiceTests` file because it references an unavailable
`ComputeRequestHash` member; no full-project test pass is claimed, and that filter
is not part of the release. No live backing or deployment was verified by these tests.

## Consolidated Deployment Checklist

Status: NOT_READY. This checklist includes the requested release dependencies;
inclusion does not mean they are implemented, provisioned or deployed. Record
PASS only against fresh, source-linked evidence for the exact target revision.

### Release Artifacts

| Component | Source/build evidence | Required next evidence |
| --- | --- | --- |
| Seven payroll surfaces | [Build 34703999461](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34703999461) succeeded for `558d676b7342efa757de7478c0c67d7796fca186`; its correlation-bound receipt validates seven immutable image references and `deploymentPerformed=false` | Verify registry digests, platform manifests, source provenance, vulnerability/SBOM policy and exact target/rollback pairing before proposing rollout |
| API backing assessor | [PR #7272](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7272) merged as `766456eae66ee9f94fcdaf60162291475a29d5f8` | Separate API image built from reviewed source, configuration and actual API upstream identification; it is not one of the seven payroll images |
| Verification-only executor | [PR #7278](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7278) merged as `bec8cad3ae9661ee1bb991287e889788dcec8704`, reviewed head `3e40cfc88f6145a2ec9fd2a0df6f6d07dd91cca3` | Revalidate final merge: earlier isolated tests covered `6e0da552518d660a4cffeb1962e7e9f848f2f39f`, not the changed review head. Build, scan, preserve executor evidence, then use separately approved rollout |
| Additional card modules | Expanded scope and ingress records above | Canonical workload/container/source mapping, per-module immutable builds, verified adapters and separate approvals; never append arbitrary targets to the seven-image runbook |

Downloaded payroll receipt SHA-256:
`e9c64127ec133b262733788576444d79bc6bdeced17f5beffdc95d705a56c623`.
Retrieve the retained workflow artifact
`korebank-payroll-images-build-receipt-a336d4de-5fe2-4d38-b1e0-310b75ab203e`
and validate its content and hash before reuse. A tag, screenshot, local image ID
or workflow title alone is not an immutable deployment receipt.

### Required Gates

- [ ] **Scope and version:** enumerate every included module and its owning source,
  build context, application container, sidecars and desired GitOps revision.
  Preserve main's KCM1-to-KCM2 BFF upstream correction; do not include stale local
  nginx configuration or unverified dependency lock changes.
- [ ] **Ingress and SPA:** one canonical exact-host owner in the effective controller
  configuration; explicitly reviewed aliases, wildcard precedence, paths, ports,
  TLS/SNI and DNS. Verify the intended SPA title/assets and API JSON semantics,
  including authenticated deep pages. HTTP 200 or a login page alone is insufficient.
- [ ] **Upstream chain:** map each ingress to Service, selector, EndpointSlice,
  ready pod UID, ReplicaSet/Deployment or StatefulSet owner and serving container.
  Resolve HTTP/gRPC named ports and all SPA API dependencies; check NetworkPolicy,
  DNS and egress. Do not conflate same-name services in different namespaces.
- [ ] **Identity:** verify service-account subject, tenant/client binding, federation
  issuer/audience, injected token configuration, RBAC and required resource access.
  Check each application and sidecar separately. Do not assume a workload-identity
  label proves a successful exchange; do not expose secrets or use identity changes
  to bypass an application's authentication or maker-checker policy.
- [ ] **Equipment and capacity:** verify assigned node/VMSS identity, schedulability,
  conditions, resource headroom, placement constraints, volumes/CSI, readiness and
  disruption/autoscaling policies. Kubernetes node metadata does not prove physical
  hardware, HSM or external network equipment readiness; require owner evidence
  for dependencies outside the observable cluster.
- [ ] **Configuration and persistence:** verify reviewed non-secret configuration
  and secret references, required schemas/migrations, connection permissions,
  tenant mappings and durable storage. For the assessor, verify
  `InsuranceEvidence:TenantFunds:<tenantId>` and the `InsuranceEvidence` data-source
  reference without publishing connection values. Local fixtures are not production
  evidence. Apply migrations only through their approved, backed-up paths.
- [ ] **Rollback:** attest the intended rollback digest to the correct ready workload
  and validate schema compatibility. The earlier UMA observation showed two ready
  pods with different digests under one tag; recheck and obtain an evidence-backed
  recovery decision rather than arbitrarily selecting one. Repository aliases for
  image IDs must be verified in the registry, not replaced by string manipulation.
  Rechecked on 2026-09-12: pods `uma-9bf86b6f5-9q4wt` and
  `uma-9bf86b6f5-qk7s2` both specify `uma:7.7.7`, but report digests
  `effcdec50ce0eee341a0621d7737790ea479d4089fea11597f39018e9ea393a7`
  and `3f9bf7819d93155b0a4173873fe07569fb49f9bf7a66f475e980982b44d51009`,
  respectively. Their nodes `aks-bytescache-38197709-vmss000025` and
  `aks-newnodepool1-33887011-vmss00000t` both report `linux/amd64`.
  OS/architecture differences do not explain this mismatch; registry provenance
  and an approved recovery baseline remain required. No digest was selected.
  ACR manifest reads on the same date resolve the first digest to an OCI index
  whose `linux/amd64` child is
  `06c4eeea036edb313106c1d01b5bc2cddb691130da08849e199acb0ebc6c9dc2`,
  not the second pod's digest. That child's config digest is
  `037fac2bcb38695057d3d29bc994a4dd72ff482dce6938fadd8990f6859fed49`;
  the second pod's manifest config is
  `6a65d67197d0331d98c2f6019cc7b33ef34dcc50389f238eb764f1f296f44a71`.
  Ordered layer descriptors also differ. This establishes different image
  artifacts, not which application version is correct or safe for recovery.
  Sources: `az acr manifest show -r korenetsacr -n uma@sha256:<digest>`
  for the index and both platform manifests; the second config was independently
  re-read. No image was run and no registry or workload state was changed.
  The payroll rollout now requires every selected pod to match the expected replica
  count and digest, with unique UIDs and a controller ownership chain back to the
  Deployment. Deployment generation and replica counts must have converged.
  **Permission prerequisite:** its ReplicaSet ownership lookup requires
  `list replicasets.apps` in `default` and `korenet`. The payroll-specific RBAC
  manifest does not grant this directly. Read-only live inspection on 2026-09-12
  confirmed existing grants through `default/crm-benjii-search-rollout-executor`
  (Role UID `4ebe2732-ffd3-4aff-886e-59f156e28649`, binding UID
  `70b8e8d4-821b-4a41-9167-a62b9690b260`) and
  `korenet/korepulse-rollout-executor` (Role UID
  `948a6d4a-d6a5-42ba-b76e-cda3ddada557`, binding UID
  `b1fdfe1e-45cc-4c88-8975-df3e6f773aa3`). Both bindings target
  `korenet-copilot/mcp-runbook-executor-sa` and grant pod and ReplicaSet listing.
  No additional grant is indicated by these records; the bootstrap authorization
  checks must still pass using the actual executor identity. The live
  `default/mcp-runbook-executor-mesh-deploy` binding targets `mcp-eventbus-sa`,
  unlike the repository declaration, and is not evidence of executor access.
  No RBAC expansion or live change was performed.
- [ ] **Executor evidence:** follow the
  [storage preservation procedure](../../deploy/k8s/mcp-runbook-executor/README.md)
  before any executor replacement if pod-local evidence remains. Verify each
  source pod's export and independent durable recovery copy; retain evidence on
  failed migration. Do not assume the previous emptyDir observation is current.
- [ ] **Event fan-out:** verify each intended producer/topic/subscription/consumer,
  tenant isolation, correlation/causation, schema, idempotency, retry, dead-letter
  and replay handling with authorized non-financial probes. Require consumer
  acknowledgements, not just successful publication. Verify Teams delivery and
  SignalR connections/subscriptions where configured; otherwise report not configured.
- [ ] **Health indicators:** show source timestamps, freshness and stage-specific
  status. Probe transport, application, persistence and downstream dependencies
  separately. Missing, stale, conflicting or unauthenticated evidence cannot light
  a green indicator. Do not replace real probes with synthetic healthy responders.
- [ ] **Financial backing:** complete the escrow/insurance/master-vault requirements
  and per-payment-path test matrix above. Supplied record consistency remains
  unverified backing; no automatic reserve, mirror mutation or financial execution
  is authorized by an infrastructure rollout.
- [ ] **Final validation and approvals:** run tests on the exact merged candidate,
  verify images contain its required assets, perform authenticated desktop/mobile
  and protocol checks, and review all failed/skipped gates. Capture a fresh
  parameter-bound approval and exact confirmation for each runbook; executor must
  recheck PNR/kill-switch and nonce. Build approval is not rollout approval.
- [ ] **After rollout:** verify deployed digests, replica generation, actual mounts,
  external routes, dependency signals and consumer acknowledgements; retain the
  correlated completion or rollback receipt. An accepted job or initial readiness
  count is not release completion.

### Test Evidence Update

The stale local treasury test-visibility issue was repaired; main already had
`InternalsVisibleTo`. The three stale FNB exception assertions were corrected in
[PR #7275](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7275).
The subsequent unfiltered local API run passed 463 tests, zero failures/skips.
The full shared-worktree executor run passed 1,039 tests across 134 suites,
zero failed/pending tests, and typechecking passed. These supersede the earlier
local test-exclusion workaround, but are not evidence of a clean build of later
merged revisions, live dependencies or verified financial backing.