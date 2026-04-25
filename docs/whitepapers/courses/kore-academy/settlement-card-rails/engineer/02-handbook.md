# Kore Academy — Settlement, Card & Rails — Engineer (KN-E-SCR) — Student Handbook

## 1. Abstract

This handbook focuses on rail-system design and hardening. It examines how wire,
card, settlement, failover, fee, finality, and dispute systems fail and how
Engineers redesign them to preserve sovereign payment truth.

## 2. Sovereign Pillars

1. Engineer for attributable corridor truth.
2. Engineer for safe card boundaries.
3. Engineer for deterministic failover.
4. Engineer for explicit finality.
5. Engineer for bilateral reconciliation.
6. Engineer for forensic dispute quality.

## 3. Historical & Doctrinal Context

Payment-rail systems become dangerous when summary status outruns message truth,
fee consequences are hidden, token boundaries blur, or finality is ambiguous.
Engineer work exists to make those failure modes structurally harder.

At Engineer level the candidate is no longer judged only on defect detection.
The task is to redesign the rail so the defect becomes harder to create,
harder to hide, and easier to review. That means joining message design,
settlement timing, fee attribution, dispute storage, and failover behavior into
one coherent engineering claim.

Engineering doctrine in this track therefore asks a more severe question than
operations: `if this corridor is stressed, rerouted, partially failed, or
politically pressured, does the design still preserve sovereign payment truth?`
Any design that can be made to look correct only in the happy path is weak
engineering.

## 4. Module Deep-Dive

### 4.1 RailSync hardening

- Message integrity, translation correctness, and cover-payment linkage.

### 4.2 KoreCard hardening

- Token boundary integrity, dispute evidence quality, and PCI-safe workflows.

### 4.3 KoreSettlement hardening

- Settlement-window enforcement, correspondent truth, and finality services.

### 4.4 KoreBridge and rails-plane hardening

- Route selection correctness, fee exposure, and on-ramp policy controls.

## 5. Engineering Design Surfaces

### 5.1 Message Truth and Translation Integrity

Engineers must preserve lossless meaning between source messages, translated
payloads, and internal envelopes. A corridor that succeeds operationally while
corrupting reference linkage or fee meaning is structurally unsafe.

### 5.2 Card Boundary Engineering

Card systems require strict containment between PAN-bearing surfaces, token
stores, evidence systems, and dispute workflows. Boundary failure is not only a
security problem; it also damages later reviewability and chargeback truth.

### 5.3 Settlement and Finality Design

Engineers must separate processed, acknowledged, settled, and final states with
exactness. Finality cannot be inferred from UI confidence or workflow progress.

### 5.4 Route, Fee, and Failover Logic

Failover decisions must preserve both service continuity and fee truth. An
alternate route that conceals materially different costs or correspondent
semantics is not an acceptable resilience design.

### 5.5 Perpetual Ledger-Rail Sync

Engineers must design the corridor so that ledger state, rail state, and
supervisory views remain converged under replay, retry, failover, and delayed
settlement conditions. Perpetual sync means no surface is allowed to become the
silent owner of truth: UETR lineage, internal ledger identifiers, UV sync
status, event-bus emissions, and Graph API projections must all be provably
linked and reversible.

Two-way integration is mandatory. The ledger must be able to explain every rail
claim, and the rail layer must be able to explain every ledger mutation.
Engineers should treat the event bus as the attributable transport for change
propagation, not as a substitute truth store. Graph API surfaces may project
state for review and coordination, but they must never outrank source messages,
ledger evidence, or authoritative reconciliation outcomes.

### 5.6 Forensic Dispute Systems

Dispute tooling must preserve chronology, evidence immutability, and actor
attribution. If the case store is too thin to reconstruct a chargeback or
authorisation dispute, the design is defective even if transactions continue to
clear.

## 6. Cross-Module Flows

1. Wire failure to deterministic failover review.
2. Card dispute to forensic tooling redesign.
3. Finality-service defect to settlement postmortem.

### 6.1 Cross-Module Design Rule

Engineers should expect defects to cross module boundaries. Weak message
linkage can later become weak settlement proof. A bad failover rule can later
become hidden fee harm. Thin dispute storage can erase the evidence needed to
prove a card or corridor claim. Design review must therefore follow the whole
failure chain, not just the module where the symptom first appears.

### 6.2 Sync Unification Rule

No corridor redesign is complete until the candidate can show how message
identity enters the rail plane, becomes a ledger event, is republished over the
event bus, and is projected into UV and Graph API consumers without forking the
constitutional truth. A strong answer names the source of truth for each hop,
the idempotency key, the replay rule, and the reconciliation path when one
projection lags or diverges.

## 7. Failure Modes to Engineer Against

1. Message summaries outranking source records.
2. Route selection concealing fee or timing consequences.
3. Token vault boundaries leaking into evidence or support tooling.
4. Finality services using convenience states instead of doctrinal states.
5. One-sided reconciliation treating local balance confidence as settlement
	truth.
6. Dispute systems preserving resolution outcome without preserving chronology.

## 8. Regulatory & Standards Anchors

At Engineer level the question is whether technical design still upholds message
integrity, card security, dispute sufficiency, and regulator-grade settlement
truth under scale and stress.

### 8.1 Source Message Supremacy

Design must never allow dashboards, cached status layers, or management
summaries to outrank the source message and its binding evidence.

### 8.2 PCI-Safe Architecture

PCI-safe design requires more than storage segregation. It also requires
evidence and debugging workflows that do not accidentally contaminate review
surfaces with sensitive material.

### 8.3 Finality as Engineering Obligation

Finality is an engineering concern because the platform's structural design is
what determines whether processed, acknowledged, settled, and final can remain
distinguishable under failure.

## 9. Governing Refusal and Hardening Discipline

Engineers must state not only what redesign they prefer, but what current design
claim is disqualified and why. A hardening proposal that never names the unsafe
path leaves too much room for cosmetic remediation.

### 9.1 Refusal as engineering integrity

Refusal matters because weak message linkage, hidden fee consequence, blurred
boundary design, or ambiguous finality can still look operationally successful.
The engineer must reject those designs before a corridor normalises them.

### 9.2 Hardening as proof-bearing redesign

Hardening is complete only when the new design can be proven under stress,
failure, or replay conditions and can still be rolled back safely if the change
introduces a new constitutional defect.

## 10. Concept Catalogue

Expanded focus: `Pacs008Envelope`, `Mt103Framing`, `CoverPaymentChain`,
`CardAuthorisation`, `PANVaultToken`, `SettlementWindow`, `RailFailoverPlan`,
`DriftContract`, `SettlementFinality`, `UETRLineage`, `UVSyncState`,
`EventBusMirror`, `GraphProjectionContract`, and `ChargebackDossier`.

### 10.1 Working vocabulary candidates must defend

Candidates should use terms such as `disqualifying defect`, `hardening
principle`, `proving test`, `fee consequence`, `finality ambiguity`, and
`rollback note` precisely. Weak engineering answers usually substitute vague
language about robustness or performance.

## 11. Worked Exemplars

1. Hardening weak message linkage.
2. Refactoring PAN isolation boundaries.
3. Designing tariff-aware route failover.
4. Rebuilding finality certification logic.
5. Hardening chargeback evidence storage.

### 11.1 Exemplar defence pattern

Candidates should rehearse each exemplar using five anchors:

1. The design claim being tested.
2. The disqualifying defect.
3. The hardening principle.
4. The proving test.
5. The residual risk and rollback note.

## 12. Design Review Method

When reviewing an engineering proposal, candidates should write down:

1. The design claim being made.
2. The failure mode the design is supposed to prevent.
3. The evidence surface that proves it works.
4. The route, fee, finality, or boundary consequence if it fails.
5. The rollback or redesign path if the design is rejected.

This keeps design review constitutional rather than aesthetic.

## 13. Reporting Standard

Engineer findings should read like actionable hardening notes. A strong report
names the defect early, explains the redesign principle, states the proving
test, and records the residual risk without drift into generic reassurance.

Minimum report structure:

1. Design claim and disqualifying defect.
2. Hardening principle.
3. Proving test and expected evidence.
4. Route, fee, finality, or boundary consequence.
5. Residual risk and rollback note.

## 14. Common Pitfalls & Corrective Doctrine

1. Designing dashboards that outrank messages.
2. Allowing alternate-route success to conceal fee impact.
3. Treating tokenisation as one-time configuration.
4. Overclaiming finality from processing state.
5. Reconciling from one ledger only.
6. Weak drift thresholds.
7. Cosmetic dispute tooling.
8. Poor regression coverage around cutoffs.
9. Treating event-bus consumers or Graph API projections as authoritative.
10. Losing UETR-to-ledger linkage during replay or failover.

The corrective doctrine is consistent: preserve source-message truth, make fee
and route consequence visible, keep finality exact, protect boundary integrity,
prove sync convergence with a falsifiable test, and prove the redesign with a
falsifiable test.

## 15. Exam Preparation Map

Expect design reviews, threat-model questions, and labs requiring candidate-
built corrective packages.

Preparation should emphasise writing testable hardening logic rather than
describing what a careful engineer might generally do.

## 16. Reading List

Practitioner artefacts, Academy engineering doctrine, standards, and cross-track
payment materials.

## 17. Closing Statement

The Engineer handbook equips candidates to shape sovereign payment systems that
remain attributable, secure, tariff-aware, and finality-legible.