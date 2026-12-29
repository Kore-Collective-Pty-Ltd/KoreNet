# M10: K-ALEF offline evaluation integration

Campaign #9817, workstream #9835, integration PR #9814.

This first implementation slice provides a dependency-free, deterministic
benchmark evaluator for ESSL, ALIE and RCE. It produces a local, simulated,
non-executing K-ALEF review receipt. It does **not** replace
`services/kalef/`, create a worker, submit feedback, train models, certify
outcomes, or deploy candidates.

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

## Remaining M10 work

- Wire actual ESSL, ALIE and RCE run artifacts into the manifest producer.
- Verify authenticated K-ALEF service/worker discovery; implement approved
  transport, persistence, and receipt reconciliation with independently
  verified source provenance and scoped identities.
- Verify holdout provenance, broader drift/regression suites, approval and
  rollback workflows, profile end-to-end tests, and portal integration.
- Obtain independent MQSGA assessment and governed release evidence.

The dedicated CI workflow runs the offline test suite. Local test success
does not establish managed-profile, live-worker, or production readiness.
