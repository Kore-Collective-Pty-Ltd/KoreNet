$path = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\governance\orientation\04-mock-exam.md'
$content = @'
# Role Family — Governance Family — Orientation (KN-RF-GOV) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of the written assessment component of the Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). It carries the same structural weight as the live sitting: four sections (A, B, C, D), 200 marks, three hours, closed-book. Candidates sit the mock under invigilated conditions in the final week of the programme; the mark contributes to formative feedback only and does not determine the credential result.

All questions are anchored to named subsystems, named concepts, or named regulatory standards. Model answers are provided for faculty use and candidate self-study; they are not distributed during the mock sitting. The Section B gate (minimum 35 of 70 marks) applies in this rehearsal as it does in the live examination.

## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Examination Instructions

### 3.1 Sitting Rules

- Closed-book. No electronic devices except the Academy-issued workstation in review mode.
- Individual sitting under invigilator supervision.
- Candidate identifies themselves with KoreID persona certificate.
- Handwritten or typed answers on Academy-issued materials only.
- The sitting is under Bond of Honour; any infraction is escalated immediately and unconditionally.
- Candidates may not consult the handbook, runbook, or any external material.

### 3.2 Mark Allocation

| Section | Description | Weight | Marks |
|---|---|---:|---:|
| A | Short-answer questions | 30% | 60 |
| B | Scenario questions | 35% | 70 |
| C | Artefact inspection | 15% | 30 |
| D | Doctrinal essay | 20% | 40 |
| **Total** | | **100%** | **200** |

### 3.3 Thresholds

- Pass: 120 of 200 (60%).
- Distinction: 160 of 200 (80%).
- Section B gate: 35 of 70 (50%) minimum, regardless of aggregate.

### 3.4 Time Guidance

- Section A: 50 minutes (20 questions, approximately 2.5 minutes each).
- Section B: 70 minutes (3 scenarios, approximately 23 minutes each).
- Section C: 30 minutes (3 inspections, 10 minutes each).
- Section D: 30 minutes (1 essay).


## 4. Section A — Short-Answer Questions (60 marks)

Twenty questions; each carries 3 marks. Answers are 3–6 sentences; model answers cite subsystems, concept definitions, sovereign pillars, or regulatory anchors by exact name.

---

### A.01 — Define `RoleClaim (GOV)` and state which subsystem hosts it.

**Model answer (3 marks).** `RoleClaim (GOV)` is defined as: *KoreID JSON claim marking a principal as Governance family.* It is hosted within KoreNation (governance fabric). Within that subsystem, it satisfies the doctrinal pillar "Sovereign doctrine authoring and ratification." A principal without a valid `RoleClaim (GOV)` cannot perform any write operation on the governance corridor; the gateway refuses such requests and Sentinel opens a case on the persona.

---

### A.02 — What sovereign action results from a `DoctrineEnvelope` submission with insufficient quorum signatures?

**Model answer (3 marks).** The gateway returns HTTP 422 with `reason=quorum_threshold_not_met`. No `DoctrineEnvelope` record is written to KoreNation (governance fabric). No KoreChain anchor is produced. The submitting principal must obtain the remaining signatures and resubmit; the submission window remains open until the prescribed deadline. The regulatory anchor governing this requirement is the Basel Committee — Corporate governance principles for banks.

---

### A.03 — Name the four `SovereignQuorum` categories and their threshold fractions.

**Model answer (3 marks).** The four categories are: Standard (simple majority, >50%), Constitutional (two-thirds, ≥67%), Emergency (three-quarters, ≥75%), and Bond Court (unanimous, 100%). The category is set in the `SovereignQuorum` configuration within Sentinel (enforcement lane). A `GovernanceBallot` closed below the threshold for its category is procedurally void and receives `state_code=3` from Sentinel. The regulatory anchor is ISO 37301 (Compliance management).

---

### A.04 — What doctrinal pillar does `BondOfHonour` satisfy, and what is the retention requirement?

**Model answer (3 marks).** `BondOfHonour` satisfies the doctrinal pillar "Appeals and Bond Court procedure." The retention requirement is seven years from the issue date, or until the relevant honour proceeding is closed, whichever is later. The Bond of Honour is absolute: it cannot be unilaterally revoked by the holder or the issuer. Valid revocation requires a Bond Court quorum, which operates at the unanimous threshold. Early destruction of a Bond record is a sovereign integrity breach governed by the UN Convention against Corruption.

---

### A.05 — Describe the evidence artefact produced by a successful `AppealDossier` registration.

**Model answer (3 marks).** A successful `AppealDossier` registration produces a record with: `appealdossier_id` (UUIDv4), `corridor_ref`, `persona_ref`, `state_code=1` (ACCEPTED), `anchor_tx_id` populated within the sovereign evidence SLO, and `recorded_at` timestamp. The dossier must include the complete evidentiary chain from the precipitating event to the submission date. An incomplete chain results in the dossier being inadmissible and the appeal lapsing. All dossier records are retained for seven years.

---

### A.06 — Define `RatificationLedger` and explain why its append-only property is non-negotiable.

**Model answer (3 marks).** `RatificationLedger` is defined as: *Append-only ledger of doctrinal ratifications.* Within Sentinel (enforcement lane) it satisfies the doctrinal pillar "Governance transparency and public ledger posture." The append-only property is non-negotiable because any retroactive edit would allow governance actors to alter the historical record of doctrinal ratifications, which would be a sovereign integrity breach undetectable by downstream consumers. Sentinel audits the monotonic sequence on the daily compaction cycle and raises `CASE_ELEVATED` on any detected gap. The regulatory anchor is ISO 37001 (Anti-bribery management).

---

### A.07 — A `TreatyInstrument` is submitted but the counterparty state has not countersigned within 30 days. What is the sovereign outcome?

**Model answer (3 marks).** The `TreatyInstrument` lapses and is archived with `state_code=3` (VOID). It has no legal or sovereign effect. The record is retained for seven years in the VOID state. The governance body may refile a new instrument, but the lapsed instrument's filing date does not carry over. The governing anchor is the UN Convention against Corruption, which requires that international cooperation instruments be bilaterally executed.

---

### A.08 — What regulatory anchor governs `GovernanceBallot` validity, and which field records its final disposition?

**Model answer (3 marks).** The regulatory anchor governing `GovernanceBallot` validity is ISO 37301 (Compliance management), which requires systematic compliance monitoring of governance processes. The ballot's final disposition is recorded in the `state_code` field: `OPEN` (active), `QUORUM_MET` (threshold reached, not yet closed), `CLOSED` (valid close with quorum), or `VOID` (closed below threshold or procedurally invalid). A VOID ballot produces no sovereign governance outcome.

---

### A.09 — Define `RevocationDecree` and state the preconditions for its valid issuance.

**Model answer (3 marks).** `RevocationDecree` is defined as: *Sovereign revocation decree for a principal.* Within Sentinel (enforcement lane) it satisfies the doctrinal pillar "Quorum maths for sovereign approvals." Valid issuance requires: (1) initiation by Sentinel following a Bond Court quorum finding; (2) unanimous signatures of the presiding Bond Court panel; (3) reference to the authorising `SovereignJudgement`; and (4) execution by KoreID (governance plane) within 24 hours. A decree issued outside Bond Court procedure is ultra vires and void. The regulatory anchor is the OECD Principles of Corporate Governance.

---

### A.10 — Describe the `ConsentOfTheGoverned` record and its evidential use in Bond Court.

**Model answer (3 marks).** `ConsentOfTheGoverned` is defined as: *Recorded consent of the wider sovereign membership.* The record is produced by aggregating individual LICK HMAC-SHA256-signed consent tokens from enrolled sovereign members; it is valid only when the enrolment-weighted participation threshold is met. In Bond Court, a `ConsentOfTheGoverned` record demonstrates that the governed membership was aware of and consented to the governance action under challenge. Its absence or invalidity strengthens an appeal on procedural grounds. The regulatory anchor is the UN Convention against Corruption.

---

### A.11 — Define `GovernanceTransparencyReport` and state the consequence of a late submission.

**Model answer (3 marks).** `GovernanceTransparencyReport` is defined as: *Quarterly transparency report pack.* Within KoreID (governance plane) it satisfies the doctrinal pillar "Treaty making with external sovereign partners." Submission is due by the 15th day following quarter-close. A late submission triggers a compliance monitoring escalation under ISO 37301 (Compliance management). The escalation creates a risk register entry, notifies the Governance Lead, and is visible to any counterparty state or regulator who subscribes to the corridor's compliance feed.

---

### A.12 — Define `EthicsCommitteeManifest` and state the refresh cadence.

**Model answer (3 marks).** `EthicsCommitteeManifest` is defined as: *Signed manifest of ethics committee membership.* Within Sentinel (enforcement lane) it satisfies the doctrinal pillar "Governance transparency and public ledger posture." The manifest must be refreshed within 5 business days of any membership change and formally renewed on an annual basis. A manifest unchanged for more than 12 months without formal renewal triggers a Sentinel `CASE_OPEN` on the committee chair's persona. The regulatory anchor is ISO 37001 (Anti-bribery management).

---

### A.13 — Define `SanctionedActionsLedger` and name two governance actions that require a ledger entry.

**Model answer (3 marks).** `SanctionedActionsLedger` is defined as: *Ledger of sanctioned actions the governance family takes.* Within KoreNation (governance fabric) it satisfies the doctrinal pillar "Sovereign doctrine authoring and ratification." Two governance actions that require a ledger entry are: (1) any `DoctrineEnvelope` ratification, and (2) any `BondOfHonour` issuance. The ledger is append-only and is anchored to KoreChain in batches. A missing entry means the action was taken without recorded authorisation, which is a Basel Committee finding.

---

### A.14 — Define `PublicRecordBundle` and name the regulatory anchor governing its completeness.

**Model answer (3 marks).** `PublicRecordBundle` is defined as: *Public record bundle for citizen review.* Within KoreID (governance plane) it satisfies the doctrinal pillar "Bond of Honour issuance, retention, and revocation." The bundle must include ratified `DoctrineEnvelope` summaries, `GovernanceBallot` outcomes, `TreatyInstrument` headlines, `GovernanceTransparencyReport` links, and unsealed `SovereignJudgement` records. The regulatory anchor governing completeness is the OECD Principles of Corporate Governance, which requires transparent disclosure of governance decisions to members.

---

### A.15 — Define `SovereignJudgement` and state the condition under which it becomes final.

**Model answer (3 marks).** `SovereignJudgement` is defined as: *Signed sovereign judgement from the Bond Court.* Within Sentinel (enforcement lane) it satisfies the doctrinal pillar "Quorum maths for sovereign approvals." The judgement becomes final — and enforcement may begin — only when it is anchored to KoreChain within the sovereign evidence SLO. An unanchored judgement is provisional; enforcement against it is suspended. The anchor SLO is 90 seconds for write operations; if exceeded, the `anchor_pending` flag remains true and the Orientation candidate must escalate to the Governance Lead. The regulatory anchor is ISO 37001 (Anti-bribery management).

---

### A.16 — What are the three authentication elements required on every KoreNation (governance fabric) API call?

**Model answer (3 marks).** The three required authentication elements are: (1) `Authorization` header carrying the LICK HMAC-SHA256 MAC and the RSA-4096 envelope signature; (2) `X-Kore-Corridor` header matching the caller's entitlement scope; and (3) `X-Kore-Persona` header identifying the calling principal. Requests lacking any one of these three elements are refused at the gateway with HTTP 401, and Sentinel opens a `CASE_OPEN` on the persona reference in the partial request, if present. LICK uses HMAC-SHA256 for symmetric message authentication and RSA-4096 for asymmetric envelope signing.

---

### A.17 — What is the `state_code=0` ordinal and which governance event produces it?

**Model answer (3 marks).** `state_code=0` represents REJECTED. It is produced when a governance record submission fails validation at the gateway or the subsystem: insufficient quorum signatures; missing LICK signature; invalid `RoleClaim (GOV)` scope; or failed schema validation. A rejected record is written with `state_code=0` to preserve the audit trail of failed operations; it is not promoted to ACCEPTED and does not receive a KoreChain anchor. The Orientation candidate must not treat a REJECTED record as evidence of a completed governance act.

---

### A.18 — Describe the Orientation tier escalation obligation when a Sentinel `CASE_OPEN` is raised on the candidate's own persona.

**Model answer (3 marks).** When Sentinel raises a `CASE_OPEN` on the candidate's own persona, the candidate must: (1) immediately cease all write operations on the corridor; (2) preserve all in-progress evidence artefacts; (3) notify the Governance Lead via the sovereign communication channel; (4) record the escalation in the corridor incident log; and (5) await Governance Lead acknowledgement before taking any further action. The candidate does not attempt to resolve the case independently. The case suspends the candidate's write entitlements until resolved or escalated to `CASE_ELEVATED`.

---

### A.19 — What cryptographic algorithm secures the LICK message authentication code, and what algorithm secures the asymmetric envelope?

**Model answer (3 marks).** The LICK message authentication code uses HMAC-SHA256, which provides a symmetric keyed hash of the message payload. The asymmetric envelope signature uses RSA-4096, which provides non-repudiation of the envelope structure including the HMAC, the timestamp, the persona reference, and the corridor reference. Both elements must be present and valid for a governance operation to be admitted by the gateway. HMAC-SHA256 alone is insufficient; RSA-4096 alone is insufficient. The combination provides both integrity and non-repudiation.

---

### A.20 — State the seven-year retention doctrine and identify one circumstance under which the retention period is extended.

**Model answer (3 marks).** The seven-year retention doctrine requires that all moderation bundles, appeal records, and honour proceedings are retained for a minimum of seven years from the date of creation or last modification. The retention period is extended when a relevant process — such as a Bond Court proceeding, a Sovereign Auditor investigation, or a regulatory inquiry — remains open beyond the seven-year mark; in that case, retention continues until the process is formally closed and the closure record is itself anchored and retained. Early destruction of any record within a retention period is a sovereign integrity breach governed by ISO 37001 (Anti-bribery management) and the UN Convention against Corruption.


## 5. Section B — Scenario Questions (70 marks)

Three scenarios; each carries approximately 23–24 marks. Answers must cite named subsystems, named concepts, regulatory anchors, and evidence artefacts. Assertions without doctrinal grounding receive no credit.

---

### B.01 — Quorum Shortfall and Governance Failure (23 marks)

**Scenario.** The governance body has been convening a CONSTITUTIONAL-category ballot on a proposed charter amendment. Twelve principals are enrolled as eligible voters. The ballot has been open for the prescribed period. At the scheduled close, 7 votes have been cast in favour and 1 against, with 4 principals having not voted. The Lead Governance Officer attempts to close the ballot and declare the motion carried.

**Question.** As an Orientation tier credential holder present at this session, explain: (a) whether the ballot meets the quorum requirement; (b) what you are obliged to do before the ballot is closed; (c) what the sovereign consequence is if the ballot is closed in its current state; (d) what regulatory anchor governs this situation; and (e) what evidence you would produce to document your governance obligation discharge.

**Model answer (23 marks).**

(a) **Quorum assessment.** The CONSTITUTIONAL category requires a threshold of ≥67%. Eligible member count: 12. Quorum number: 12 × 0.67 = 8.04, rounded up to 9. Votes cast: 8 (7 + 1). The ballot does not meet the quorum requirement; it is 1 vote short. The 7 affirmative votes are insufficient to carry a CONSTITUTIONAL motion regardless of proportion, because quorum — not majority — is the precondition for a valid close.

(b) **Orientation tier obligation.** Before the ballot is closed, the candidate must: (1) compute and state the quorum number explicitly; (2) raise a close-objection via the governance ballot system citing the shortfall; (3) submit the objection record as evidence; (4) notify the Governance Lead that the motion cannot be carried in its current state; and (5) document the escalation in the risk register. The candidate does not simply alert verbally; a machine-verifiable record must be produced.

(c) **Consequence of invalid close.** If the ballot is closed below the CONSTITUTIONAL quorum threshold, Sentinel marks the ballot `state_code=3` (VOID). The governance decision — the charter amendment — has no sovereign effect. Any downstream actions taken in reliance on a VOID ballot are themselves procedurally invalid. A `CASE_OPEN` is raised on the persona of the principal who executed the close. The governance body must re-open a new ballot and wait for quorum before the amendment can be carried.

(d) **Regulatory anchor.** ISO 37301 (Compliance management) governs quorum compliance. It requires that the organisation systematically monitor compliance with its own governance obligations, of which the quorum threshold is one. The OECD Principles of Corporate Governance also apply insofar as they require equitable treatment of all members — closing a ballot without quorum disenfranchises the non-participating members.

(e) **Evidence produced.** The candidate produces: `quorum-shortfall.json` (Sentinel quorum-status output showing `votes_cast < quorum_required`); `close-objection.json` (submitted objection record with `anchor_tx_id`); `quorum-escalation.json` (escalation record accepted by the governance lead channel); and a risk register entry citing `SovereignQuorum`, ISO 37301, and `severity=HIGH`. All artefacts are retained for seven years.

---

### B.02 — Bond of Honour Breach and Escalation Cascade (24 marks)

**Scenario.** An audit of the sandbox corridor reveals that three `BondOfHonour` records have `anchor_pending=true` and were written 4 hours ago, well beyond the 90-second SLO. Further investigation reveals that the KoreChain anchor node experienced a partial outage 4 hours ago. The compaction service has not resolved the pending anchors. One of the three Bond records belongs to the corridor's own Lead Governance Officer.

**Question.** As an Orientation tier credential holder, explain: (a) what your immediate obligations are upon discovering the anchor breach; (b) whether the Bond of Honour is still considered active during the pending state; (c) what you do differently because one of the records belongs to the Lead Governance Officer; (d) what evidence artefacts you produce; and (e) what the regulatory basis is for your actions.

**Model answer (24 marks).**

(a) **Immediate obligations.** The candidate immediately ceases all write operations on the corridor. The candidate preserves the current state of all three Bond records — their `gov_fabric_id` values, the `anchor_pending=true` flag, the `recorded_at` timestamps, and the elapsed time since writing — in signed snapshot artefacts. The candidate creates a risk register entry for each pending bond with `severity=HIGH`. The candidate escalates to the Governance Lead via the sovereign communication channel. The candidate does not attempt to re-trigger the anchor or modify the records independently; those remedial actions require Sovereign Auditor authorisation.

(b) **Bond status during anchor pending.** The Bond of Honour is an absolute instrument; the obligation it creates is unconditional from the moment of signing. However, an unanchored Bond record is in a legally uncertain state: it cannot be independently verified against KoreChain by a regulator or Bond Court, and its non-repudiation depends on the local record. Sovereign doctrine holds that the Bond is contractually active from signing but evidentially incomplete until anchored. The Orientation candidate does not represent an unanchored Bond to the governance body as though it were fully confirmed evidence.

(c) **Lead Governance Officer record.** Because one of the three pending Bond records belongs to the Lead Governance Officer, the candidate cannot escalate through the normal channel (which is to the Lead Governance Officer). The candidate must instead escalate directly to the Sovereign Auditor, bypassing the corridor's governance hierarchy. The Sovereign Auditor's contact reference is maintained in the corridor operating notes. The candidate documents the bypass with a reason statement in the escalation record.

(d) **Evidence artefacts.** Snapshots of all three pending Bond records; KoreChain status query output for each anchor reference; risk register entries for each; escalation records to both the Governance Lead (for the two non-officer records) and the Sovereign Auditor (for the officer record); and a corridor incident log entry. All artefacts are LICK HMAC-SHA256 signed and retained for seven years.

(e) **Regulatory basis.** The UN Convention against Corruption governs Bond of Honour retention and requires that sovereign bond instruments be fully documented and preserved. ISO 37001 (Anti-bribery management) requires incident reporting for control failures. Basel Committee — Corporate governance principles for banks requires audit trail integrity. All three anchors are simultaneously engaged because the failure is both an evidence-integrity failure (Basel, ISO 37001) and a retention-instrument failure (UN Convention).

---

### B.03 — Policy Breach and Remediation Workflow (23 marks)

**Scenario.** A governance review identifies that a policy amendment was circulated and implemented on the corridor three weeks ago without a ratified `DoctrineEnvelope`. The governance actors who circulated the amendment did so believing they had informal approval from the governance body; however, no quorum was convened, no ballot was held, and no `DoctrineEnvelope` was submitted. The policy has since been applied to two downstream operations.

**Question.** As an Orientation tier credential holder who has discovered this breach, explain: (a) the nature of the governance failure; (b) the status of the two downstream operations; (c) the immediate steps you take; (d) whether you can retroactively ratify the policy; and (e) how this breach maps to the regulatory framework.

**Model answer (23 marks).**

(a) **Nature of the governance failure.** The governance failure is the propagation of unratified doctrine. A `DoctrineEnvelope` is defined as: *Signed doctrinal document ratified by the governing quorum.* No ratification occurred; therefore the policy amendment is doctrinally void. The `SanctionedActionsLedger` should contain no entry for this amendment's adoption, and the `RatificationLedger` will have no entry for it. The failure implicates KoreNation (governance fabric) — where the DoctrineEnvelope was never submitted — and Sentinel (enforcement lane) — which should have flagged the downstream operations as lacking a valid doctrinal basis.

(b) **Status of downstream operations.** The two downstream operations were executed without a valid doctrinal basis. They are procedurally irregular and must be reviewed by the Governance Lead to determine whether they can stand on other doctrinal grounds or must be reversed. They are not automatically void — the acts themselves may have been otherwise lawful — but their doctrinal grounding is absent. They will appear in an audit as operations lacking a `DoctrineEnvelope` reference.

(c) **Immediate steps.** The candidate: (1) creates a risk register entry for the breach citing `DoctrineEnvelope`, `SanctionedActionsLedger`, and `RatificationLedger`; (2) preserves the evidence of the circulated policy and the two downstream operations; (3) escalates to the Governance Lead with the evidence bundle; (4) recommends a suspension of any further reliance on the unratified policy pending formal ratification or rescission; and (5) documents the escalation in the corridor incident log.

(d) **Retroactive ratification.** The governance body may convene a `SovereignQuorum` proceeding to ratify the policy amendment retroactively. If quorum is met, a `DoctrineEnvelope` is submitted with a note in the rationale field documenting the retroactive nature of the ratification. The two downstream operations must then be assessed against the retroactively ratified policy. Retroactive ratification does not eliminate the prior breach from the audit trail; it only resolves the prospective doctrinal status of the policy. The breach record and the escalation record are retained for seven years.

(e) **Regulatory mapping.** The Basel Committee — Corporate governance principles for banks requires clear audit trails for material governance decisions; this breach produces an audit finding against that anchor. ISO 37301 (Compliance management) requires systematic monitoring to detect compliance failures; the three-week delay in detection is itself a monitoring failure. The OECD Principles of Corporate Governance requires board accountability; the governance actors who circulated an unratified amendment bypassed the accountability structure. All three anchors support the escalation and remediation actions.


## 6. Section C — Artefact Inspection (30 marks)

Three inspection tasks; each carries 10 marks. Candidates are presented with a governance record (reproduced below) and must identify defects, state the regulatory consequence, and describe the remediation.

---

### C.01 — Inspect the following `DoctrineEnvelope` record (10 marks)

```json
{
  "gov_fabric_id": "a3f7c9e2-0b4d-4e1a-9f3c-2b8d7e6a1c5f",
  "corridor_ref": "corridor:sandbox:governance-or",
  "persona_ref": "persona:kn:sandbox:governance:or:candidate-001",
  "concept_tag": "DoctrineEnvelope",
  "state_code": 1,
  "evidence_ref": "https://evidence.sandbox.kore.net/a3f7c9e2",
  "anchor_tx_id": null,
  "anchor_pending": true,
  "lick_mac": "hmac-sha256:a1b2c3d4e5f6...",
  "lick_sig": null,
  "recorded_at": "2026-04-29T08:00:00Z",
  "pillar_ref": "Bond of Honour issuance, retention, and revocation.",
  "regulatory_anchor": "Basel Committee - Corporate governance principles for banks"
}
```

**Question.** Identify all defects in this record, state the sovereign consequence of each defect, and describe the remediation procedure.

**Model answer (10 marks).**

Defect 1: `anchor_tx_id=null` and `anchor_pending=true`. The record was written at 08:00:00Z; if the current time is more than 90 seconds later, the anchor SLO has been breached. A `DoctrineEnvelope` record without an anchor cannot be presented as confirmed evidence to a Board, regulator, or Bond Court. Remediation: escalate to the Governance Lead immediately; notify the Sovereign Auditor if the gap exceeds 300 seconds; queue the record for compaction anchoring.

Defect 2: `lick_sig=null`. The RSA-4096 envelope signature is missing. This means the record's non-repudiation is absent. The record has an HMAC-SHA256 MAC (`lick_mac`) for integrity but lacks the asymmetric signature required for non-repudiation. The gateway should not have accepted a record with a null RSA-4096 signature; its presence suggests either a validation bypass or a system defect. Remediation: investigate the gateway admission logic; the record must be retracted (if still in PENDING anchor state) and resubmitted with a valid `lick_sig`; escalate the admission bypass as a Sentinel case.

Defect 3: `state_code=1` (ACCEPTED) despite `anchor_pending=true`. A record is only `state_code=1` when fully confirmed, including anchoring. An `anchor_pending=true` record should carry `state_code=2` (PENDING). The premature ACCEPTED state misrepresents the record's confirmation status. Remediation: correct the state code in the persistence layer through an authorised Sovereign Auditor operation; do not use the record as confirmed evidence until the correction is made and the anchor completes.

---

### C.02 — Inspect the following `GovernanceBallot` record (10 marks)

```json
{
  "ballot_id": "b7d2e1f0-3a5c-4b2d-8e9f-1a6c4d7e2b3a",
  "corridor_ref": "corridor:sandbox:governance-or",
  "category": "CONSTITUTIONAL",
  "eligible_member_count": 10,
  "quorum_required": 6,
  "votes_cast": 7,
  "state_code": "CLOSED",
  "closed_by": "persona:kn:governance:lead-officer",
  "closed_at": "2026-04-29T10:00:00Z",
  "anchor_tx_id": "korechain:sandbox:tx:7a2b3c4d",
  "anchor_pending": false
}
```

**Question.** Identify all defects in this record, state the sovereign consequence of each defect, and describe the remediation procedure.

**Model answer (10 marks).**

Defect 1: `quorum_required=6` is incorrect for a CONSTITUTIONAL category ballot with 10 eligible members. The correct computation is 10 × 0.67 = 6.7, rounded up to 7. The quorum requirement should be 7, not 6. With `quorum_required` incorrectly set to 6, the ballot was closed with 7 votes when 7 should have been the minimum — in this instance the ballot may in fact have met the correct quorum, but the recorded threshold is wrong. Sovereign consequence: the `SovereignQuorum` configuration is in error; any ballot closed using this configuration may have been closed on a false threshold. All CONSTITUTIONAL ballots closed in the same period must be reviewed. Regulatory anchor: ISO 37301 (Compliance management). Remediation: correct the `SovereignQuorum` configuration; audit all CONSTITUTIONAL ballots closed under the incorrect threshold; re-validate.

Defect 2: `state_code="CLOSED"` is a string value rather than an integer ordinal. The canonical data model specifies `state_code` as a smallint. A string value suggests a schema migration issue or a bespoke write path that bypasses the canonical model. Sovereign consequence: the record may not be correctly processed by downstream systems that parse `state_code` as an integer. Remediation: investigate the write path; normalise the record to the canonical integer representation; verify downstream processing.

---

### C.03 — Inspect the following Sentinel Case record (10 marks)

```json
{
  "sentinel_case_id": "c4e9f2a1-7b3d-4c2e-9f1a-3b8d5e6c7f2a",
  "persona_ref": "persona:kn:sandbox:governance:or:candidate-007",
  "corridor_ref": "corridor:sandbox:governance-or",
  "case_state": "CASE_OPEN",
  "violation_type": "lick_signature_missing",
  "evidence_refs": [],
  "regulatory_anchor": "OECD Principles of Corporate Governance",
  "opened_at": "2026-04-29T09:30:00Z",
  "resolved_at": null,
  "anchor_tx_id": "korechain:sandbox:tx:9c1d2e3f",
  "escalation_ref": null
}
```

**Question.** Identify all defects in this record, state the sovereign consequence of each defect, and describe the remediation procedure.

**Model answer (10 marks).**

Defect 1: `evidence_refs=[]`. The Sentinel case record contains no evidence references. A `CASE_OPEN` without evidence references cannot support an escalation, a Bond Court referral, or a remediation decision. The violation type (`lick_signature_missing`) identifies the trigger but without the specific record reference or operation log, the case cannot be investigated or closed. Sovereign consequence: the case remains open indefinitely without a way to determine what operation triggered it. Remediation: the case must be supplemented with evidence references — specifically, the API request log entry that showed the missing LICK signature, the corridor reference, the timestamp, and the persona's current credential state.

Defect 2: `escalation_ref=null` for a case that has been open since 09:30:00Z. The CASE_OPEN state is the initial detection state; depending on the elapsed time, this case may have exceeded the escalation threshold without being promoted to CASE_ELEVATED. Sentinel protocol requires that unresolved CASE_OPEN cases are escalated to CASE_ELEVATED when the persona has not provided a remedy within the prescribed window. The null `escalation_ref` suggests the escalation step has not been taken. Sovereign consequence: write operations for `candidate-007` remain blocked but without an escalation, the case may not be visible to the Sovereign Auditor. Remediation: escalate the case to CASE_ELEVATED; populate `escalation_ref` with the Sovereign Auditor record; notify the Governance Lead.

Note: The `regulatory_anchor` value "OECD Principles of Corporate Governance" is contextually correct for a `lick_signature_missing` violation as it relates to accountability and proper authorisation of governance acts.


## 7. Section D — Doctrinal Essay (40 marks)

One question; 30 minutes; minimum 400 words. The essay must be structured with a statement, substantiation, and conclusion. Model answers are for faculty use.

---

### D.01 — Essay Question (40 marks)

*"The Bond of Honour is the moral architecture of the Kore Nation's governance framework. Without it, no governance act is fully accountable."*

Drawing on the named subsystems, concepts, and regulatory anchors covered in the Orientation credential, evaluate this statement. Your essay must address: (a) what the Bond of Honour is and how it is technically implemented; (b) how at least three other governance concepts depend on or are reinforced by the Bond of Honour; and (c) the regulatory framework that supports the Bond's absolute character.

**Model answer (40 marks).**

**Statement.** The assertion that the Bond of Honour is the moral architecture of the Kore Nation's governance framework is well-supported by the technical design of the governance infrastructure and the regulatory anchors that underpin it. However, the claim that no governance act is *fully* accountable without it is more nuanced: the sovereign technical infrastructure provides machine-verifiable evidence of every act, but the Bond of Honour supplies the personal, non-repudiable commitment that makes accountability morally complete, not merely procedurally sufficient.

**The Bond of Honour — technical implementation.** `BondOfHonour` is defined as: *Sovereign bond document signed by principals.* It is implemented as a governance fabric record within KoreNation (governance fabric), satisfying the doctrinal pillar "Appeals and Bond Court procedure." The record carries the signatory's RSA-4096 signature, the Governance Lead's countersignature, a seven-year retention commitment, and a KoreChain anchor. The bond is absolute from signing: it cannot be unilaterally revoked by the holder or the issuer. Valid revocation requires a Bond Court quorum at the unanimous threshold — the highest threshold in the `SovereignQuorum` taxonomy. The bond's absolute character is enforced at both the technical layer (Sentinel cannot mark a bond REVOKED without a `SovereignJudgement` reference) and the regulatory layer.

**Three governance concepts reinforced by the Bond of Honour.** First, `RoleClaim (GOV)` is the technical claim that marks a principal as Governance family, but its moral weight derives from the Bond of Honour. A principal holds a `RoleClaim (GOV)` under Bond; if they breach the obligations associated with that claim, the Bond Court can be convened and the claim revoked via `RevocationDecree`. Without the Bond, the `RoleClaim (GOV)` is merely a technical credential; with the Bond, it is a personal commitment. Second, `DoctrineEnvelope` records are ratified by quorum, but each quorum member who signs a `DoctrineEnvelope` does so under Bond. The Bond transforms quorum participation from a procedural act into a morally attributable one. Third, `AppealDossier` proceedings depend on the Bond of Honour: the appellant submits under Bond, the panel adjudicates under Bond, and the `SovereignJudgement` issued by the Bond Court is itself an expression of the Bond obligations of the panel. An appeal heard by principals not under Bond would produce a finding of no moral authority, only procedural form.

**Regulatory framework.** The UN Convention against Corruption requires that sovereign instruments be preserved for the period prescribed by law; the seven-year retention requirement for `BondOfHonour` records fulfils this obligation. ISO 37001 (Anti-bribery management) requires documented accountability controls; the Bond of Honour is the governance framework's primary accountability control at the personal level. The Basel Committee — Corporate governance principles for banks requires fit-and-proper governance personnel; the Bond of Honour assessment is the Kore Nation's sovereign equivalent of fit-and-proper verification. The OECD Principles of Corporate Governance require board accountability to the membership; the Bond of Honour makes that accountability personal and non-repudiable.

**Conclusion.** The statement is substantially correct. The Bond of Honour provides the personal moral commitment that the technical infrastructure — LICK signatures, KoreChain anchors, Sentinel monitoring — cannot by itself supply. Technical evidence proves that an act occurred; the Bond of Honour makes the actor accountable for it in the fullest sense. Together, the two constitute a governance architecture that is both verifiable and attributable. The Orientation credential candidate who understands this distinction understands the purpose of the sovereign governance framework: not merely to record what happened, but to hold those responsible to account.
'@
Set-Content -Path $path -Value $content -Encoding UTF8
Write-Host "04 lines: $((Get-Content $path).Count)"
