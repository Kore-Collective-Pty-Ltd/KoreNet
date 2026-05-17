# Kore Academy — Settlement, Card & Rails — Architect (KN-X-SCR) — Student Handbook

## 1. Abstract

This handbook treats the sovereign payments plane as constitutional architecture.
It shows how Architects define source-message policy, route and fee doctrine,
card-boundary governance, finality policy, correspondent discipline, and
regulator-facing assurance across the Kore Nation.

## 2. Sovereign Pillars

1. Architecture pre-decides what later counts as trustworthy corridor evidence.
2. Governance and fee topology must align.
3. Finality and route-failover powers must be explicitly designed.
4. Summary views must be kept subordinate by doctrine.
5. Assurance surfaces must be board- and regulator-legible.
6. Cross-track dependencies must be consciously governed.

## 3. Historical & Doctrinal Context

Architectural failure in this track appears when route choice hides economics,
token policy weakens, finality becomes ambiguous, or correspondent doctrine
fragments by corridor. Architects treat those issues as constitutional design
questions rather than implementation noise.

Architects in this track determine what future corridors are allowed to claim
as true. They decide which record outranks which summary, which fee consequence
must be visible before reroute approval, which finality states may be exposed to
customers or regulators, and which assurance packet is sufficient for Board
review. These are not refinements after engineering; they are the constitution
that later engineering must obey.

The architect therefore works one layer above runtime mechanics. The question is
not only `can this route work?` It is `what doctrine must exist so that every
route, every fee outcome, every token boundary, and every finality claim remains
lawful, legible, and reviewable across the Kore Nation?`

## 4. Module Deep-Dive

### 4.1 RailSync doctrine architecture

Architects define what counts as canonical message truth across PACS.008,
MT103, and cover-payment chains.

### 4.2 KoreCard doctrine architecture

Architects govern token policy, PCI boundaries, dispute evidence handling, and
authentication expectations.

### 4.3 KoreSettlement doctrine architecture

Architects decide cutoff policy, finality evidence, balance discipline, and
exception governance.

### 4.4 KoreBridge and rails-plane doctrine architecture

Architects govern route selection, fee matrices, CBDC and RTGS on-ramp policy,
and alternate-rail doctrine.

## 5. Architectural Governance Surfaces

### 5.1 Source-message supremacy

Architects define which message and evidence surfaces count as canonical. A
summary service may be useful, but doctrine must ensure it never outranks the
source message and its binding evidence chain.

### 5.2 Route and fee authority

Route doctrine must determine not only where traffic may go, but who is allowed
to approve materially different fee consequences and what evidence must be kept
when that route choice changes the economics of the transaction.

### 5.3 Finality policy

Architects decide the doctrinal thresholds for processed, acknowledged,
settled, and final. If those thresholds are weak, later incident handling will
be weak even if every service behaves exactly as implemented.

### 5.4 Token and boundary governance

Card-boundary policy must specify where sensitive material may appear, what may
be abstracted into evidence systems, and which surfaces remain too sensitive to
be copied into support or dispute tooling.

### 5.5 Board- and regulator-facing assurance

Architects must design assurance that a Board or regulator can understand
without relying on hallway explanations from engineering staff. If a design is
only legible to insiders, the architecture is incomplete.

## 6. Cross-Module Flows

1. Route-governance approval for a new corridor family.
2. Finality-policy redesign after a disputed settlement.
3. Cross-track payment dependency review spanning Treasury and Compliance.

### 6.1 Cross-track design rule

No architect answer should treat this track as self-contained. Route doctrine
touches Treasury. Dispute doctrine touches Compliance and Assurance. Finality
policy touches settlement and customer truth. Candidates should always name the
other tracks that inherit the ruling.

## 7. Architect Decision Method

Architect rulings in this track should be written in five parts:

1. The doctrinal question under review.
2. The authoritative message, route, fee, or finality rule.
3. The allowed path and forbidden path.
4. The evidence and retention duties created by the ruling.
5. The Board, regulator, and cross-track consequences if the ruling is applied.

This method prevents polished but non-operative policy.

## 8. Regulatory & Standards Anchors

Architects interpret payment and card standards as design obligations on message
truth, dispute quality, settlement timing, and assurance visibility.

### 8.1 Message and settlement standards as design law

Message standards matter because they define what may be claimed later about the
transaction. Architects must preserve their evidentiary value rather than bury
them under summary or convenience layers.

### 8.2 Card and boundary obligations

Card standards matter because token and PCI decisions shape what evidence can be
handled safely, what support teams may see, and whether later disputes remain
reviewable.

### 8.3 Regulator-legible architecture

The architecture should make it possible for an external reviewer to understand
why a route, fee, finality, or dispute outcome was allowed without reverse
engineering internal folklore.

## 9. Governing Refusal and Ratification Discipline

Architects must state not only what payment policy allows, but what it forbids
and who may ratify any variance. A policy that names the preferred path without
the forbidden path becomes corridor folklore rather than sovereign doctrine.

### 9.1 Refusal as payment-truth protection

Refusal matters because route pressure, tariff drift, and political urgency
often arrive before the evidence chain is complete. Clear refusal doctrine keeps
commercial comfort subordinate to lawful payment truth.

### 9.2 Ratification as visible authority

Ratification matters because material fee, finality, and boundary changes must
be attributable to named authority. If a corridor can materially change payment
economics without a ratifiable path, the architecture is weak.

## 10. Failure Modes to Architect Against

1. Summary dashboards becoming de facto authority.
2. Fee matrices that change behavior without explicit approval doctrine.
3. Finality definitions collapsing into one vague success concept.
4. Token policy that weakens boundary review.
5. Assurance designed for operators rather than reviewers.
6. Cross-track dependencies named only after a failure.

## 11. Concept Catalogue

Expanded at this level: `Pacs008Envelope`, `Mt103Framing`, `CardAuthorisation`,
`SettlementWindow`, `RailFailoverPlan`, `DriftContract`, `SettlementFinality`,
`ChargebackDossier`, and `CorridorFeeMatrix`.

### 11.1 Working vocabulary candidates must defend

Candidates should use terms such as `authoritative surface`, `forbidden path`,
`fee consequence`, `finality threshold`, `ratification authority`, and
`review-facing assurance` precisely. Weak architect answers usually replace
these with vague claims about resilience or customer experience.

## 12. Worked Exemplars

1. Designing source-message policy across three corridor families.
2. Refactoring route doctrine after hidden fee drift.
3. Designing stronger finality governance.
4. Building board-facing assurance for dispute and settlement quality.
5. Defining token and PCI policy that survives audit.

### 12.1 Exemplar defence pattern

Candidates should rehearse each exemplar in five anchors:

1. The doctrinal question.
2. The authoritative rule.
3. The allowed and forbidden paths.
4. The assurance and retention consequence.
5. The ratification and cross-track consequence.

## 13. Reporting Standard

Architect memoranda should tell a corridor what source is authoritative, what
route powers exist, what fee consequences require approval, what finality claim
is lawful, and what evidence must be preserved if the decision is later
challenged. If another corridor could read the memo and still improvise, the
memo is too weak.

Minimum report structure:

1. Doctrinal question and authoritative rule.
2. Allowed path and forbidden path.
3. Fee, finality, and boundary consequence.
4. Review-facing assurance and retention duties.
5. Ratification authority, reopening event, and cross-track inheritance.

## 14. Common Pitfalls & Corrective Doctrine

1. Allowing summary systems to outrank messages.
2. Treating finality as an implementation detail.
3. Leaving route and fee governance ambiguous.
4. Designing token systems without explicit boundary doctrine.
5. Ignoring cross-track dependencies.
6. Designing assurance only for operators.
7. Allowing tariff policy to drift corridor by corridor.
8. Failing to specify retention clearly.

The corrective doctrine is consistent: keep source truth explicit, make route
and fee authority visible, define finality thresholds exactly, and ensure the
policy remains legible to future hostile review.

## 15. Exam Preparation Map

Architect assessment focuses on doctrine setting, authority allocation,
source-message policy, and regulator-legible assurance.

Preparation should emphasise writing ratifiable policy, not merely describing a
good architecture. Strong answers sound like usable sovereign memoranda.

## 16. Reading List

Engineer artefacts, Academy architecture doctrine, payments standards, and
cross-track whitepapers.

## 17. Closing Statement

The Architect handbook equips candidates to define the constitutional shape of
sovereign payment systems, not merely their mechanics.