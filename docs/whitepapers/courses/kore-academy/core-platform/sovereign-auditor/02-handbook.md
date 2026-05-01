# Kore Academy — Core Platform — Sovereign Auditor (KN-SA-CP) — Student Handbook

## 1. Abstract

This handbook prepares candidates to review the Core Platform as an evidentiary system. The Sovereign Auditor must determine whether claims about admission, execution, custody, spendability, signing, and deployment readiness are actually proved. The role therefore values independence, exactness, and disciplined refusal above speed or familiarity.

## 2. Sovereign Pillars

1. Audit what is proved, not what is intended.
2. Demand exact state names and authority boundaries.
3. Preserve chain of evidence from ingress to ledger closure.
4. Reject undocumented exceptions.
5. Distinguish operational explanation from audit sufficiency.

## 3. Audit Frame

The auditor reviews KoreNet.API, KoreOrchestrator, KoreVault, RailSync, LICK, KoreChain, and KORS.GoLive artefacts as one joined record. Audit does not stop at module ownership. It asks whether the complete claim stands.

The auditor therefore works in three simultaneous dimensions: runtime fact,
recorded evidence, and constitutional permissibility. A runtime may appear
healthy while its evidentiary chain is incomplete. An operator may describe the
correct doctrine while the actual packet omits the decisive proof. A release
may be technically possible while still being unlawful under KORS.GoLive. The
auditor must separate these dimensions and refuse to let one compensate for the
failure of another.

Audit posture also means preserving adversarial distance. The candidate is not
there to help the platform pass. The candidate is there to determine whether a
claim deserves to stand after hostile review by treasury controllers, Board
reviewers, corridor operators, and future auditors who were not present when the
event occurred.

## 4. Audit Surfaces

### 4.1 Ingress and Admissibility

Audit whether signature, identity, policy, and corridor evidence justified admission or denial. Confirm replay handling and idempotency evidence.

### 4.2 Execution and Compensation

Audit whether a saga completed, compensated, or remains ambiguous. Require proof, not narrative reassurance.

### 4.3 Custody and Authority

Audit lock evidence, release authority, freeze handling, and reconciliation sufficiency. Confirm FROZEN remains TransactionState 12 and that external lift authority is documented.

### 4.4 APO and Evidence Progression

Audit whether VISIBLE, DEPENDABLE, AVAILABLE, and SPENDABLE transitions were justified. Identify missing anchors or contradictory proofs.

### 4.5 Signing and Policy Binding

Audit LICK envelopes for actor, counterparty, validity window, and algorithm floor or ceiling. A valid cryptographic artefact with an invalid policy binding remains non-compliant.

### 4.6 Readiness and Deployment Governance

Audit KORS.GoLive packets as binding deployment artefacts. A missing observability proof is an audit defect, not a minor release note.

## 5. Evidence Classes

### 5.1 Primary Runtime Evidence

Primary runtime evidence includes signed requests, ledger-confirmed state
transitions, receipt bundles, event traces, and configuration snapshots taken
at the time of decision. This evidence is preferred because it reduces reliance
on retrospective explanation.

### 5.2 Derived Review Evidence

Derived review evidence includes dashboards, summary reports, post-incident
write-ups, attestation memoranda, and review packets assembled after the fact.
Derived evidence is useful but never sufficient on its own when the primary
runtime record is absent.

### 5.3 Governance Evidence

Governance evidence includes KORS.GoLive sections, approval records, release
authority notes, exception approvals, and Board-backed attestations. These
prove that an action was not only technically possible but lawfully authorised.

### 5.4 Contradiction Handling

When evidence classes disagree, the auditor must record the contradiction
explicitly. Contradiction is itself a finding. It is never acceptable to choose
the most convenient artefact and silently ignore the rest.

## 6. Audit Method

### 6.1 Claim Framing

Start by writing the exact claim under review. Examples include: `the payment
was admissibly accepted`, `the saga compensated completely`, `the release was
lawfully authorised`, or `the corridor was ready for go-live`.

### 6.2 Minimum Proof Set

For each claim, identify the minimum proof set. This should name the decisive
artefacts required for acceptance, not a broad pile of possibly relevant files.
The absence of one decisive artefact is usually more important than the
presence of ten supporting narratives.

### 6.3 State and Authority Check

Confirm that state names, ownership boundaries, and approval authorities are
described exactly. The auditor may not accept invented states, softened freeze
language, or implied authority.

### 6.4 Closure Determination

Close the review only when the claim is either accepted, rejected, or clearly
held pending additional proof. Ambiguous closure is an audit failure because it
leaves downstream actors free to misstate the result.

## 7. High-Risk Failure Patterns

### 7.1 Narrative Substitution

Teams often replace missing proof with fluent explanation. Auditors must detect
when a confident narrative is being used to cover evidentiary absence.

### 7.2 State Inflation

Another common defect is premature promotion of state, especially when teams
want customer-facing success before anchor, settlement, or compensation proof is
complete.

### 7.3 Authority Drift

Shared credentials, inherited approvals, and corridor urgency can all create
authority drift. The auditor must insist on named, lawful, recorded authority
rather than plausible organisational familiarity.

### 7.4 Governance Downgrading

Go-live gates, policy reviews, and freeze rules are often described as
operational hygiene. They are constitutional controls. Downgrading them to
advice is a serious audit concern.

## 8. Common Audit Findings

1. Success asserted from API response alone.
2. Compensation claimed without full receipts.
3. Corridor or policy rationale omitted from denial evidence.
4. Chain proof lag ignored in final status reporting.
5. Shared signing responsibility weakening actor accountability.
6. Freeze handling described with unsupported state names.
7. Readiness packets treated as advisory.

Each finding must be written with three components: what was claimed, what was
actually evidenced, and what corrective doctrine is required before the claim
may be accepted.

## 9. Reporting Standard

Every formal finding should contain:

1. The exact claim under review.
2. The decisive evidence accepted or rejected.
3. The doctrinal standard applied.
4. The classification: accepted, rejected, blocking, non-conformant, or
	evidence-pending.
5. The minimum corrective packet required for re-review.

Findings should be readable by a later reviewer with no memory of the original
meeting. If the result depends on hallway context, the finding is incomplete.

## 10. Regulatory and Standards Anchors

### 10.1 Audit Sufficiency as Sovereign Requirement

The auditor's task is not merely to inspect local controls. It is to determine
whether the entire claim remains reviewable across time, personnel change, and
hostile scrutiny.

### 10.2 Identity and Counterparty Continuity

Named identity and counterparty continuity matter to audit because they prevent
the platform from reconstructing authorisation after the fact.

### 10.3 Freeze-Lift and External Authority

Freeze handling carries external-authority implications. A lawful freeze state
without lawful lift evidence remains blocked, regardless of operational
pressure.

### 10.4 Readiness as Binding Law

KORS.GoLive is not a planning aid. It is binding release doctrine. An omitted
section or unsigned variance is an audit defect that survives technical success.

## 11. Worked Audit Scenarios

1. Duplicate UETR denial review.
2. Premature APO promotion review.
3. Vault release-without-authority review.
4. Policy revocation mid-flight review.
5. Go-live section failure review.

For each scenario the auditor must identify the claim under review, the minimum
evidence required, and the reason the claim must be accepted, rejected, or held
pending further proof.

## 12. Reading List

1. Sovereign Auditor syllabus.
2. Core Platform Engineer handbook.
3. Core Platform Architect handbook.
4. KORS.GoLive section matrix.
5. Replay and idempotency doctrine.
6. LICK policy-binding note.
7. Vault authority doctrine.
8. APO promotion doctrine.
9. Sovereign audit sufficiency note.
10. External-authority freeze-lift doctrine.

## 13. Closing Statement

The Sovereign Auditor must be difficult to satisfy for the right reasons. That is the integrity of the role.
