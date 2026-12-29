# M10: K-ALEF offline evaluation integration

Campaign #9817, workstream #9835, integration PR #9814.

This integration provides a dependency-free, deterministic benchmark
evaluator plus a durable local artifact/review journal for ESSL, ALIE and
RCE. A separately reviewed artifact can be recorded through the canonical
K-ALEF registry and feedback pipeline in an isolated ephemeral instance.
It does **not** replace `services/kalef/`, connect to a live worker, submit
external feedback, train models, certify outcomes, or deploy candidates.

## Run locally

```sh
python ESSL/integration/kalef_evaluation.py \
  ESSL/integration/examples/kalef-south-africa-banking.json \
  --profile standalone --tenant synthetic-bank-lab --compartment za-banking

python -m unittest discover -s ESSL/integration/tests -p 'test_kalef_evaluation.py' -v
```

The example is entirely synthetic; its evidence/dataset digest values are
illustrative placeholders, not hashes verified against real datasets or
bank records.

## Input contract

The versioned JSON manifest has exactly these fields:

| Field | Meaning |
|---|---|
| schema | `essl/kalef-evaluation/v1` |
| classification | `SIMULATED` only |
| scope | profile, tenantId, compartmentId (must exactly match the independently supplied local scope) |
| engine | ESSL, ALIE, or RCE |
| runId, scenarioVersion, hypothesisRef | bounded identifiers |
| datasetDigest | caller-provided SHA-256 reference for the paired holdout dataset |
| baseline, candidate | distinct versions and evidence digest references |
| metrics | 1–100 unique paired holdout metrics, each with direction, baseline, candidate, maxRegression, minImprovement |

Measurements and thresholds use bounded decimal strings, not binary floats.
A positive signed delta denotes improvement in the specified direction. Any
metric outside its permitted regression tolerance makes the combined result
REGRESSION; otherwise a threshold-reaching improvement is
CANDIDATE_IMPROVEMENT. The remaining case is NO_MATERIAL_CHANGE. These
classification names are local test results, **not** K-ALEF verified outcome
classes. Declaring a holdout does not prove holdout independence.

Canonical input and receipt digests allow reproducible comparisons and
deduplication. The receipt digest covers the receipt before the digest and
review draft fields are appended, and is not a signature. The local
`kalefReviewDraft` uses canonical K-ALEF feedback fields
(`services/kalef/models.py::FeedbackSubmitRequest`):
`channel=telemetry`, `sentiment=REQUIRES_REVIEW`, null outcome class, and a
local evidence digest. It intentionally omits agentId and submittedBy.
A separately authenticated and authorized repository/service integration
would have to bind the agent and actor, verify scope, resolve evidence, and
authorize submission. No such transport is present.

## Profile and promotion boundaries

All four profile values are accepted for offline evaluation, using
separately supplied scope; none can transmit or promote an artifact. The
standalone path needs no KoreNet services. SaaS, sovereign, and hybrid
production identity, storage, egress and cross-compartment isolation are
**not implemented by this module**; adapters must enforce those guarantees
at authenticated trust boundaries before invoking it. The module's scope
matching alone is not tenancy authentication.

K-ALEF's canonical improvement lifecycle and independent evidence gates
remain unchanged. The receipt is SIMULATION_REVIEW_ONLY, unverified, with
external submission and production promotion explicitly false. No positive
financial reinforcement, approval, independent certification, or bank
settlement evidence is generated.

## Durable local artifact-to-feedback workflow

The new paired artifact contract uses schema
`essl/kalef-paired-artifacts/v1`. It accepts a bounded list of explicitly
synthetic holdout case IDs and numeric features, a metric policy, and
baseline/candidate versioned per-case results. The engine outputs must both
cover exactly the same case set and metric policy. Dataset and evidence
digests are computed from canonicalized features and results rather than
supplied as asserted hashes. Metric means are rounded to eight decimal
places (half-even). A second `guard:` metric for each measure evaluates
the worst paired case, so a favorable mean cannot hide a severe
individual regression. Holdout independence and source identity remain
unverified.

The example `examples/kalef-paired-artifacts.json` contains authored
synthetic ALIE outputs, not a live bank balance, actual ALIE telemetry,
or a claim of source-engine execution. The contract also accepts ESSL and
RCE artifacts; their actual engine producers are separate prerequisites.

The workflow uses only the local journal and an explicit local review
decision. Each journal is bound to exactly one profile, tenant and
compartment; a reused path with another scope is rejected. Ingestion is
idempotent; approved or rejected decisions are terminal; successful
recording is replay-safe; a failed bridge leaves the approved checkpoint
recoverable. Stored artifact receipts are recomputed on read before any
review action. The local file and its directory are trusted resources and
must be protected by the deployment's operating-system identity.

```sh
python -m pip install pydantic==2.10.4
BASE="--journal /tmp/essl-review-demo.sqlite --profile standalone --tenant synthetic-bank-lab --compartment za-banking"
RESULT=$(python ESSL/integration/kalef_workflow.py $BASE ingest \
  ESSL/integration/examples/kalef-paired-artifacts.json)
printf '%s\n' "$RESULT"
# Inspect the result before recording an explicit local review:
DIGEST=$(printf '%s\n' "$RESULT" | python -c \
  'import json,sys; print(json.load(sys.stdin)["receipt"]["receiptDigest"])')
python ESSL/integration/kalef_workflow.py $BASE review "$DIGEST" \
  --reviewer local-operator --decision APPROVE_LOCAL_REVIEW
python ESSL/integration/kalef_workflow.py $BASE record "$DIGEST"
python ESSL/integration/kalef_workflow.py $BASE status
python -m unittest discover -s ESSL/integration/tests -p 'test_kalef*.py' -v
```

Recording invokes `services/kalef/essl_local_bridge.py` in a separate local
process, using the real AgentRegistry, FeedbackSubmitRequest and
FeedbackPipeline with a fresh MemoryStore and non-network event collector.
The bridge verifies receipt digest/classification, derives a synthetic
local agent identity and accepts only the canonical neutral
REQUIRES_REVIEW draft. It never reports a verified outcome, calls an
improvement/release pipeline, uses Azure SQL, connects to Service Bus or
changes live agent permissions. Its feedback instance is ephemeral; the
SQLite journal alone provides durable local history. Operator review is a
locally recorded decision, not authenticated approval or independent
certification. Do not send these artifacts to global K-ALEF without a
separately authorized, tenant-bound and independently verified service
interface.

## Remaining M10 work for managed/live integration

- Wire actual ESSL, ALIE and RCE run artifacts into the paired artifact producer
  after their runtime model contracts and M01/M02/M09 services are available.
- Verify authenticated K-ALEF service/worker discovery; implement approved
  transport, persistence, and receipt reconciliation with independently
  verified source provenance and scoped identities.
- Verify holdout provenance, broader drift/regression suites, approval and
  rollback workflows, profile end-to-end tests, and portal integration.
- Obtain independent MQSGA assessment and governed release evidence.

The dedicated CI workflow runs the offline test suite. Local test success
does not establish managed-profile, live-worker, or production readiness.

## Managed worker inbox (M10, opt-in)

The shared evaluator and artifact normalization now live in
`services/kalef/essl_evaluation.py` and `essl_artifacts.py`; the local CLI
continues to use the exact same code. The existing K-ALEF container includes
the worker client and producer binding. No API route or MCP grant is added.

| Source engine | Binding | Required source export |
|---|---|---|
| ESSL | `EngineBinding("ESSL", inbox)` | versioned baseline/candidate stress-case outputs |
| ALIE | `EngineBinding("ALIE", inbox)` | versioned **simulation** liquidity evaluation outputs |
| RCE | `EngineBinding("RCE", inbox)` | versioned baseline/candidate scenario metrics |

The bindings accept only the paired-artifact JSON contract with the exact
engine, profile, tenant and compartment. They do not convert live financial
telemetry into synthetic evidence. Once source runtime export is implemented,
a separately authorized service/job invokes the binding, not the public API
and not a direct data-layer bypass from ALIE.Module. For example:

```sh
# Run under an approved SQL Workload Identity; this is an example, not a live action.
python services/kalef/essl_bindings.py --engine ALIE --profile standalone \
  --tenant synthetic-bank-lab --compartment za-banking submit \
  ESSL/integration/examples/kalef-paired-artifacts.json
# An independently bound reviewer uses the same scope and invokes:
# ... review <receiptDigest> APPROVE_SIMULATION_REVIEW
# A bound producer/reviewer/worker may use: ... status <receiptDigest>
```

The additive `db/azure-sql/131_kalef_essl_worker.sql` migration installs
the inbox, identity-binding table, scoped stored procedures and append-only
history. All operations are bound to the current **database principal SID**,
not to caller-asserted identity. It installs no identity, entitlement, grant
or production configuration. The DB owner must approve exact independent
PRODUCER, REVIEWER and WORKER mappings per engine/profile/tenant/compartment,
grant only the necessary procedure EXECUTE permissions, and verify that
these principals have no direct table writes or broader impersonation rights.
A producer cannot review its own artifact, and a worker cannot claim its own
submission or review. Do not enable on a shared broad database principal.

States: PENDING_REVIEW → READY → LEASED → RECORDED; a rejection is terminal.
Two-minute database leases fence completion; expired leases are reclaimed,
retryable failures use bounded backoff, and the fifth failed or abandoned
attempt is dead-lettered. Invalid artifacts are dead-lettered immediately.
The worker recomputes the receipt and verifies scope/engine/reviewer before
calling the canonical K-ALEF neutral feedback pipeline with isolated
MemoryStore. The SQL transaction persists the neutral preview and receipt;
it does not persist a live global agent feedback row or grant reinforcement.
Unknown completion is reconciled by digest, never blindly resubmitted.
The immutable result and audit history are retained pending approved
retention/purge policy; use synthetic, non-personal artifacts only.

The existing K-ALEF worker invokes one inbox claim per maintenance cycle
when `KALEF_ESSL_WORKER_ENABLED=1`, `KALEF_REQUIRE_MSSQL=1`, and exact
`KALEF_ESSL_PROFILE`, `KALEF_ESSL_TENANT`, `KALEF_ESSL_COMPARTMENT`
are configured. It uses explicit Azure Workload Identity with the existing
SQL server/database settings; no connection-string override, credential
fallback, new deployment, or privilege grant. Default is disabled.
Enable only after approved migration, dedicated least-privilege identity,
independent review workflow, verified producer integrations and rollback
review. Disable the flag to stop new claims; an outstanding lease expires
for later recovery. Preserve SQL history on rollback.

The Python suite tests all twelve engine/profile paths, rejects invalid and
cross-scope claims and tests indeterminate completion. Dedicated CI runs
the migration twice and exercises principal isolation, review-before-claim,
idempotency, expired lease recovery and stale-token rejection against a
disposable SQL Server instance. This is not evidence of managed Azure SQL
or live engine delivery. Actual ESSL simulation/scoring, ALIE simulation
export and RCE runtime producers still require source wiring. The SQL
fixture must never be run on production.


## Computed simulation source bindings

`scenario_runtime.py` turns a strictly scoped `essl/scenario-run/v1`
request into the existing paired-artifact contract. Input context carries
region, industry, goal and product identifiers; the context and model
version are bound into the scenario digest. Both arms use the same
holdout; version hashes include each arm's normalized controls. No
source can supply precomputed outputs through this runtime.

- **ESSL:** six deterministic cascade rounds across financial,
  environmental and enterprise lanes with fixed, illustrative cross-lane
  coefficients and a normalized control budget.
- **RCE:** goal gaps after the same cascade, with normalized goal weights
  and explicit hypothetical intervention allocations. This is a new
  reference scenario/goal engine, not an assertion of institutional,
  geopolitical, or legal outcomes.
- **ALIE:** the native .NET driver builds directly against
  `ALIE.Module/Services/ScenarioRiskMath.cs`, extracted without changing the
  existing predictive service arithmetic. It evaluates the six existing
  scenario base probabilities and hypothetical volatility mitigation.
  The numerical outputs are model scores, not empirical probabilities,
  verified liquidity, or actual settlement activity. ALIE requires the
  compiled driver; there is no Python substitute.

The fixed model assumptions and thresholds are illustrative and not
calibrated. Results are SIMULATED and do not independently establish
holdout provenance, producer identity, model fitness, or business validity.
Run in an isolated lab (not a payment execution path).

```sh
# Repository root; generate the ALIE binary for the offline lab.
dotnet build ESSL/integration/alie-producer/AlieScenarioProducer.csproj \
  -c Release -o /tmp/alie-producer
# Generate computed, validated source output using an example.
python ESSL/integration/scenario_runtime.py \
  --profile standalone --tenant synthetic-bank-lab --compartment za-banking \
  ESSL/integration/examples/za-banking-essl-run.json > /tmp/essl-paired.json
# ALIE requires --alie-driver /tmp/alie-producer/AlieScenarioProducer.
# RCE uses ESSL/integration/examples/za-banking-rce-run.json.
# For an authorized scoped producer identity only, submit the exact output:
python services/kalef/essl_bindings.py --engine ESSL --profile standalone \
  --tenant synthetic-bank-lab --compartment za-banking submit /tmp/essl-paired.json
```

The producer remains a bounded one-shot job; production scheduling,
dedicated per-scope identities, permissions, managed SQL migration, source
artifact storage/retention, independently reviewed policy, deployment and
runtime verification remain governed release steps. The native driver is
a trusted executable supplied by the reviewed deployment, not by a
scenario request. The reference producer does not use ALIE live telemetry
or connect to the ALIE execution service.

