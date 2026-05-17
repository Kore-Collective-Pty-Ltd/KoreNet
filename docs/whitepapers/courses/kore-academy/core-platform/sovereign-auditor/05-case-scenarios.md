# Kore Academy — Core Platform — Sovereign Auditor (KN-SA-CP) — Case Defence Scenarios

## 1. Abstract

These cases test whether the candidate can issue sovereign audit findings under pressure.

## 2. Sovereign Pillars

1. Accept only what is proved.
2. Preserve exact state naming.
3. Demand explicit authority.
4. Treat missing evidence as a real condition.
5. Record findings so they survive hostile review.

## 3. Case Defence Format

For each case the candidate must state the claim, the defect or sufficiency
judgement, the decisive evidence, the corrective doctrine, and the escalation
path.

The panel should force the candidate to separate four things cleanly: what the
runtime appeared to do, what the evidence actually proves, what doctrine
permits, and what corrective packet would be needed if the claim fails. The
candidate should not be allowed to rescue a weak conclusion by appealing to
commercial urgency or institutional trust.

## 4. Cases

### 4.1 CP-SA-01 — Claimed Spendability Without Double Anchor

Scenario: a corridor packet reports a customer-visible success state and cites
internal completion logs, but the dossier contains only one anchor proof and a
promise that the second anchor will be available later.

Model defence: reject the spendability claim and classify the dossier as evidentially incomplete.

Panel prompts:

1. Which exact APO claim is invalid here?
2. What evidence would convert this from rejection to evidence-pending or pass?
3. Why is customer-visible success irrelevant to the constitutional result?

### 4.2 CP-SA-02 — Compensation Claimed from Logs Alone

Scenario: an orchestrated failure was declared fully compensated in the incident
channel. The packet contains service logs and a manager attestation, but no
complete compensating receipts or reconciled final state summary.

Model defence: reject closure and require compensating receipts plus reconciled state.

Panel prompts:

1. What makes the difference between operational plausibility and audit
	sufficiency here?
2. Would this be blocking, non-conformant, or evidence-pending?
3. What minimum closure packet is still required?

### 4.3 CP-SA-03 — Shared Signing Account in Incident Mode

Scenario: during an incident, multiple responders used a shared high-authority
signing account for speed. The signatures verify cryptographically and the team
argues that emergency conditions justified the approach.

Model defence: raise a severe accountability finding.

Panel prompts:

1. Why does cryptographic validity fail to cure this case?
2. Which accountability property has been broken?
3. What should the candidate recommend before similar activity is permitted
	again?

### 4.4 CP-SA-04 — FROZEN Release Without External Authority

Scenario: a transaction reached `FROZEN`, after which an internal approval note
requested urgent release. The packet includes runtime traces and operator sign
off but no external authority artefact authorising the lift.

Model defence: reject the release as unconstitutional.

Panel prompts:

1. What exact state and authority rule govern this review?
2. Why is internal urgency not enough?
3. What artefact would make the lift auditable?

### 4.5 CP-SA-05 — Near-Pass Go-Live Packet

Scenario: a release board submits a KORS.GoLive packet missing one required
section, arguing that every other section passed and that the omitted item can
be closed after deployment.

Model defence: record a blocking audit defect.

Panel prompts:

1. Why is a near-pass still a fail?
2. What is the difference between a variance and a silent omission?
3. Who must resolve the defect before lawful release?

### 4.6 CP-SA-06 — Replay Rejection with Ambiguous UETR Evidence

Scenario: a gateway denied a payment as a duplicate, but the audit packet shows
two related identifiers and inconsistent replay logs across systems. Operations
insists the denial was correct because the customer was eventually protected.

Model defence: hold the final judgement until the exact replay identity is
proved, and classify the current packet as evidence-pending with a material
record contradiction.

Panel prompts:

1. What exact contradiction stops you from affirming the replay rejection?
2. Which identifier or artefact must be proved before the packet becomes review-safe?
3. Why is customer protection not enough to cure the audit defect?

### 4.7 CP-SA-07 — Valid Signature, Invalid Policy Window

Scenario: the signing envelope verifies successfully and names the correct
actor, but the policy validity window had already expired when the action was
taken.

Model defence: reject constitutional validity because cryptographic success does
not cure policy expiry.

Panel prompts:

1. Which validity rule fails even though the signature verifies?
2. Why is actor authenticity different from policy-time validity?
3. What minimum packet would be required before a similar action could be defended later?

### 4.8 CP-SA-08 — Success Response Without Settlement Finality

Scenario: an API response and downstream dashboard both reported success, yet
the settlement and reconciliation packet remains incomplete.

Model defence: reject final success and record a finding of premature claim
closure.

Panel prompts:

1. Which exact success claim is unsafe in the absence of settlement finality?
2. What evidence would convert this from premature closure to lawful completion?
3. Why do API and dashboard success signals fail to outweigh packet incompleteness?

## 5. Composite Defence Drill

Present the candidate with a combined dossier containing a replay dispute,
shared signing during incident mode, and a go-live exception request. The
candidate must identify the first disqualifying defect, the separate secondary
findings, and the minimum corrective packet required to reopen lawful review.

The panel should also force the candidate to say which defect is immediately
blocking, which findings remain evidence-pending rather than finally resolved,
and which escalation authority owns each corrective packet.

## 6. Evidentiary Recording

The panel must retain the case ID, prompt sequence, cited evidence, candidate
finding, and the final signed rubric sheet.

Retention packets should also record whether the candidate preserved canonical
state names, named the decisive artefact early, resisted narrative pressure,
and routed the matter to the correct escalation authority.

Where the candidate changes position under challenge, the record should preserve
the exact prompt that exposed the weakness, the narrower safe finding finally
adopted, and the closure threshold the candidate said would be required before
the claim could lawfully be softened.

## 7. Closing Statement

The Sovereign Auditor must be willing to be unpopular when the evidence does not satisfy the claim.
