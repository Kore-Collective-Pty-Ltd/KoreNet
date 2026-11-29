# Canonical host-check handlers

## Current implementation evidence

See [KRPT implementation status](../../docs/krpt/README.md) for the 2026-09-14
Release receipt, two added UETR field controls, shared registry/approval repairs,
and explicit production gaps. The compiled inventory now reports 21 canonical
handler IDs in Common/Reconcile. Counts in historical sections below describe
their earlier runs; they are not current production-readiness claims.

## Legacy Omega paths

The Omega product/orchestrator names are not interchangeable with canonical handler
IDs. Omega Ultra is referenced by the VISIBILITY catalog domain; repairing its
legacy service does not register new `IKrptTriggerHandler` implementations.

`Common.Fabric/Services/OmegaUltraKrptService.cs` now generates unique GUID-based
record identifiers without slicing a short timestamp string, preserves exact
invariant decimal amounts, and honors pre-cancellation. Generated records retain
pending execution and explicitly mark unperformed schema, compliance, risk and
encryption checks as unverified rather than successful. Storage remains process-local.

`OmegaOmegaPrimeInfinityService.GetIntegrationStatusAsync` no longer treats a health
observation as proof of passport integration, sovereignty validation, synchronization
or security capabilities. The existing `CrossModuleIntegrationService` has no actual
health probe: it reports NOT_VERIFIED/unhealthy with no active integrations, rather
than manufacturing healthy results. A real health adapter is still required.

Omega Celestial and Transcendent orchestrators also contain state-changing service
calls. Those paths were not enabled or implemented by these read-only repairs.
OmegaFinal's shared product configuration is not proof of handler implementation.
No complete implementation, deployment, live-provider validation or certification
of these named families is claimed.

## Current implementation scope

There are nineteen concrete canonical handler IDs in the current Common/Reconcile
source: four host checks/assertions, two UETR assertions, two RECON assertions, catalog
validation, configuration drift, RSA verification, SLO breach, latency breach and
error-rate breach, retention assessment, recovery verification and recovery
reconciliation, duplicate-event assertion and integer metric ingestion. Source implementation does not establish deployment or complete
coverage of the catalog. Historical wave records below describe their own runs.

`KRPT.SYSTEM.DEGRADED` runs the host's configured `HealthCheckService` probes in
Validate mode. A nonempty Degraded or Unhealthy report supports the assertion and
emits `krpt.degraded.failed` through the existing infrastructure-error and Teams
alert path. The event suffix describes host condition, not failure to evaluate the
assertion. A Healthy report refuses with `EvidenceMismatch`; missing probes or
probe failure never establish degradation. Successful evaluation is conditional
on audit delivery. Results omit probe descriptions, exceptions and data.

The fixed `POST /api/krpt/system/degraded` endpoint inherits ZeroTrust and builds
the envelope from canonical metadata and server trace identifiers. The handler
validates its kind, risk, authorization, boundary, version and classifications.
Observe stays non-executing; LiveExecution and other unsupported modes refuse.
This does not implement remediation, detect a historical state transition, verify
all fleet services, establish source authenticity, or enable production execution.
Repeated validation runs may emit repeated observations; this read-only operation
does not provide persistent event deduplication.

Local verification for this addition: 43 focused host/runtime tests and 6,600
tests in the complete `KoreNet.Krpt.Tests` suite passed. Runtime tests use actual
controller and audit-sink code with isolated health, EventBus and Teams doubles;
they do not establish live delivery or middleware enforcement. The broader
catalog remains incomplete; no generic handler or successful placeholder was
registered for the remaining declarations.

The validation API now has eleven fixed routes. In addition to the four documented
validators, it exposes `POST /api/krpt/validate/latency-breach` and
`POST /api/krpt/validate/error-rate` under the same ZeroTrust policy and 2MiB limit.
The additional `retention`, `recovery-verify`, `recovery-reconcile` and
`duplicate-event` and `metric` routes share that prefix, authentication policy, request limit
and audit sink. All eleven use the
existing Teams channel configuration.

`KRPT.OBSERVABILITY.METRIC` accepts 1..10,000 signed integer samples with explicit
name/unit, strictly increasing UTC timestamps and tenant/entity/source/reference
binding. The fixed `POST /api/krpt/validate/metric` endpoint builds a Validate
envelope; the catalog remains Observe. Exact BigInteger totals avoid overflow.
Validated samples are copied and published to `sentinel-events` in chunks of at
most 100, followed by a completion event. Logs, Teams alerts and returned summaries
omit raw metric context. Null causation is accepted for chain-root envelopes.
Failure or cancellation prevents a successful result and attempts a bounded failure
audit. Partial publication and late delivery remain possible; retries are not
persistently deduplicated. Fractional/histogram metrics and source authenticity are
outside this supplied-integer-batch contract.

The metric implementation pass used four parallel workers with ten named checks
each, not forty separate agents. Its tests include real sink chunk payloads via
local transport doubles; no live deployment or provider certification is implied.

- `KrptLatencyBreachHandler`: explicit integer percentile 1..100, at most 10,000
  nonnegative microsecond samples, nearest-rank selection, and strict comparison
  against an explicit threshold. Policy and observation share source, metric,
  tenant, entity and a declared complete UTC window.
- `KrptErrorRateHandler`: explicit error classification and observation source,
  positive total count, bounded error count, and decimal threshold in [0,1].
  BigInteger cross-products avoid floating-point or division rounding. Equality
  is not a breach in either handler.

The observability operations validate supplied assertions in Validate mode; catalog defaults
are unchanged. They do not verify adopted policy, source authenticity or actual
window completeness. A supported breach is an executed assertion and still emits
an infrastructure alert. Results omit raw samples and evidence references.

`KRPT.DATA.RETENTION` assesses supplied duration, evaluation time, legal hold and
immutable-evidence flags. Unknown inputs refuse; eligibility never authorizes or
performs deletion. `KRPT.DR.VERIFY` requires equal nonempty supplied manifests;
`KRPT.DR.RECONCILE` reports exact missing, extra and changed counts in Reconcile
mode. Both recovery routes alert on divergence and refuse invalid or incomplete
manifests. They bind both manifest tenants, entities and sources at the API
boundary and replace caller trace/evaluation context with server-generated values.
Neither verifies file contents, actual restoration or source authenticity.

`KRPT.SECURITY.DUPLICATE_EVENT` supports a Validate-mode assertion when more than
one supplied observation shares the exact tenant/source/event identity. It reports
exact repeated-digest and conflicting-digest counts, treating SHA-256 hexadecimal
case equivalently. Inputs are bounded to 10,000 observations, copied before audit
callbacks, and tenant/source bound. Both supported and unsupported assertions emit
alerts; a supported assertion is not malicious-replay detection, payload digest
verification, persistent replay protection or authentication of the supplied events.
The catalog's Observe default remains unchanged. The fixed endpoint constructs the
Validate envelope and server trace identifiers; other handler modes refuse.

Retention logging failure still attempts a redacted failure audit. The shared
validation sink attempts EventBus and Teams delivery despite logger failure and
never reports success after a logging or delivery failure. Recovery error logging
cannot replace caller cancellation with an unrelated logger exception. Runtime
tests exercise these paths through the actual controller and sink with local
transport doubles; they do not establish live delivery or middleware enforcement.

## Five-pass implementation and repair

1. Implemented and tested the scoped duplicate-event handler using the existing detector.
2. Integrated its fixed authenticated route and typed shared audit adapter.
3. Bounded shared asynchronous EventBus/Teams waits by caller cancellation, including
  cancellation after a provider completes; external delivery can still finish late.
4. Enforced retention's exact contract version and recovery's canonical audit/data classifications.
5. Added mode, malformed-context, size, snapshot-isolation, logger-failure and cancellation-deadline tests.

These passes do not complete the full canonical catalog. The compensation-history
primitive does not execute `KRPT.SAGA.COMPENSATE`; supplied digest agreement does
not prove tampering or trusted provenance. Remaining lifecycle/state-changing
handlers require concrete domain adapters, authoritative records and applicable
approval controls. None are counted as implemented by a generic refusal or success
wrapper. No production deployment or live integration verification is implied.

## Catalog-wide conformance and handler hardening

`KrptConformanceTests.Every_trigger_has_explicit_registration_and_refusal_contract`
generates ten independently reported cases for every declaration in the actual
catalog: exact lookup, raw-catalog domain membership, enum/classification metadata,
missing-handler refusal in Validate/LiveExecution/Observe modes, registered Observe
suppression, duplicate registration, unknown identifiers and mismatched grants.
The current catalog produces 5,150 cases. These are dispatch and registration
checks, not 515 implemented domain adapters or ten new capabilities per trigger.
Test-only recording handlers perform no domain actions.

The implemented host, UETR, schema, RSA, SLO, latency and error-rate paths were
hardened against logger failures, unsanitized dependency exceptions and cancellation
during audit publication. Regression coverage includes pending sinks that ignore
cancellation and callbacks that cancel immediately before returning a completed
task. UETR handler/controller metadata is checked against its fixed catalog
contract. Underlying provider delivery may still complete after an asynchronous
wait expires; no exactly-once delivery or live-provider verification is claimed.

Missing domain handlers still require their actual evidence contracts, provider
adapters and domain-specific tests. Catalog-wide conformance does not remove that
implementation gap or confer authority to execute state-changing operations.

## Connector wave 30

Thirty bounded assignments inspected or changed existing connector surfaces.
Six assignments implemented code; the remaining assignments reviewed contracts,
consumers and failure paths. Parent validation is separate from worker reports.
This is not thirty newly implemented providers or completion of all integrations.

- `KoreReconcile.Services/Connectors/GenericHttpBankConnector.cs` implements the
  existing ACK, nostro, GPI and inbound read interfaces using configured gateway
  paths. GET-only HTTPS requests, origin/path checks, escaped parameters, exact
  decimal parsing, explicit timestamp offsets, bounded responses/retries/batches,
  disposal and caller cancellation are covered by offline HTTP tests. GPI requires
  explicit `onHold`; missing evidence is not equivalent to a negative observation.
- `BankConnectorRegistry` selects exact configured bank codes without fallback.
  Named scoped clients disable automatic redirects and cookies. Registration
  requires explicit `AuthType=None` and rejects unused credential references;
  authenticated providers need an implemented, reviewed authentication adapter.
  Do not use `None` to bypass a provider's authentication requirement. Independently
  constructed clients must also disable redirects before requests are sent.
- Sixteen existing core-banking gateway wrappers distinguish JSON `null` from a
  valid empty array in discovery, transaction and artifact reads. Wrappers with
  amount filters use invariant exact decimal formatting. These are existing
  gateway contracts, not newly certified native vendor integrations.
- Empty core-banking registry health is unavailable (503), not healthy. Caller
  cancellation propagates from core connector health checks; provider failures
  remain unsuccessful with sanitized diagnostics.

No provider calls, financial execution, posting changes or deployments were made.
Generic connector errors currently use local structured logging; this wave does
not establish EventBus/Teams delivery. Raw successful payloads are sensitive and
must not be logged or labelled redacted by consumers. Retrieval success is not
verification of ACK, debit, credit, settlement, source authenticity or completeness.

The registry is deliberately not connected to the existing polling state machine.
That consumer still needs independent evidence binding, real observation timestamps,
redaction and failure routing before it may safely use collected observations.
Native API versions/schemas, authentication adapters, tenant/resource entitlement
checks and live acceptance evidence remain required for provider completion.

## Implemented prerequisites

The following pure operations are implemented and tested separately. They are
not canonical handlers and must not inflate the handler count:

| Primitive | Scope |
|---|---|
| EvidenceDigestVerifier | Bounded canonical Base64 payload and exact SHA-256 agreement; no source authentication |
| SuppliedEventDuplicateDetector | Supplied scoped event repeats/conflicts; no persistent or malicious-replay detection |
| SuppliedRetentionAssessment | Explicit supplied policy/hold/expiry assessment; no deletion permission or execution |
| SuppliedRecoveryComparison | Supplied file-manifest counts and digest/size equality; no actual file reads or restoration proof |
| SuppliedCompensationAssessment | Supplied step/compensation completeness; no compensation execution or overall workflow success |

Retention results retain their original `Input`, including rejected input, and
must be treated as sensitive rather than logged wholesale. Empty manifest equality
does not prove any data was recovered. A declared complete history cannot reveal
omitted steps without independent expected-step evidence. Host authentication,
source/policy verification and redacted audit integration remain necessary before
stronger claims can be made.

Cancellation deadlines bound asynchronous waiting, not completion of an external
sink that ignores cancellation or blocks before returning a Task. Notification
delivery can remain ambiguous; no exactly-once audit guarantee is implied.

## Latest parallel validation

Fifty bounded read-only checks were requested and returned. Two responses did not
inspect their assigned boundary and are excluded from verification claims. The
remaining reports are static assessments, not test executions or added handlers.
The parent added runtime source/tenant rejection tests and extended actual Python
parity cases, and awaits child termination during parity-test cleanup. Final build
and test results must come from executed checks, not worker report counts.

## Completed Wave 40 Assignment Record

Forty workers completed the following exact-domain assignments in four parallel
batches of ten. A subsequent coverage check found CORRIDOR missing; a supplemental
W18 invocation assessed it. There were 41 invocations across 40 assignment slots.
All returned `NONE` for newly implemented trigger IDs and changed
no files. Their reports are bounded source assessments, not live verification or
proof that an implementation cannot exist elsewhere. Existing handlers were left
intact. No new test execution or implementation coverage is claimed for this wave.

The state-changing entries were assessment-only. Missing source authority,
approved policies, lifecycle rules, or input contracts were not invented to turn
declarations into apparent implementations. Implementing an always-successful
wrapper, a refusal-only class, or a narrower substitute does not resolve these
blockers.

| Worker | Exact domains | Required prerequisite for remaining handlers |
|---|---|---|
| W01 | SYSTEM | Authoritative lifecycle/configuration records and transition rules; preserve existing checks |
| W02 | IDENTITY, PARTICIPANT | Authenticated issuer, mandate, subject binding, validity and revocation evidence |
| W03 | CHAIN, ETH | Trusted chain/block-bound evidence, canonical membership, finality and reorg rules |
| W04 | GENESIS, BLOCK07 | Reproducible complete record hashes, trusted roots, uniqueness and authorization evidence |
| W05 | LEDGER_HYDRATION, LEDGER_MERGE | Typed provenance-preserving records and deterministic reconciliation/conflict rules |
| W06 | MONETARY_LEGACY | Adopted instrument mapping, exact conversion semantics and legal/accounting evidence |
| W07 | TOKEN | Bound mint/burn history, current supply and independently verified backing |
| W08 | GRU | Adopted valuation/peg formulas, verified reserves and executable market evidence |
| W09 | TREASURY | Authoritative account/backing evidence and snapshot/reconciliation contracts |
| W10 | ORACLE | Independent sources, authenticated signatures/provenance and complete quorum policies |
| W11 | BRIDGE | Independently verified source/destination amounts, assets, receipts and finality |
| W12 | RAILS | Approved schemas plus complete rail business, authenticity and lifecycle rules |
| W13 | UETR | Bound lifecycle/expiry/dispute evidence; preserve identifier-comparison handlers |
| W14 | UV | Authenticated source observations, independence, comparison and quorum rules |
| W15 | BANK, PARTNER | Approved provider-backed onboarding evidence, validity and acceptance criteria |
| W16 | PAYMENT | Authenticated bank artifacts, transaction binding and reconciliation semantics |
| W17 | SETTLEMENT | State-specific authoritative evidence, finality, reversal and completeness rules |
| W18 | LIQUIDITY, PAIR, CORRIDOR | Verified pool/pair evidence, formal corridor participation, route/liquidity predicates and exact comparison semantics |
| W19 | SWAP | Full legs, slippage, fees, liquidity, jurisdiction, market status and policy evidence |
| W20 | DEBT, GETBACK | Bound obligation/claim evidence, exact amounts and adopted legal/matching rules |
| W21 | KOREUP, TAXI | Authenticated lifecycle/driver/ride evidence and explicit transition semantics |
| W22 | ACB, AFRA | Jurisdictional authority, title/custody evidence and approved valuation rules |
| W23 | IFICH | Versioned rule-set contract, tenant-bound inputs and explicit unknown outcomes |
| W24 | DQS | Adopted full quality scope, thresholds, dataset evidence and missing-data semantics |
| W25 | BRYAN, RISK | Approved classification/analysis policies and evidence for every required check |
| W26 | LAURA, SAGA | Bound steps, transitions, approvals and complete compensation evidence |
| W27 | UBI | Adopted eligibility rules and verified identity/payment evidence |
| W28 | MEDICAL, EDUCATION | Approved coverage/credential rules with authentic issuer and subject evidence |
| W29 | PASSPORT, DIPLOMATIC | Competent-authority trust roots, credential binding, validity and revocation |
| W30 | TREATY, GOV | Authenticated legal/decision records and complete integrity/audit predicates |
| W31 | COMPLIANCE | Approved functioning providers with complete, authenticated, scoped responses |
| W32 | SECURITY | Replay/duplicate/tamper definitions and authoritative bounded history/baselines |
| W33 | CRYPTO | Separate signature/HSM failure evidence contract; preserve existing VERIFY |
| W34 | OBSERVABILITY | Complete bound windows, units, sampling/denominator and threshold rules |
| W35 | DR | Restoration-integrity scope, measured recovery evidence and comparison criteria |
| W36 | DATA | Record-bound legal holds, evidence classification and applicable retention policy |
| W37 | RECON | Full typed matcher adapter, source context, precision limits and parity rules |
| W38 | CERT | Scope-specific validation/scoring rules and authenticated certification evidence |
| W39 | NOTIFY, EMERGENCY | Authorized classified recipients/delivery evidence; exact pause scope and acknowledgments |
| W40 | SA, VISIBILITY | Real command adapters or authoritative complete visibility evidence; no sample outcomes |

The next implementation decision must supply a concrete operation contract for
an assigned domain: authoritative inputs and provenance, tenant/entity binding,
accepted outcomes, unknown/failure behavior, exact numerical and temporal rules,
and reproducible fixtures. Another wrapper around unsupported legacy behavior is
not a substitute. The individual component examples and earlier prerequisite
repairs are documented below; source observations do not establish live behavior.

`KrptSystemHealthCheckHandler` implements `KRPT.SYSTEM.HEALTHCHECK` by calling the
host's registered .NET `HealthCheckService`. It does not infer fleet-wide health,
execute runbooks, change infrastructure, or perform financial actions.

The API registers three concrete handlers with fixed POST routes, protected by
its existing `ZeroTrust` policy:

| Trigger | Route | Observation |
|---|---|---|
| `KRPT.SYSTEM.HEALTHCHECK` | `/api/krpt/system/healthcheck` | All registered host probes; empty set fails |
| `KRPT.SYSTEM.READINESS` | `/api/krpt/system/readiness` | Only probes tagged `ready`; empty set fails |
| `KRPT.SYSTEM.LIVENESS` | `/api/krpt/system/liveness` | Process responsiveness only; no dependency probes |

There is no caller-selected trigger, endpoint, or execution mode. The API loads
the published canonical catalog and creates a Validate envelope with the request
trace ID. Other triggers remain governed by their existing dispatcher behavior.
The catalog's Observe default is unchanged; ordinary Observe dispatches do not run
the handler.

## Runtime requirements

- Configure real host health checks, and explicitly tag readiness probes `ready`.
  An empty health/readiness check set fails explicitly. Liveness intentionally
  selects no probes and reports `host-process-only`, never dependency readiness.
- Configure `Krpt:HealthCheck:TeamsChannelId` (environment form:
  `Krpt__HealthCheck__TeamsChannelId`) to an existing notification channel ID.
  This is not a webhook URL or credential.
- The existing direct `ServiceBusEventPublisher` must be able to publish to
  `sentinel-events` and `korenet-infrastructure-errors`. This path does not accept
  Redis or gRPC fallback as proof of Service Bus delivery.
- The existing Teams notification service must deliver failure alerts. Bus
  publication failures also attempt a Teams alert and propagate to the caller.
- The canonical catalog is copied into API output and publish directories at
  `config/krpt/canonical-trigger-catalog.json`.

## Result semantics

`Executed=true` means the health-check operation ran and its audit was delivered;
it does not mean the host is healthy. `Detail` contains JSON with `scope: host`,
aggregate `status` and named check statuses. Healthy, Degraded, and Unhealthy are
reported without rewriting the result. Check descriptions, exceptions, arbitrary
data and connection strings are not returned or included in health audit payloads.
Non-healthy results emit infrastructure error events and Teams alerts.

Validate is the only supported handler mode. Observe resolves without running;
state-changing modes are refused. Repeat requests run a new read-only observation
and may produce fresh audit events; they are not a cached or exactly-once health
snapshot. No payment idempotency or execution authority is implied.

## Verification

`KoreNet.Krpt.Tests` covers healthy/degraded/unhealthy results, explicit empty-check
and transport failures, missing configuration, required audit delivery, canonical
dispatcher routing, DI registration, controller policy metadata and the actual
controller-to-health-check flow. These are local tests with fake transports;
they do not prove deployed ZeroTrust middleware, live Service Bus permissions,
Teams delivery, or production availability. Deployment and live verification are
separate operations.

## UETR identifier comparison

[KrptUetrMatchedHandler](../../KoreReconcile.Core/Validation/KrptUetrMatchedHandler.cs)
implements `KRPT.UETR.MATCHED`, and its `KrptUetrUnmatchedHandler` companion
implements `KRPT.UETR.UNMATCHED`, with the existing `UetrValidator.Compare` algorithm.
Each handler is instantiated per request with a typed immutable observation pair;
it is not a singleton holding another request's evidence. The API exposes only
`POST /api/krpt/uetr/matched` and `POST /api/krpt/uetr/unmatched`, protected by
`ZeroTrust`, with a 16KiB request limit.
There is no caller-selected trigger or execution mode, and no evidence URL/file
resolution. The authenticated principal must carry exactly one nonblank `tenant`
claim matching both observations' `organizationId`. This binds the supplied
tenant context; it does not prove ownership of a real transaction record.

The body has `canonical` and `observed` objects, each with:

| Field | Required meaning |
|---|---|
| `value` | Existing source UETR text; never generate a replacement for comparison |
| `evidenceReference` | Nonblank source record reference, distinct between the two observations |
| `sourceSystem` | Nonblank source identifier |
| `organizationId` | Exact authenticated tenant claim |
| `entityId` | Same nonblank entity identifier in both observations |
| `observedAtUtc` | Explicit UTC timestamp, not later than the request's server observation time |

Source labels, reference strings, entity associations, and timestamps are
caller-supplied claims. They are checked for consistency, not authenticated
against external evidence. No freshness policy beyond future-time rejection is
implied. UUID format follows the existing validator's 8-4-4-4-12 hexadecimal text
contract, not additional UUID version/variant or bank-issued provenance checks.
Comparison trims surrounding whitespace and compares case-insensitively while
leaving the supplied values unchanged. Truncation is a refusal, not a correction.

For MATCHED, valid matching identifiers return 200 with `Executed=true`; nonmatches
or invalid evidence return 422 and `EvidenceMismatch`. For UNMATCHED, only two
valid unequal identifiers return 200 with `Executed=true`; equal, malformed or
truncated identifiers are refused. `assertionSupported` distinguishes the requested
assertion from the raw `matched` comparison result. Confirmed mismatches and
contradicted assertions emit failure alerts; malformed input is never repaired.
Tenant-binding failure returns 403. `Detail` explicitly states
`caller-supplied-unverified`, identifier-only scope and `settlementVerified=false`.
It excludes raw UETRs, source references and exception text. The legacy validator's
raw-value logger is intentionally replaced with a null logger only inside this
adapter; the handler emits its own structured, redacted audit events.

Configure `Krpt:Uetr:TeamsChannelId` (`Krpt__Uetr__TeamsChannelId`) to an existing
Teams notification channel ID. The API reuses the direct Service Bus publisher:
start/completed events use `sentinel-events`, comparison failures use
`korenet-payment-errors`, and delivery/configuration failures attempt
`korenet-infrastructure-errors`. Failures attempt Teams alerts. Missing channel
configuration prevents comparison success and emits a configuration error;
delivery cannot be claimed when the channel or transport is unavailable.
Audit or alert delivery failure propagates rather than returning a success.

Both UETR handlers support Validate only. Repeat comparisons are new read-only
observations, not money-moving operations or exactly-once settlement events.
This does not implement `KRPT.UETR.RECONCILIATION` or
`KRPT.UETR.SETTLEMENT_EVIDENCE`. The three host-check handlers and these request-bound
handlers are five distinct canonical implementations, not a generic handler for
the whole catalog. Tests cover the actual controller/dispatcher/validator path
using transport fakes; deployed middleware, tenant tokens and live delivery are
not verified by those tests.

## Supplied-evidence validation handlers

The next implementation wave adds four bounded operations. They validate supplied
inputs only and do not elevate those inputs to trusted external facts. The API
uses four fixed `ZeroTrust`-protected POST routes under `/api/krpt/validate`, a
2MiB request limit, and exactly one authenticated `tenant` claim. Handler-level
input limits still apply. Configuration, crypto and SLO tenant values must match
that claim. The API sets canonical trigger metadata and Validate mode and creates
request correlation/message IDs; caller correlation fields are not authority.

| Trigger | Route suffix | Exact implemented operation |
|---|---|---|
| `KRPT.SCHEMA.VALIDATION` | `catalog` | Run `KrptTriggerRegistry.Load` against supplied `CatalogJson`, at most 1MiB UTF-8. Parser acceptance is not full JSON Schema validation, authenticity, or implemented-trigger coverage. |
| `KRPT.CONFIG.DRIFT` | `config-drift` | Compare explicit baseline/observed configuration JSON objects with tenant/entity/source binding, unique decoded keys, size/depth/node bounds and exact numeric-token comparison. Returns aggregate counts without keys or values. Equal input is a completed comparison, not detected drift. |
| `KRPT.CRYPTO.VERIFY` | `rsa-signature` | Verify exact supplied bytes with strict Base64, DER public-only SubjectPublicKeyInfo, RSA 2048-4096 bits, SHA-256 and PKCS#1 v1.5 padding. No fallback or signing. Valid signature is not trusted key/identity, signed request context, revocation or replay verification. |
| `KRPT.OBSERVABILITY.SLO_BREACH` | `slo-breach` | Compare supplied complete-window event counts against an explicit decimal objective using exact integer arithmetic. Equality is not breach. Unknown, empty, invalid, mismatched or incomplete evidence is refused; no clamping or rounding. |

Typed inputs are declared in their respective handler files in this directory.
No route reads caller-selected files, resolves evidence URLs, fetches keys, or
changes operational configuration. The drift input's request IDs and crypto
input's trigger/request IDs are overwritten by server-generated metadata; source
records are not rewritten. Preserve original source values separately.

Configure `Krpt:Validation:TeamsChannelId` (`Krpt__Validation__TeamsChannelId`) to
an existing Teams notification channel ID. `KrptValidationAuditSink` uses the
existing direct Service Bus publisher, emits routine audit to `sentinel-events`,
and failures, supported breaches and configuration divergence to
`korenet-infrastructure-errors` with Teams alerts. Audit contains redacted status
metadata, never configuration JSON, payload bytes, keys, signatures, or raw source
identities. Delivery failure prevents successful completion and attempts separate
infrastructure reporting. Missing Teams configuration is an explicit failure, not
a successful notification. Transport availability still needs live verification.

The implementation count now includes three host checks, two UETR assertions and
these four validators. Source presence, local tests, production wiring and live
deployment are separate measures; local tests do not establish live operation.

## Parallel-30 outcome and blockers

Thirty bounded tasks ran in this wave: four produced handler implementations,
two added negative-test files, and the remainder returned reviews or concrete
implementation blockers. Do not report thirty handlers or complete catalog
coverage. The four implemented handlers are connected through fixed API routes
and a concrete audit transport adapter; no placeholder backends were registered.

The following findings require domain contracts or underlying component repairs,
not generic successful handlers:

| Domain/trigger | Missing prerequisite |
|---|---|
| DQS.DATA.VALIDATE | Define whether success covers schema only or freshness, completeness, volume and duplicates. A schema-only wrapper does not establish full data quality. |
| ORACLE.STALE | Canonical invariant includes source diversity, signature, provenance, confidence and quorum; timestamp arithmetic alone cannot satisfy it without an approved narrower contract. |
| GENESIS.VERIFY / CHAIN.PROOF_VERIFIED | Trusted chain/block-bound roots, signature/provenance and uniqueness evidence; self-consistent supplied hashes are insufficient. The empty-proof verifier defect is repaired, but authoritative root resolution remains missing. |
| BLOCK07.VALIDATE_RECORD | Required legal/instrument/authorization fields and reproducible hash inputs are absent from the stored record contract. |
| RECON.MATCH/MISMATCH | Supplied-snapshot assertion handlers and fixed API/audit wiring now exist, as described below. External source authentication and live middleware/transport verification remain outstanding. |
| DR.VERIFY | Specify metadata readiness versus actual restoration integrity; timestamps and replica presence do not prove restoration. |
| CERT.SCORE | Approved shared-contract dependency and scoped input evidence; internal score labels must not claim regulatory certification. |
| SWAP.RISK_CHECK | Complete swap legs, slippage, fees, liquidity, jurisdiction, market status and policy evidence; current pretrade inputs omit mandatory controls. |
| UBI.ELIGIBILITY | Adopted eligibility rules and verified identity/block-consistent evidence; existing claim method transfers tokens and cannot serve as the read-only handler. |
| IDENTITY / PARTICIPANT / PASSPORT / DIPLOMATIC / TREATY | Authentic issuer/authority evidence with tenant, subject, revocation and lifecycle binding. Stored active/signed flags cannot substitute. |
| COMPLIANCE | Approved functioning sanctions/PEP provider with strict response completeness and provenance; default 501 or heuristic fallback cannot produce clearance. |
| DATA.RETENTION | Record-level legal-hold and immutable-evidence status plus retention policy binding; CRUD policy retrieval is not eligibility verification. |
| RAILS.MESSAGE_VALIDATED | Local XSD engine is repaired, but approved production schemas and complete rail-specific business/authenticity rules are still required. Schema conformance alone does not implement this trigger. |
| TREASURY.RESERVE_VERIFY | Authoritative backing evidence, freshness and comparison rules; internal snapshots are not reserve proof. |
| NOTIFY | Recipient/channel classification and authorization contracts; provider HTTP acceptance is not recipient delivery. |
| LAURA lifecycle | Bound execution/step/approval records; valid workflow structure alone does not prove a transition. |

Review also found existing shared-policy risks outside the new validators: the
`ZeroTrust` policy checks claim presence rather than proving both authentication
mechanisms; tenant claim equality does not establish record ownership; direct
controller tests do not exercise the actual authentication pipeline. Do not call
these endpoints externally security-verified until middleware integration tests
and review resolve those concerns. Dispatcher approval/grant correlation binding
and cancelled-operation terminal audit behavior also require dedicated review.
No shared approval or authentication policy was relaxed or silently replaced.

## Merkle verification prerequisite

[Genesis MerkleTreeBuilder](../../src/KoreNet.Genesis/MerkleTreeBuilder.cs) now
rejects null/default proofs, missing or non-hex SHA-256 hashes, negative indices,
missing/null siblings, excessive paths, and index/direction disagreement. Valid
generated singleton and odd-leaf proofs retain the existing UTF-8 hexadecimal
concatenation algorithm. Hash text is not silently normalized. The 31-sibling
limit corresponds to the builder's nonnegative `int` leaf-index/tree-size range.

`VerifyProof(proof)` establishes structural and hash consistency only.
`VerifyProof(proof, expectedRoot)` additionally requires exact agreement with a
separately supplied root. Callers must obtain that root from approved, chain/block-
bound evidence; this overload does not authenticate it. The current proof format
does not include leaf count, so neither overload proves the original tree's size
or distinguishes an odd-leaf duplication from an actual identical sibling.
No new canonical handler is counted for this prerequisite repair, and no chain,
financial, signing, or deployment operation is performed.

## ISO schema validation prerequisite

[IsoMessageValidator](../../src/Kore.ISO20022/Validation/IsoMessageValidator.cs)
now uses .NET XSD validation rather than accepting messages based on marker
strings. Configure `Iso20022:SchemaDirectory` and explicit
`Iso20022:SchemaVersions` mappings from a supported message type to its reviewed
full version, for example `pacs.008` to `pacs.008.001.08`. This example is a naming
contract, not a recommendation of a version for any bank or rail.

Each mapped version requires a corresponding `<version>.xsd` in the configured
directory, with target namespace `urn:iso:std:iso:20022:tech:xsd:<version>` and a
global `Document` element. Relative schema directories resolve from the application
base directory, not the shell's current directory. Mappings and schema files are
trusted deployment configuration, not caller-controlled inputs. The configured
version must match the full requested type or its eight-character message family.
No versions are selected implicitly. No production XSDs were present in the
searched workspace; tests use deliberately synthetic schemas only.

Missing or invalid schemas, unmapped types, disabled validation, wrong namespaces,
missing elements, invalid types and unexpected elements are rejected. DTDs and
external resolution are prohibited; message `xsi:schemaLocation` cannot select a
schema. Includes, imports and redefinitions are explicitly unsupported, not
silently loaded. Supply approved self-contained schemas; do not flatten or alter
bank schemas without review. Input XML is limited to two million characters and
local schema files to two MiB. Returned errors contain no raw message data,
filesystem paths, or XML exception details.

The previous substring `GrpHdr` check is removed: required structure must be
defined by the pinned schema, so comments cannot satisfy it. `INVALID_ELEMENT`
is no longer a magic rejection token and is allowed where an XSD string permits
it. XSD conformance is not signature verification, external provenance, bank
acceptance, complete rail-business validation, or successful processing.

[IsoMessageProcessor](../../src/Kore.ISO20022/Services/IsoMessageProcessor.cs)
previously fabricated a timestamp transaction ID after validation. It now returns
an explicit unavailable-adapter failure without claiming submission. This is not
an implemented processing handler and does not increase canonical coverage.
Deploying this repair intentionally changes acceptance behavior: the existing
`AddIso20022Services` host must be supplied approved schemas before messages can
validate. The processor remains unavailable until a separately governed real
adapter exists. Host error/audit routing must handle these failure results; this
standalone library does not introduce cloud credentials or claim alert delivery.

## Reconciliation matching prerequisite

[KoreRecon matching](../../services/korerecon/matching.py) now rejects two empty
source lists, duplicate IDs within either source, non-object records, and blank
or non-string IDs/keys. It does not coerce or trim identifiers. Distinct records
may share a matching key, and the same ID may appear once in each source. A
single empty source still produces the existing missing-side breaks.

All output ordering, including unmatched external breaks, is deterministic under
source permutations. Source records and original identifier strings are unchanged.
Record-conversion errors do not echo supplied values. The event-sourced domain
rejects malformed identifiers before adding record events; a legacy duplicate
encountered during matching cannot complete the run or change its version.

These checks establish consistency of supplied comparison inputs, not their
authenticity, completeness of a statement period, correct entity grouping,
transaction finality, or available funds. Existing amount/tolerance semantics and
matching policy are preserved. Context-independent `Money` arithmetic and a typed
Python and C# source-context adapters are now implemented below; canonical runtime
integration remains outstanding. No money
movement or live state change is performed by the pure matching function. Local
domain/API tests use service test fixtures, not production persistence or alerts.

### Implemented snapshot comparison prerequisite

[compare_snapshots](../../services/korerecon/evidence.py) accepts immutable
`ReconciliationRequest`, `SourceSnapshot` and `ReconciliationRecord` inputs and
calls the existing matcher. Both sources must bind to the request's tenant,
entity and uppercase currency, have distinct evidence references, assert
completeness, and share an explicit UTC window. Observations must be at or after
window end and no later than the supplied evaluation time. These are consistency
checks, not authenticated ownership, completeness, freshness or source independence.
An authenticated host must supply the tenant and evaluation time.

The adapter requires an explicit tolerance and policy reference, at most 10,000
records per source, bounded context strings, and decimal-string amounts with at
most 128 digits and the existing currency scale. Floats, exponent notation,
nonfinite values, excessive precision, mismatched contexts, duplicate record IDs
and two empty sources fail explicitly. One empty side retains missing-side breaks.
The policy reference identifies supplied rules; it does not establish adoption.

[Money](../../services/korerecon/money.py) addition/subtraction use a fresh
operand-sized decimal context with precision-loss traps. Absolute value and fixed
scale serialization no longer use ambient rounding. Matcher candidate distances
use the same exact operations. Tests reproduce and guard against lost cents on
large amounts under both default and deliberately low decimal precision.

The adapter returns the complete matcher result with correlation/causation/time
and explicit false flags for authenticity, completeness, policy and settlement
verification. Results contain record IDs and amounts; do not log them as audit
events. This pure adapter performs no I/O, persistence or notifications. Its host
must provide access control and redacted audit/error routing. It is not counted as
a canonical RECON handler before dispatcher and runtime integration tests.

### C# snapshot comparison and parity

[SnapshotReconciliation](../../KoreReconcile.Core/Validation/SnapshotReconciliation.cs)
implements the same pure comparison contract using `BigInteger` minor units rather
than C# `decimal`. The 128-digit input bound, currency scales, exact-first matching,
nearest-candidate selection, mismatch consumption and missing-side results follow
the Python adapter. Source amounts are not rounded; output uses fixed currency
scale, including signed-zero source formatting. Equal-distance candidates retain
amount/identifier order. Identifiers sort by Unicode scalar value to match Python,
not UTF-16 code-unit order.

The C# input requires UTC timestamps representable at microsecond precision for
Python interoperability and rejects malformed UTF-16. Supplied records are copied
into parsed local values; callers must not mutate their input collections during
comparison. Cancellation is checked before work and within matching loops. The
primitive does not publish events, authenticate evidence, or alter source records.

[SnapshotReconciliationTests](../../KoreNet.Krpt.Tests/SnapshotReconciliationTests.cs)
execute the actual Python adapter in a bounded local subprocess and compare full
matching results, including all supported currencies, large amounts, signed zero,
Unicode ordering, one-sided empty sources, and deterministic generated cases.
The tests require Python on PATH, or `KRPT_TEST_PYTHON` pointing to the test
interpreter. No Python process is launched by the production C# primitive.
Cross-language parity establishes algorithm compatibility, not real-world source
authority or settlement.

### Canonical RECON assertions

[KrptReconHandlers](../../KoreReconcile.Core/Validation/KrptReconHandlers.cs)
adds two request-bound implementations using the exact comparison above:

- `KRPT.RECON.MATCH` asserts zero breaks across the supplied snapshots, including
  matches within the explicitly supplied tolerance. It does not assert zero variance.
- `KRPT.RECON.MISMATCH` asserts at least one amount or missing-side break.

Both require the catalog's `Reconcile` mode and retain InternalTruth provenance.
They do not write records, mark settlement complete, or resolve discrepancies.
Contradicted assertions and malformed evidence return an explicit refusal. A
supported mismatch is a completed assertion operation and still emits an error
audit/Teams alert. Output contains aggregate counts and verification-limit flags,
not IDs, matching keys, references, amounts or the detailed comparison report.
Cancellation attempts a terminal audit with an independent five-second deadline.

[KrptReconController](../../KoreNet.API/Controllers/KrptReconController.cs) exposes
`POST /api/krpt/recon/match` and `/api/krpt/recon/mismatch`, with `ZeroTrust` policy
and a 2MiB request limit. Each requires exactly one authenticated `tenant` claim
matching both snapshots. Request fields are `entityId`, `currency`, `tolerance`,
`tolerancePolicyReference`, `internal`, and `external`. Snapshot and record fields
follow the C# records above using camelCase JSON. Correlation, tenant and evaluation
time are supplied by the server; callers cannot select trigger or execution mode.
Tenant equality binds supplied context, not ownership of external bank records.
Status 200 means the requested assertion is supported; 422 means unsupported or
invalid evidence; 403 rejects tenant binding.

The shared `KrptValidationAuditSink` and its existing
`Krpt:Validation:TeamsChannelId` configuration provide redacted Service Bus and
Teams delivery. Missing configuration or failed delivery prevents success.
Tests exercise real controller/dispatcher/comparison paths with transport fakes,
not the deployed authentication middleware or live transports. These two source
implementations bring documented canonical coverage to eleven; neither adds
external-evidence verification nor proves deployment. Other RECON lifecycle
triggers remain unimplemented by this change.

## Earlier parallel investigation follow-up

Forty bounded read-only worker investigations were performed for the requested
parallel wave. Those reports are research, not implementations or executed tests.
Several workers used an incorrect domain-number offset, and one could not resolve
the SWAP assignment; UBI and SWAP are therefore not assessed by this wave. Do not
claim complete domain coverage from the worker count.

The following are concrete reuse candidates, not registered handlers. Each needs
its domain-specific input and evidence contract before implementation. An evidence
reference must not become an arbitrary URL/file fetch or a reason to infer trust.

| Candidate | Existing code | Remaining contract |
|---|---|---|
| Genesis internal consistency | [GenesisAnchorService](../../src/KoreNet.Genesis/GenesisAnchorService.cs) | Resolved anchor JSON and independent trusted evidence; hash consistency is not signature/finality proof |
| Evidence completeness | [EvidenceCompletenessEvaluator](../../KoreNet.Ledger.Core/Services/EvidenceCompletenessEvaluator.cs) | Authoritative transaction set, required evidence types, UTC window and exact context binding |
| Data schema drift | [checks.py](../../services/omega20/data-quality-intelligence/dq/checks.py) | Explicit expected/observed schemas; reject duplicate columns and absent evidence |
| SLO budget/burn analysis | [errorbudget.py](../../services/omega20/slo-intelligence/slo/errorbudget.py) | Approved objective/window and complete valid observation counts; empty input cannot establish compliance |
| Disaster recovery readiness | [readiness.py](../../services/omega20/dr-intelligence/dr/readiness.py) | Source-backed backup inventory and observation time; metadata scores do not prove restore integrity |
| Reconciliation comparison | [matching.py](../../services/korerecon/matching.py) | Scoped source pairs, duplicate rejection, units, explicit tolerance policy and provenance; agreement is not external settlement |

Review the actual function and its negative tests before wrapping any candidate.
Do not reuse a method merely because its name says verify/reconcile: worker reads
found examples with hardcoded results, writes, assumed confirmations, or empty
evidence accepted as success. Financial execution, identity changes and approval
actions are not replaced by read-only success handlers. The dispatcher continues
to refuse missing implementations explicitly.