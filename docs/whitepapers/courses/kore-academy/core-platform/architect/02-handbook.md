# Kore Academy — Core Platform — Architect (KN-X-CP) — Student Handbook

## 1. Abstract

This handbook frames the Core Platform Architect as the custodian of sovereign system shape. The Architect decides where control boundaries are drawn, how evidence survives scale, how policy remains enforceable across topology changes, and how operational readiness is preserved as the platform evolves. The role is constitutionally heavier than Engineer because the Architect can introduce new systemic risk by changing structure itself.

## 2. Sovereign Pillars

### 2.1 Architectural Refusal Discipline

An architecture that cannot fail closed is constitutionally unsound, however elegant its throughput profile appears.

### 2.2 Evidentiary Endurance

Architectural changes must improve or at least preserve the legibility of evidence across ingress, orchestration, custody, rail, and chain boundaries.

### 2.3 Authority Preservation

No topology change may blur who is permitted to sign, route, freeze, release, or approve.

### 2.4 Reviewable Scale

Scaling the platform must not produce opaque state transitions. The Architect therefore designs for reviewability, not raw volume alone.

## 3. Architectural Context

The Kore sovereign runtime combines gateway admission, policy, identity, saga execution, custody, APO progression, signing authority, and audit anchoring. The Architect must reason about these not as adjacent services but as one constitutional system with multiple execution surfaces. Architectural judgement is therefore exercised against failure cascades, regulatory interpretation, and deployment governance, not only against throughput or cost.

Architect tier exists because some failures are introduced not by local defects
but by structure itself. A region split, a new compensation path, a softened
release gate, or a broadened signing role can all make the runtime less lawful
while still appearing operationally efficient. The architect must therefore ask
which topology change silently changes authority, evidence, or readiness.

For this reason, architecture review on Kore is not a generic trade-off
exercise. It is a constitutional discipline in which the burden of proof sits
with the proposed change. If a design cannot explain how it preserves refusal,
authority clarity, and audit reconstruction, the correct answer is redesign or
refusal.

## 4. Architectural Control Surfaces

### 4.1 KoreNet.API as Boundary Definition

Architects govern ingress by deciding what can be admitted, where checks occur, and which data may cross trust boundaries. Gateway structure must make refusal early, legible, and cheap relative to unlawful execution.

### 4.2 KoreOrchestrator as Intent Materialisation

The orchestrator embodies whether the system allows partial ambiguity. Architecturally, the correct answer remains no. Every topology or step-plan change must preserve visible compensation and bounded timeouts.

### 4.3 KoreVault as Custody Constitution

The vault is where asset truth is constrained. Architects decide which release paths exist, how encumbrance is evidenced, and how freeze or external authority surfaces are represented without fictional shortcuts.

### 4.4 RailSync as Spendability Discipline

Architects decide how evidence arrives, how long promotion waits, and how demotion behaves under contradictory proofs. Any change to RailSync is a change to sovereign confidence itself.

### 4.5 LICK as Authority Encoding

The Architect must preserve the separation between service-level assertions and sovereign high-authority signatures. HMAC-SHA256 remains the service floor. RSA-4096 HSM-backed custody remains the sovereign ceiling.

## 5. Design Patterns and Prohibitions

1. Prefer narrow trust boundaries over broad internal trust.
2. Keep policy and identity resolution before costly work.
3. Preserve deterministic replay refusal.
4. Avoid hidden side effects in compensation logic.
5. Never bypass the APO evidence ladder for product convenience.
6. Never conceal readiness gaps behind synthetic green signals.
7. Preserve KORS.GoLive as a 19-section constitutional gate.

### 5.1 Architectural Review Method

Candidates should defend every proposal in this order:

1. The governing doctrine.
2. The disqualifying structural defect or acceptance condition.
3. The authority and evidence consequence.
4. The proving artefact or design test.
5. The ratified rollback or redesign path.

### 5.2 Exception Rule

Emergency handling is permitted only when the exception itself remains bounded,
attributable, reviewable, and capable of later constitutional scrutiny.

## 6. Cross-Module Architecture Scenarios

### 6.1 Multi-Region Active-Active Admission

Architects must decide where admission state is shared, how idempotency remains singular, and how denial telemetry remains correlated across regions. A topology that admits double processing under partition is constitutionally disqualified.

### 6.2 High-Value Corridor Hardening

Architects must tighten CorridorManifest boundaries, signing authority, observability depth, and release review without creating unauditable emergency exceptions.

### 6.3 Evidence-Lag Tolerant Design

Architects must determine whether delayed chain proofs should stall, demote, or route to explicit review, and must defend that choice in terms of money safety and audit legibility.

### 6.4 Active-Active Governance Doctrine

Active-active architecture is lawful only when singular processing semantics,
authority attribution, and denial correlation remain provable during partition,
recovery, and backlog replay.

### 6.5 Readiness as Structural Control

Readiness gates matter because a system that deploys without its review surfaces
is not merely incomplete; it has changed the constitution of how the runtime can
later defend itself.

## 7. Regulatory and Standards Interpretation

Architects are expected to translate standards into enforced design. ISO 20022, travel-rule obligations, chain-evidence requirements, and sovereign audit posture must all be visible in architecture, not left to downstream training.

### 7.1 ISO 20022 as Architectural Constraint

Architectural decisions must preserve message accountability from ingress to
settlement proof. The architect does not treat PACS.008 or PACS.002 as format
concerns alone, but as accountability boundaries that influence data retention,
counterparty naming, and failure correlation.

### 7.2 Travel Rule as Identity Continuity

Architects must ensure that named-party continuity survives across identity,
policy, signing, custody, and chain publication. A design that allows the
counterparty view to fragment across modules is constitutionally weak.

### 7.3 Sovereign Audit Sufficiency

Architectural review must ask whether a future sovereign auditor can still
reconstruct what happened after scale, failover, replay pressure, or partial
outage. If not, the design remains incomplete.

## 8. Concept Catalogue

### 8.1 Reviewable Scale

Reviewable scale means that added throughput, regions, queues, and replicas do
not destroy clarity of authority or event order.

### 8.2 Deterministic Replay Integrity

The architect must preserve singular history even when ingress is distributed.

### 8.3 Compensation Visibility

Compensation must remain a first-class observable design concern rather than a
hidden local recovery mechanism.

### 8.4 Explicit Release Authority

Every vault release path must remain attributable, lawful, and reviewable.

### 8.5 Promotion Threshold Integrity

Architects must protect the APO ladder from product pressure and operational
shortcuts.

### 8.6 Ratified Topology Change

Topology change is ratified only when its authority consequences, observability
requirements, and rollback conditions are made explicit before rollout.

### 8.7 Governing Refusal

Governing refusal is the architect's duty to reject attractive designs that
weaken evidence or blur authority, even when the operational pressure is real.

## 9. Worked Architectural Exemplars

1. Reworking ingress to preserve deterministic replay under multi-region traffic.
2. Tightening vault release control after mid-flight policy revocation incidents.
3. Redesigning RailSync promotion timing to reduce false confidence.
4. Strengthening go-live observability gates before corridor expansion.
5. Splitting signing responsibilities without weakening ceremony evidence.

Each exemplar should be defended in terms of actors, pre-conditions, failure
branches, evidentiary consequence, and why a weaker alternative was rejected.

### 9.1 Exemplar Defence Pattern

Candidates should rehearse each exemplar using five anchors:

1. Governing doctrine.
2. Structural defect or acceptance condition.
3. Runtime consequence.
4. Proving artefact.
5. Rollback or redesign path.

## 10. Common Architectural Errors

1. Designing for throughput before admissibility.
2. Introducing hidden trust between services.
3. Letting topology multiply idempotency ambiguity.
4. Equating replication with evidentiary sufficiency.
5. Treating go-live gates as operational formalities.
6. Reducing cryptographic policy to key length alone.
7. Allowing compensation semantics to drift across teams.

Architects should also treat emergency waivers, inferred authority, and
synthetic readiness signals as high-risk anti-patterns because each of them
degrades the platform's ability to defend itself after the fact.

The corrective pattern is consistent: narrow trust, keep refusal early, preserve
authority attribution, make compensation visible, and refuse any scaling design
that destroys later reconstruction.

## 11. Reporting Standard

Architect reports should read like approval or refusal memoranda. They must
state the governing doctrine, identify the decisive structural issue, explain
the runtime effect, and define what evidence would justify acceptance.

Minimum report structure:

1. Proposal and governing doctrine.
2. Acceptance condition or disqualifying defect.
3. Authority, evidence, and readiness consequence.
4. Required proving artefact or architectural test.
5. Rollback, redesign, or ratification path.

## 12. Exam Preparation Map

Architect candidates should prepare to defend design choices on gateway
boundaries, orchestration semantics, custody authority, APO promotion, signing
governance, and deployment readiness. They should be ready to map each of those
themes to one specific case or design proposal in the mock examination and viva
pack.

Preparation should also cover the refusal case: why a design that seems faster,
cheaper, or more resilient still fails once authority clarity, evidentiary
endurance, or readiness discipline are examined directly.

## 13. Reading List

1. Core Platform Architect syllabus.
2. Core Platform Engineer handbook.
3. KoreNet.API ingress doctrine.
4. KoreOrchestrator design notes.
5. KoreVault authority doctrine.
6. RailSync APO promotion doctrine.
7. LICK ceremony governance notes.
8. KORS.GoLive section matrix.
9. Replay and idempotency architecture note.
10. Sovereign audit sufficiency doctrine.

## 14. Closing Statement

The Architect credential is a test of whether the candidate can change the sovereign runtime without weakening its truthfulness. No other criterion outranks that one.
