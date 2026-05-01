# Kore Academy — Identity, Signing and Access — Associate (KN-A-IAS) — Student Handbook

## 1. Abstract

This handbook introduces the Kore sovereign identity and admissibility model for Associate candidates. It explains how KoreID, LICK, gateway policy evaluation, entitlement resolution, and refusal discipline work together to prevent unauthorised action from entering the runtime. The Associate tier is concerned with clarity and correctness. The candidate must learn to name the right control, identify the right evidence, and refuse unsupported claims.

## 2. Sovereign Pillars

### 2.1 Named Identity

KoreID exists so that actions are attributable to named and reviewable identities rather than to vague sessions or ambient trust.

### 2.2 Bound Authority

Authority is always bounded by policy, counterparty, scope, and time. No signature or identity token creates unlimited permission.

### 2.3 Fail-Closed Admission

The gateway must deny when identity, envelope, entitlement, or policy evidence is missing or contradictory.

### 2.4 Reviewable Refusal

A denial is not a nuisance event. It is a constitutional record that protects the runtime and preserves auditability.

## 3. Historical and Doctrinal Context

Identity, signing, and access controls exist because sovereign systems cannot rely on implied trust. The Kore Nation platform binds actor, authority, counterparty, and bounded validity into explicit records so that actions remain defensible long after the event has occurred. Associates are expected to understand this principle before they are taught any more advanced operational surface.

At Associate tier the task is not to redesign the control plane. It is to learn
the constitutional grammar of admissibility. The candidate must know which
record answers `who is acting`, which record answers `what are they allowed to
do`, which record answers `is this still valid right now`, and which record
proves that refusal was the correct outcome.

This is why the Associate role is strict about language. Confusing identity with
entitlement, signature with permission, or denial with system failure weakens
later operational and audit judgement. The foundational doctrine must therefore
be learned exactly.

## 4. Module Orientation — KoreID

### 4.1 Purpose

KoreID establishes named persona trust and credential-backed identity. It proves who is acting and under what identity instrument.

### 4.2 Associate-Level Components

1. Persona record
2. Credential projection
3. Validation path
4. Trust boundary
5. Audit correlation
6. Revocation awareness

### 4.3 What the Candidate Must Know

The candidate must distinguish identity presence from identity sufficiency. A presented identity may still be revoked, expired, out-of-scope, or improperly paired with the requested action.

## 5. Module Orientation — LICK

### 5.1 Purpose

LICK binds requests to explicit signing evidence. The Associate learns that signing proves authorship and envelope integrity, not unrestricted permission.

### 5.2 Key Concepts

1. HMAC-SHA256 service floor
2. RSA-4096 sovereign ceiling
3. Policy binding
4. Counterparty naming
5. Validity window
6. Receipt publication

### 5.3 What the Candidate Must Know

The candidate must be able to explain why a valid signature attached to an invalid policy remains unacceptable.

## 6. Module Orientation — Gateway Access and Entitlement

Gateway access ensures that identity and signatures are tested against policy before any business or settlement work begins. Associates must understand access as a governed yes or no decision, not as a user-experience convenience.

### 6.1 Admission sequence

Admission review asks, in order:

1. Is the actor named and reviewable?
2. Is the envelope intact and policy-bound?
3. Is the request still inside its validity window?
4. Does the entitlement actually permit this act?
5. If refusal occurs, is the reason preserved in the record?

### 6.2 Correct refusal posture

Correct refusal is a successful constitutional outcome. It protects the runtime,
preserves singular evidence, and prevents downstream systems from acting on
unsupported authority.

## 7. Replay and Idempotency

Idempotency and replay refusal preserve singular processing and singular evidence. A duplicate UETR must not cause duplicate execution. Even at Associate tier, the candidate must understand why duplicate handling is part of admissibility and not merely a performance concern.

### 7.1 Why replay belongs at the front gate

Replay refusal is part of admission because allowing duplicate processing would
damage both runtime truth and later reviewability. If the platform cannot prove
that one request became one outcome, the record is weakened before settlement or
operations even begin.

## 8. Regulatory and Standards Anchors

### 8.1 Named Identity as Audit Discipline

Named identity is required so that a future reviewer can determine who acted,
under what credential, within what validity window, and against which policy
scope.

### 8.2 Policy-Bound Signing as Governance

Signing is not merely proof that a message came from somewhere trusted. It is
proof that the actor, counterparty, and bounded authority were expressed inside
the same governed envelope.

### 8.3 Refusal as an audit surface

Denials matter because future reviewers must be able to see why an unsupported
request was stopped. Silent or weakly recorded refusal turns a correct decision
into an unclear record.

## 9. Associate Review Method

Candidates should inspect each identity and access packet in the same order:

1. Name the actor.
2. Name the governing control surface.
3. Check bounded validity and scope.
4. Decide admission or refusal.
5. State the minimum retained evidence.

This method keeps the answer exact and prevents candidates from improvising
unsupported rescue paths.

## 10. Worked Exemplars

1. Valid identity and invalid entitlement.
2. Valid signature and expired policy binding.
3. Duplicate UETR with correct refusal.
4. Revoked persona with otherwise correct envelope.
5. Successful denial logging for audit review.

Each exemplar should be discussed in terms of actor, evidence presented,
admission or refusal result, and the specific doctrine that governs the result.

### 10.1 Exemplar method

For each exemplar, candidates should answer five questions:

1. Who is acting?
2. What evidence is presented?
3. Which control surface decides the outcome?
4. Is the result admission or refusal?
5. What minimum record must be kept?

## 11. Working Vocabulary

Associate candidates should use the following terms exactly: `named actor`,
`bounded validity`, `counterparty binding`, `entitlement scope`, `replay
refusal`, and `reviewable denial`. Weak answers usually collapse several of
these into one vague claim about access.

## 12. Common Errors

1. Confusing authentication with permission.
2. Treating signatures as universal authority.
3. Assuming denial is failure rather than protection.
4. Forgetting that validity windows matter.
5. Ignoring replay evidence.

Corrective doctrine requires the candidate to ask three questions in order:
who is acting, what authority is explicitly bound to the act, and what record
will remain if the platform refuses.

## 13. Reporting Standard

Associate answers should be short and exact. A strong answer names the actor,
control surface, result, and retained evidence without drifting into invented
detail.

Minimum report structure:

1. Actor and packet type.
2. Decisive control surface.
3. Admission or refusal result.
4. Minimum retained evidence.

## 14. Exam Preparation Map

Candidates should prepare to explain KoreID, LICK, gateway admissibility, replay basics, and refusal doctrine using precise institutional language.

Preparation should emphasise short exact answers rather than broad technical
description. At this tier, clarity outranks elaboration.

## 15. Reading List

1. Identity, Signing and Access Associate syllabus.
2. KoreID orientation notes.
3. LICK basics note.
4. Gateway admissibility note.
5. Replay and idempotency primer.
6. Denial logging and audit sufficiency note.
7. Bounded validity and envelope handling note.
8. Counterparty naming guide.
9. Persona revocation note.
10. Faculty oral-defence prompt sheet.

## 16. Closing Statement

Identity, signing, and access are the first constitutional gates of the Kore runtime. The Associate must understand them as such.
