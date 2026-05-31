# Kore Academy — Core Platform — Engineer (KN-E-CP) — Mock Examination Bank

## 1. Abstract

This mock examination bank prepares candidates for the written and oral assessment surfaces of the Core Platform Engineer credential. Questions test technical decomposition, operational judgement, evidentiary literacy, and doctrinal correctness.

## 2. Sovereign Pillars

1. Evidence outranks optimism.
2. Policy outranks convenience.
3. Cryptography outranks assertion.
4. Concordance outranks surface success.
5. Refusal is valid when evidence is absent.

## 3. Examination Instructions

Candidates must answer in formal institutional English. Every answer that
refers to runtime state must identify the relevant module, state boundary, enum,
or evidence type. Unsupported opinions receive no credit. Total examination
time budget is 180 minutes: 45 minutes for Section A, 60 minutes for Section B,
40 minutes for Section C, and 35 minutes for Section D. Candidates may consult
the issued glossary and standards packet only. They may not consult personal
notes, external systems, or runtime dashboards during the written sitting.

## 4. Section A — Short-Answer Questions

1. State the valid APO sequence.
Model answer: VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE.

2. What algorithm forms the LICK service-to-service signing floor?
Model answer: HMAC-SHA256.

3. What algorithm and custody posture form the sovereign signing ceiling?
Model answer: RSA-4096 in HSM-backed custody with FIPS 140-3 Level 3 posture.

4. Which module governs the APO promotion logic?
Model answer: RailSync, specifically the UniversalVisibilityService path.

5. Which module owns ingress admissibility?
Model answer: KoreNet.API.

6. What does a duplicate UETR trigger?
Model answer: Replay and idempotency checks leading to deterministic refusal of duplicate processing.

7. What integer value corresponds to TransactionState FROZEN?
Model answer: 12.

8. Does a LEGAL_HOLD enum member exist in the canonical transaction-state set?
Model answer: No.

9. What does KoreOrchestrator guarantee about step plans?
Model answer: Each step must complete with evidence or compensate with evidence; no acceptable half-state exists.

10. What does a valid signature fail to prove on its own?
Model answer: Policy permissibility and full sovereign admissibility.

11. Name the five ledgers considered in concordance review.
Model answer: Edge, core, vault, chain, and rail.

12. What is the format requirement for UETR values?
Model answer: UUIDv4.

13. Which module publishes sovereign chain receipts?
Model answer: KoreChain.

14. What is the first duty of the Engineer under uncertainty?
Model answer: Preserve fail-closed posture.

15. What does KORS.GoLive govern?
Model answer: The 19-section autonomous activation pipeline for deployment readiness.

16. What must exist before SPENDABLE can be asserted?
Model answer: Full alignment of policy, custody, chain, corridor, and evidentiary conditions.

17. What is the purpose of a CorridorManifest?
Model answer: To constrain corridor traffic by asset, jurisdiction, counterparty, and entitlement rules.

18. What is an IdempotencyTicket used for?
Model answer: To ensure singular processing and prevent duplicate evidentiary chains.

19. Why is observability a constitutional concern?
Model answer: Because unobservable correctness cannot be responsibly asserted or deployed.

20. What is a compensation receipt used to prove?
Model answer: That an orchestration rollback or corrective step was actually executed, not merely intended.

21. Which module is central to custody and encumbrance?
Model answer: KoreVault.

22. What is the relationship between PACS.008 and Kore sovereign processing?
Model answer: It frames corridor messaging but does not replace sovereign policy and evidence requirements.

23. What should happen if policy is revoked mid-flight?
Model answer: Promotion halts, compensation may occur, and release authority is re-evaluated under doctrine.

24. What is the meaning of replay denial telemetry?
Model answer: It evidences correct refusal of duplicate processing and protects singular transaction history.

25. Why can an API success response be insufficient?
Model answer: Because downstream ledgers and chain evidence may still be incomplete or contradictory.

## 5. Section B — Scenario Questions

### 5.1 Scenario One

A request is correctly signed and identity-valid, but the entitlement set excludes the destination jurisdiction. Explain the correct gateway behaviour and why downstream processing must not begin.

Model answer: KoreNet.API must deny at the policy or corridor admissibility boundary, emit refusal telemetry, and avoid generating downstream orchestration artefacts. Signature and identity prove authorship and subject, not permission.

### 5.2 Scenario Two

A custody lock is present, but double-anchor evidence has not yet been recorded. Should the transaction become SPENDABLE?

Model answer: No. Custody sufficiency is not final sufficiency. RailSync must refuse promotion until evidentiary concordance is complete.

### 5.3 Scenario Three

A duplicate UETR arrives during client retry after a slow response. Explain the correct treatment.

Model answer: The request must be checked against IdempotencyTicket and ReplayLedger state, denied for duplicate processing, and correlated to the original request without generating a second plan.

### 5.4 Scenario Four

A valid signature is attached to a stale or revoked policy binding. How should the platform judge the request?

Model answer: The platform must refuse it. Signature validity does not cure policy invalidity.

### 5.5 Scenario Five

A go-live packet shows 18 passed sections and one missing observability section. Can the deployment proceed?

Model answer: No. KORS.GoLive is constitutional, and a failed readiness section blocks deployment.

### 5.6 Scenario Six

A transaction reaches FROZEN after adverse intelligence. What must the Engineer not do?

Model answer: The Engineer must not invent unsupported internal state names or assume release authority exists. Lift requires external authority.

### 5.7 Scenario Seven

An orchestration plan times out after step four but leaves ambiguous compensation evidence. What is the chief concern?

Model answer: The chief concern is unresolved position. Without legible compensation proof, neither business nor audit certainty can be claimed.

### 5.8 Scenario Eight

OmniView shows drift between vault and chain views while the rail view appears healthy. What is the appropriate confidence posture?

Model answer: Confidence must be reduced until the discrepancy is classified and resolved. Surface health does not override ledger disagreement.

### 5.9 Scenario Nine

A team proposes skipping replay telemetry to reduce noise. Evaluate the proposal.

Model answer: It should be rejected. Replay telemetry is evidentiary, not cosmetic.

### 5.10 Scenario Ten

A service owner argues that HMAC is enough for all sovereign actions because it is faster. Evaluate the claim.

Model answer: It is incorrect. HMAC-SHA256 is the service floor; sovereign high-authority actions require the HSM-backed RSA-4096 ceiling.

## 6. Section C — Artefact Inspection

1. Inspect a gateway denial log and identify whether it reflects identity failure, policy denial, or replay refusal.
2. Inspect a vault receipt and determine whether it proves encumbrance, release, or unresolved position.
3. Inspect an APO promotion dossier and identify the missing proof preventing the next transition.
4. Inspect a signing envelope and determine whether binding fields are doctrinally complete.
5. Inspect a go-live packet and identify which missing section blocks deployment.

Model answer guidance:
1. The candidate should identify the decisive denial field, correlate it with
	request ID and UETR, and state why downstream effects did or did not occur.
2. The candidate should distinguish a custody receipt from release authority and
	must not infer final state from vault evidence alone.
3. The candidate should name the exact proof class missing from the APO ladder
	and explain why promotion must remain refused.
4. The candidate should verify actor, counterparty, validity window, and policy
	binding rather than treating cryptographic validity as sufficient by itself.
5. The candidate should identify the missing `KORS.GoLive` section evidence and
	explain why deployment must remain blocked until all 19 sections are proved.

## 7. Section D — Doctrinal Essays

1. Explain why the Kore Nation platform treats observability as constitutional evidence rather than operational convenience.
2. Defend the proposition that compensation proof is as important as success proof in a sovereign runtime.
3. Explain why spendability must remain downstream of policy, custody, and chain concordance even under commercial pressure.

Model outline guidance:
1. Essays should begin by defining the doctrine, then tie it to one or more
	real modules, then explain the operational and audit consequence of ignoring
	it.
2. High-scoring answers identify at least one counter-example or anti-pattern
	and show why the platform refuses that posture.
3. Distinction-grade answers connect doctrine to evidence retention and review,
	not only to runtime execution.

## 8. Marking Matrix

| Area | Weight |
|---|---|
| Short-answer accuracy | 30% |
| Scenario reasoning | 35% |
| Artefact inspection | 20% |
| Essay doctrine | 15% |

## 9. Marking Guidance

Strong answers identify the failing boundary precisely, keep runtime state and
authority claims separated, and state what evidence would justify promotion,
compensation, or refusal.

Top scripts also make the closure threshold explicit. Weak scripts diagnose the
right defect but never name the receipt, ledger concordance, or proving test
that would make the system safe again.

## 10. Appeals Doctrine

Appeals are permitted only where the candidate can show one of three things: the model answer contradicted canonical doctrine, the artefact supplied to the candidate was internally inconsistent, or the examiner materially misread the candidate’s written answer. Mere disagreement with a doctrinal position is not grounds for appeal.

Appeals must be filed within five working days of mark publication and must cite
the question number, challenged reasoning, and the canonical source relied on by
the appellant. The appeals chamber may uphold the original mark, amend the mark,
or order remarking by an alternate examiner.

## 11. Closing Statement

The examination for the Engineer credential does not reward eloquence detached from evidence. It rewards correct, bounded, and reviewable judgement under sovereign constraints.
