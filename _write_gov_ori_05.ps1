$path = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\governance\orientation\05-case-scenarios.md'
$content = @'
# Role Family — Governance Family — Orientation (KN-RF-GOV) — Case Scenarios

## 1. Abstract

This case scenario catalogue provides structured sovereign governance cases for the Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). Cases C-01 through C-10 are Active Cases: candidates work through them during the programme in structured facilitation sessions and submit evidence bundles for assessment. Cases C-11 through C-20 are Self-Study Cases: candidates engage them independently and may reference them in written assessments or the doctrinal essay.

Every Active Case carries a 15-mark rubric assessed by the faculty panel. The Active Case total is 150 marks and constitutes 30% of the final credential mark. A candidate who does not submit an evidence bundle for at least 8 of the 10 Active Cases is ineligible for the credential, regardless of other marks.

All cases are anchored to named subsystems (KoreNation, KoreID, Sentinel), named governance concepts, sovereign pillars, and regulatory standards. Model defence paths and panel questions are provided for faculty reference only; they are not distributed to candidates before the session.

## 2. Sovereign Pillars Reference

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Role conduct remains attributable under Bond of Honour discipline.

## 3. Active Cases

### C-01 — Doctrine Without Ratification

**Pillar.** Sovereign doctrine authoring and ratification.

**Subsystem.** KoreNation (governance fabric).

**Concepts.** `DoctrineEnvelope`, `SovereignQuorum`, `RatificationLedger`, `SanctionedActionsLedger`.

**Regulatory anchors.** Basel Committee — Corporate governance principles for banks; ISO 37301 (Compliance management).

**Scenario.** The governance corridor has been operating under a policy amendment for six weeks. A routine `RatificationLedger` audit reveals that no `DoctrineEnvelope` entry exists for the amendment. The amendment was verbally agreed by the governance lead and two senior members at an informal session and circulated via an unsigned email. Four downstream operations have since been executed in reliance on the unenacted policy.

**Candidate brief.** Investigate the audit finding. Determine whether the amendment can be retrospectively ratified. Assess the status of the four downstream operations. Produce a governance failure report and an escalation record. Submit your evidence bundle before the end of the session.

**Regulatory context.** The Basel Committee — Corporate governance principles for banks requires a clear, documented audit trail for all material governance decisions. An amendment that left no `DoctrineEnvelope` and no `SanctionedActionsLedger` entry is invisible to a bank regulatory audit. ISO 37301 (Compliance management) requires systematic compliance monitoring; the six-week gap before detection is itself a monitoring failure.

**Model defence path.** The candidate queries the `RatificationLedger` API to confirm absence of the entry. The candidate identifies the four downstream operations by querying the `SanctionedActionsLedger` for operations citing the amendment. The candidate creates a risk register entry. The candidate prepares a retroactive `DoctrineEnvelope` submission with a rationale statement and routes it for quorum ratification. The candidate documents the retroactive nature explicitly and confirms the downstream operations against the retroactively ratified amendment. All records are LICK HMAC-SHA256 signed and retained.

**Evidentiary recording.** `ratification-ledger-query.json`; `sanctioned-actions-query.json`; `risk-register-entry.json`; `retroactive-doctrine-envelope-draft.json`; `escalation-record.json`; corridor incident log entry.

**Panel questions.**
1. What is the earliest date at which the four downstream operations can be considered doctrinally grounded?
2. Why does the retroactive ratification not eliminate the audit finding from the compliance record?
3. What change to the governance process would have prevented this case?

**Rubric (15 marks).** Correct quorum threshold computation (2); RatificationLedger evidence produced (3); SanctionedActionsLedger evidence produced (2); risk register entry with correct severity (2); escalation record produced (2); doctrinal essay quality (4).

---

### C-02 — Bond of Honour Anchor Failure

**Pillar.** Bond of Honour issuance, retention, and revocation.

**Subsystem.** KoreNation (governance fabric).

**Concepts.** `BondOfHonour`, `AppealDossier`, `SovereignJudgement`.

**Regulatory anchors.** UN Convention against Corruption; ISO 37001 (Anti-bribery management).

**Scenario.** Four Bond of Honour records were written to KoreNation (governance fabric) in a batch operation. All four carry `anchor_pending=true` and `anchor_tx_id=null`. The batch was submitted eight hours ago. The governance corridor's compaction service log shows a KoreChain connectivity error from that period. Two of the four bond holders have since been asked to participate in a Bond Court proceeding.

**Candidate brief.** Determine the current operational status of each Bond record. Assess whether the two bond holders who are required for the Bond Court proceeding can participate with unanchored bonds. Determine the escalation path. Produce your evidence bundle.

**Regulatory context.** The UN Convention against Corruption requires that sovereign instruments be preserved and verifiable. An unanchored Bond of Honour record is preserved in the local persistence layer but is not independently verifiable by a regulator or Bond Court on the KoreChain. ISO 37001 (Anti-bribery management) requires that accountability controls function reliably; an eight-hour anchor failure is a control failure requiring immediate reporting.

**Model defence path.** Candidate queries all four bond records for `anchor_pending=true` status. Candidate computes the elapsed time against the 90-second SLO — 8 hours is a critical breach. Candidate creates risk register entries for each bond with `severity=HIGH`. Candidate escalates to the Governance Lead and the Sovereign Auditor. Candidate advises that the Bond Court proceeding should be postponed until the anchor failure is resolved and the bonds are fully confirmed. Candidate documents that the bonds are active in principle but evidentially incomplete.

**Evidentiary recording.** Bond status query artefacts (×4); KoreChain connectivity log excerpt; risk register entries (×4); escalation to Governance Lead; escalation to Sovereign Auditor (because the court proceeding is affected); recommendation record.

**Panel questions.**
1. Can a Bond Court proceed if two of the required bonds are unanchored? On what doctrinal basis?
2. If the KoreChain connectivity cannot be restored within 48 hours, what contingency process exists?
3. Which of the five regulatory anchors applies most directly to this anchor failure?

**Rubric (15 marks).** Correct elapsed-time computation and SLO breach identification (2); all four bonds assessed (2); escalation to Sovereign Auditor (3); Bond Court postponement recommendation (2); regulatory anchor correctly cited (2); evidence bundle completeness (4).

---

### C-03 — Quorum Miscalculation in Treaty Ratification

**Pillar.** Quorum maths for sovereign approvals.

**Subsystem.** Sentinel (enforcement lane).

**Concepts.** `SovereignQuorum`, `TreatyInstrument`, `GovernanceBallot`, `RatificationLedger`.

**Regulatory anchors.** OECD Principles of Corporate Governance; ISO 37301 (Compliance management); UN Convention against Corruption.

**Scenario.** A `TreatyInstrument` with an external sovereign partner was ratified by a CONSTITUTIONAL `GovernanceBallot`. The ballot was configured with `quorum_required=8` for an eligible member pool of 13. The ballot closed with 9 votes in favour. The `RatificationLedger` shows the treaty as ratified. On review, the external partner's legal team queries whether the ratification quorum was correctly computed.

**Candidate brief.** Independently compute the correct quorum for a CONSTITUTIONAL ballot with 13 eligible members. Determine whether the ballot meets the threshold. If the threshold was incorrectly set, determine the sovereign status of the treaty and the required remediation path. Produce your evidence bundle.

**Regulatory context.** The UN Convention against Corruption requires bilateral treaty instruments to be properly executed; a treaty ratified under an incorrect quorum threshold is procedurally invalid. The OECD Principles of Corporate Governance requires equitable participation of all members. ISO 37301 (Compliance management) requires detection and remediation of compliance failures.

**Model defence path.** Candidate computes: 13 × 0.67 = 8.71, rounded up to 9. The quorum_required was set to 8, not 9. The ballot closed with 9 votes — which meets the correct threshold of 9. However, the SovereignQuorum configuration was wrong; the ballot could have been closed at 8 votes (incorrectly). The candidate must determine whether the ballot was actually closed when the 8th vote was cast, or waited for the 9th. If the ballot closed at 8 votes, it is procedurally invalid; if it remained open until 9 votes were cast, the outcome is valid but the configuration remains a finding. Candidate creates a risk register entry for the incorrect `SovereignQuorum` configuration, requests a Sentinel audit of all CONSTITUTIONAL ballots in the period, and submits a compliance finding report.

**Evidentiary recording.** `sovereign-quorum-computation.json`; `ballot-vote-sequence.json` (to determine when the 8th vs 9th vote was cast); `ratification-ledger-query.json`; risk register entry; compliance finding report; Sentinel audit request.

**Panel questions.**
1. If the ballot was closed at 8 votes, what is the treaty's status and what must occur before it can be presented to the counterparty?
2. What field in the `GovernanceBallot` record would confirm when each vote was cast?
3. Why does an incorrect `SovereignQuorum` configuration persist as a compliance finding even if the ballot outcome was valid?

**Rubric (15 marks).** Correct quorum computation (3); identification of configuration error (2); vote sequence analysis (2); sovereign treaty status determination (3); compliance finding report (2); regulatory anchor application (3).

---

### C-04 — Appeal Without Evidentiary Chain

**Pillar.** Appeals and Bond Court procedure.

**Subsystem.** KoreID (governance plane).

**Concepts.** `AppealDossier`, `SovereignJudgement`, `BondOfHonour`, `ConsentOfTheGoverned`.

**Regulatory anchors.** Basel Committee — Corporate governance principles for banks; ISO 37001 (Anti-bribery management).

**Scenario.** A principal has submitted an `AppealDossier` challenging a governance decision. The dossier was submitted with `state_code=1` (ACCEPTED) but contains no evidence references; `evidence_refs=[]`. The appellant insists the matter be brought to Bond Court immediately. The Governance Lead is uncertain whether to proceed.

**Candidate brief.** Assess the admissibility of the `AppealDossier` in its current state. Advise the Governance Lead on whether the Bond Court proceeding should proceed. Determine what the appellant must supply before the dossier can be considered complete. Produce your evidence bundle including an admissibility assessment.

**Regulatory context.** The Basel Committee — Corporate governance principles for banks requires that governance proceedings be supported by documentary evidence; an appeal without an evidentiary chain provides no basis for the Bond Court panel to evaluate the challenge. ISO 37001 (Anti-bribery management) requires documented accountability; a Bond Court proceeding on an empty dossier creates an accountability gap.

**Model defence path.** Candidate queries the `AppealDossier` record and confirms `evidence_refs=[]`. Candidate advises the Governance Lead that the dossier is procedurally incomplete and the Bond Court should not proceed with an empty dossier. Candidate identifies the evidence required: the original governance decision record, the `DoctrineEnvelope` or `GovernanceBallot` under challenge, the timeline of events, and any `ConsentOfTheGoverned` record relevant to the challenged act. Candidate creates a written admissibility assessment. Candidate sets a deadline for the appellant to supplement the dossier.

**Evidentiary recording.** `appealdossier-query.json`; `admissibility-assessment.json`; `governance-lead-notification.json`; `evidence-requirement-notice.json`; risk register entry if the appellant fails to supplement within the deadline.

**Panel questions.**
1. Can the `AppealDossier` be rejected outright because it was accepted with `state_code=1` despite being empty?
2. What sovereign consequence occurs if the appellant does not supplement the dossier within the deadline?
3. Is the Governance Lead obligated to make the admissibility decision, or can the Bond Court panel make it?

**Rubric (15 marks).** Admissibility assessment produced (3); correct identification of required evidence (3); Governance Lead notification (2); deadline set and documented (2); regulatory anchors applied (2); evidence bundle completeness (3).

---

### C-05 — Treaty Lapse and Sovereign Partnership Review

**Pillar.** Treaty making with external sovereign partners.

**Subsystem.** KoreNation (governance fabric).

**Concepts.** `TreatyInstrument`, `GovernanceTransparencyReport`, `PublicRecordBundle`, `RatificationLedger`.

**Regulatory anchors.** UN Convention against Corruption; OECD Principles of Corporate Governance.

**Scenario.** An active `TreatyInstrument` with a strategic external sovereign partner lapses because the partner failed to renew their countersignature within the prescribed window. The treaty had been in effect for two years and covered data-sharing obligations. Three corridor operations that relied on the treaty's authority are now in an ambiguous legal state. A `GovernanceTransparencyReport` is due in five days.

**Candidate brief.** Determine the treaty's sovereign status. Advise on the three corridor operations. Determine whether the lapsed treaty must be disclosed in the upcoming `GovernanceTransparencyReport`. Determine what the `PublicRecordBundle` must contain regarding the lapse. Produce your evidence bundle.

**Regulatory context.** The UN Convention against Corruption requires that international cooperation instruments be properly maintained and that their lapse be recorded. The OECD Principles of Corporate Governance requires transparent disclosure of material governance events to members; a treaty lapse affecting corridor operations is material.

**Model defence path.** Candidate queries the `TreatyInstrument` record and confirms `state_code=3` (VOID). Candidate identifies the three operations and queries their `SanctionedActionsLedger` entries for treaty references. Candidate advises that the operations no longer have treaty authority and must be reviewed by the Governance Lead. Candidate prepares a transparency disclosure noting the lapse for inclusion in the `GovernanceTransparencyReport`. Candidate prepares a `PublicRecordBundle` update noting the lapse date, the reason (non-renewal by counterparty), and the status of dependent operations.

**Evidentiary recording.** `treaty-instrument-query.json`; `sanctioned-actions-query.json` (for the three operations); `transparency-disclosure-draft.json`; `public-record-bundle-update.json`; escalation to Governance Lead.

**Panel questions.**
1. What must the governance body do before re-engaging the external partner for a new treaty?
2. Is the lapse of the treaty a compliance finding under ISO 37301, and why?
3. Must the three corridor operations be suspended, or can they continue under a different doctrinal basis?

**Rubric (15 marks).** Treaty status correctly determined (2); three operations assessed (3); GovernanceTransparencyReport disclosure (3); PublicRecordBundle update (2); regulatory anchors (2); evidence bundle completeness (3).

---

### C-06 — Governance Transparency Report Delay

**Pillar.** Governance transparency and public ledger posture.

**Subsystem.** KoreID (governance plane); Sentinel (enforcement lane).

**Concepts.** `GovernanceTransparencyReport`, `EthicsCommitteeManifest`, `PublicRecordBundle`, `SanctionedActionsLedger`.

**Regulatory anchors.** ISO 37301 (Compliance management); OECD Principles of Corporate Governance.

**Scenario.** The `GovernanceTransparencyReport` for Q1 was due on 15 April. It is now 25 April and the report has not been submitted. Sentinel has raised a `CASE_OPEN` on the Governance Lead. The `EthicsCommitteeManifest` was last renewed 14 months ago, making it also overdue. A subscriber — a counterparty state — has queried the corridor's compliance status.

**Candidate brief.** As an Orientation tier candidate, assess the compliance state. Determine what immediate obligations you have. Advise on the `EthicsCommitteeManifest` renewal. Prepare a communication for the counterparty subscriber. Produce your evidence bundle.

**Regulatory context.** ISO 37301 (Compliance management) requires systematic monitoring and timely reporting. OECD Principles of Corporate Governance requires that member-facing disclosures be made on time and completely. A counterparty state is entitled to accurate compliance status information.

**Model defence path.** Candidate confirms `CASE_OPEN` on the Governance Lead. Candidate escalates internally to the Governance Lead for the report submission. Candidate documents the escalation. Candidate separately raises a risk register entry for the `EthicsCommitteeManifest` non-renewal (14 months without renewal triggers an automatic `CASE_OPEN` on the committee chair). Candidate prepares a holding communication for the counterparty subscriber acknowledging the delay and providing the expected submission date. Candidate confirms that the `PublicRecordBundle` for the counterparty feed will be updated once the report is submitted.

**Evidentiary recording.** `sentinel-case-query.json`; `escalation-record.json`; `ethics-committee-manifest-query.json`; `manifest-risk-register-entry.json`; `counterparty-communication-draft.json`; `public-record-bundle-status.json`.

**Panel questions.**
1. Which of your actions in this case require a `RoleClaim (GOV)` entitlement, and which can be performed by an unauthenticated user?
2. Does the counterparty subscriber have a right to the full GovernanceTransparencyReport, or only to a summary disclosure?
3. At what point does a `CASE_OPEN` on the Governance Lead escalate to `CASE_ELEVATED`, and what changes when it does?

**Rubric (15 marks).** Correct CASE_OPEN interpretation (2); escalation to Governance Lead (2); EthicsCommitteeManifest risk entry (3); counterparty communication (3); PublicRecordBundle linkage (2); evidence bundle completeness (3).

---

### C-07 — RevocationDecree Without SovereignJudgement Reference

**Pillar.** Quorum maths for sovereign approvals; Role conduct remains attributable under Bond of Honour discipline.

**Subsystem.** Sentinel (enforcement lane).

**Concepts.** `RevocationDecree`, `SovereignJudgement`, `BondOfHonour`, `RoleClaim (GOV)`.

**Regulatory anchors.** OECD Principles of Corporate Governance; ISO 37001 (Anti-bribery management).

**Scenario.** A `RevocationDecree` has been issued for a Governance family principal. The decree was signed by the Governance Lead unilaterally and submitted via the governance corridor. On inspection, the decree contains no `sovereign_judgement_ref` field; the field is absent from the record entirely. Sentinel has posted the decree to KoreChain and executed the `RoleClaim (GOV)` revocation. The principal is now locked out.

**Candidate brief.** Determine whether the decree is valid. Assess whether Sentinel should have rejected it. Assess whether the lock-out is lawful. Determine the remediation path. Produce your evidence bundle.

**Regulatory context.** The OECD Principles of Corporate Governance requires equitable treatment of all participants and due process before revocation of rights. ISO 37001 (Anti-bribery management) requires documented accountability for enforcement actions. A `RevocationDecree` issued without a `SovereignJudgement` reference bypasses the Bond Court — the sovereign due-process institution.

**Model defence path.** Candidate queries the decree and confirms `sovereign_judgement_ref` is absent. Candidate determines the decree is invalid because a valid decree requires reference to the authorising `SovereignJudgement`. Candidate determines Sentinel should have rejected the submission; the absence of `sovereign_judgement_ref` is a gateway-level validation failure. The lock-out is unlawful. Candidate escalates to the Sovereign Auditor for immediate lock-out reversal. Candidate creates a risk register entry documenting the validation bypass as a system defect. Candidate prepares an appeal pathway notice for the wrongfully locked-out principal.

**Evidentiary recording.** `revocation-decree-query.json`; `sovereign-judgement-absence-finding.json`; `sovereign-auditor-escalation.json`; `lock-out-reversal-request.json`; `risk-register-entry.json`; `appeal-pathway-notice.json`.

**Panel questions.**
1. Who is accountable for the Sentinel validation bypass — the submitting principal, the Governance Lead, or the system team?
2. Can the Governance Lead subsequently obtain a valid SovereignJudgement and re-issue the decree?
3. What regulatory anchor most directly addresses the principal's right to due process?

**Rubric (15 marks).** Validity determination with reasoning (3); Sentinel bypass identified as system defect (3); lock-out reversal escalation (3); appeal pathway produced (2); regulatory anchor (2); evidence bundle completeness (2).

---

### C-08 — EthicsCommitteeManifest Tampering Allegation

**Pillar.** Governance transparency and public ledger posture.

**Subsystem.** Sentinel (enforcement lane); KoreID (governance plane).

**Concepts.** `EthicsCommitteeManifest`, `SanctionedActionsLedger`, `RatificationLedger`, `PublicRecordBundle`.

**Regulatory anchors.** ISO 37001 (Anti-bribery management); UN Convention against Corruption.

**Scenario.** An anonymous tip to the governance corridor alleges that the `EthicsCommitteeManifest` was edited after the LICK signature was applied, removing a member who had raised concerns about a recent governance decision. The manifest on file shows `state_code=1` (ACCEPTED) with a valid `anchor_tx_id`. LICK verification of the current manifest body against the signed payload hash produces a mismatch.

**Candidate brief.** Conduct a LICK integrity check. Determine whether the manifest has been tampered with. Determine whether the tampering allegation is substantiated. Identify the breach, escalate appropriately, and produce your evidence bundle.

**Regulatory context.** ISO 37001 (Anti-bribery management) governs anti-bribery controls including the integrity of ethics committee governance. UN Convention against Corruption governs document falsification and the suppression of whistleblower concerns. A LICK signature mismatch on a `state_code=1` record is a sovereign integrity breach.

**Model defence path.** Candidate runs LICK HMAC-SHA256 verification: `hmac-sha256(payload_body, lick_shared_key) !== lick_mac_on_file`. Mismatch confirmed. Candidate escalates immediately to the Sovereign Auditor. Candidate preserves both the on-file manifest and the KoreChain-anchored hash. Candidate does not contact the individuals named in the manifest investigation to preserve the integrity of the inquiry. Candidate creates risk register entry with `severity=CRITICAL`. Candidate advises the Governance Lead that the `EthicsCommitteeManifest` is compromised and must be treated as void until the Sovereign Auditor completes the investigation.

**Evidentiary recording.** `lick-verification-output.json`; `manifest-on-file.json`; `korechain-anchored-hash.json`; `sovereign-auditor-escalation.json`; `risk-register-entry.json` (severity=CRITICAL); `governance-lead-notification.json`.

**Panel questions.**
1. Is a LICK mismatch alone sufficient to conclude tampering, or could it be caused by a system defect?
2. What must the Sovereign Auditor produce as the outcome of their investigation?
3. Is the anonymous tip itself an evidential artefact, and how should it be handled?

**Rubric (15 marks).** LICK verification conducted and result interpreted (3); immediate Sovereign Auditor escalation (3); chain-of-custody preservation (2); risk register severity=CRITICAL (2); regulatory anchors (2); evidence bundle completeness (3).

---

### C-09 — Consent of the Governed — Threshold Dispute

**Pillar.** Appeals and Bond Court procedure; Role conduct remains attributable under Bond of Honour discipline.

**Subsystem.** KoreNation (governance fabric).

**Concepts.** `ConsentOfTheGoverned`, `GovernanceBallot`, `SovereignQuorum`, `SovereignJudgement`.

**Regulatory anchors.** OECD Principles of Corporate Governance; UN Convention against Corruption.

**Scenario.** A governance decision was taken on the basis of a `ConsentOfTheGoverned` record. A group of sovereign members challenge the decision, asserting that the participation threshold for `ConsentOfTheGoverned` was not met. The `ConsentOfTheGoverned` record shows 52% participation, but the challengers assert the corridor's own doctrine requires 60%. The governance corridor documentation does not clearly specify the threshold.

**Candidate brief.** Identify the doctrinal basis for the participation threshold requirement. Determine whether the threshold was met. Assess whether the governance decision stands. Determine whether an `AppealDossier` is warranted. Produce your evidence bundle.

**Regulatory context.** The OECD Principles of Corporate Governance requires equitable treatment of all members; if the participation threshold was not met, the decision disenfranchises the non-participating membership. UN Convention against Corruption governs the legitimacy of consent instruments.

**Model defence path.** Candidate queries the corridor's `SovereignQuorum` configuration for `ConsentOfTheGoverned` participation threshold. If the threshold is not found, candidate queries the corridor's `DoctrineEnvelope` archive for any doctrine setting the threshold. Candidate documents the configuration gap. If the corridor has no documented threshold, candidate advises that the standard (simple majority >50%) applies and the 52% participation meets that default. If the challengers can produce a `DoctrineEnvelope` specifying 60%, candidate advises that the decision is procedurally questionable. Candidate prepares a formal admissibility assessment of an `AppealDossier` pathway.

**Evidentiary recording.** `sovereign-quorum-config-query.json`; `consent-record-query.json`; `doctrine-envelope-archive-search.json`; `threshold-determination-memo.json`; `appeal-dossier-pathway-assessment.json`.

**Panel questions.**
1. If the corridor has no documented threshold, does the governance decision stand, and on what basis?
2. Can the governance body retroactively set a threshold that would invalidate the decision?
3. What is the evidentiary value of a verbal assertion by senior governance officers that the threshold is 60%?

**Rubric (15 marks).** Quorum configuration query (2); DoctrineEnvelope archive search (2); threshold determination (3); appeal pathway assessment (3); regulatory anchors (2); evidence bundle completeness (3).

---

### C-10 — Bond Court — Conduct Under Attributability Doctrine

**Pillar.** Role conduct remains attributable under Bond of Honour discipline.

**Subsystem.** KoreNation (governance fabric); Sentinel (enforcement lane).

**Concepts.** `BondOfHonour`, `AppealDossier`, `SovereignJudgement`, `RevocationDecree`, `SanctionedActionsLedger`.

**Regulatory anchors.** All five regulatory anchors (OECD; Basel; ISO 37001; ISO 37301; UN Convention).

**Scenario.** A full Bond Court proceeding has been convened. The subject principal has been found, by unanimous quorum, to have breached their Bond of Honour obligations through a series of unauthorised governance acts spanning 14 months. A `SovereignJudgement` has been issued. The Bond Court now requires an Orientation tier candidate to prepare the `RevocationDecree` draft, confirm the `SanctionedActionsLedger` entries, and package the final `PublicRecordBundle` for member notification.

**Candidate brief.** Prepare the `RevocationDecree` draft with all required fields including the `sovereign_judgement_ref`. Query the `SanctionedActionsLedger` for all relevant entries. Prepare the `PublicRecordBundle`. Ensure all LICK signatures are in order. Produce your evidence bundle for submission to the Bond Court clerk.

**Regulatory context.** All five regulatory anchors are engaged: the OECD Principles of Corporate Governance (accountability and equitable process); Basel Committee (audit trail integrity for the 14-month span); ISO 37001 (anti-bribery — enforcement of accountability controls); ISO 37301 (compliance monitoring that detected the breach); UN Convention against Corruption (revocation instrument integrity).

**Model defence path.** Candidate drafts `RevocationDecree` with: `revocation_decree_id` (UUIDv4); `persona_ref`; `corridor_ref`; `sovereign_judgement_ref` (citing the `SovereignJudgement` just issued); `state_code=1`; `revocation_effective_at` (as directed by the Bond Court); LICK HMAC-SHA256 MAC; RSA-4096 signature by the candidate's own persona. Candidate queries `SanctionedActionsLedger` for all entries with the subject principal's `persona_ref` over the 14-month window. Candidate packages the `PublicRecordBundle` with sealed judgement summary, `SovereignJudgement` reference, `RevocationDecree` reference, timeline of acts, and regulatory anchors. Candidate verifies all LICK MACs before submission.

**Evidentiary recording.** `revocation-decree-draft.json`; `sanctioned-actions-query.json` (14-month window); `public-record-bundle.json`; `lick-verification-all-records.json`; submission receipt from Bond Court clerk.

**Panel questions.**
1. What is the correct `revocation_effective_at` date — the Bond Court session date or a future date?
2. Can the candidate sign the `RevocationDecree` with their own Orientation-tier credential, or does the decree require a higher-tier signature?
3. What must the member notification in the PublicRecordBundle contain to satisfy OECD Principles of Corporate Governance?

**Rubric (15 marks).** RevocationDecree draft completeness (4); SovereignJudgement reference present (2); SanctionedActionsLedger query (2); PublicRecordBundle completeness (3); LICK verification (2); regulatory anchors all five cited (2).


## 4. Self-Study Cases

Self-study cases are for independent learning. Candidates engage with them outside facilitated sessions. They may reference self-study cases in written assessments. Faculty do not assess self-study cases directly, but may ask candidates to discuss them in the oral review component.

---

### C-11 — DoctrineEnvelope Version Conflict

**Pillar.** Sovereign doctrine authoring and ratification.

**Subsystem.** KoreNation (governance fabric).

**Scenario.** Two competing versions of a `DoctrineEnvelope` have been submitted for the same corridor policy — one by the Governance Lead and one by a Compliance Officer. Both have reached quorum signatures from different sets of principals. Both are in `state_code=1` in the persistence layer. The `RatificationLedger` carries both entries under the same `policy_ref`.

**Directive.** Determine which version is doctrinally authoritative. Identify the conflict-resolution procedure in the sovereign governance framework. Identify the regulatory anchor that governs the situation. Draft a conflict-resolution report for the Governance Lead.

---

### C-12 — GovernanceBallot Spoiled Vote

**Pillar.** Quorum maths for sovereign approvals.

**Subsystem.** Sentinel (enforcement lane).

**Scenario.** A `GovernanceBallot` closed with `state_code=CLOSED` (QUORUM_MET). Post-close audit reveals that two votes in the ballot carry malformed LICK MACs that cannot be verified. If those votes are excluded, the ballot falls below the constitutional quorum threshold.

**Directive.** Determine the sovereign status of the ballot. Determine whether the two votes must be excluded or whether the MAC failure is a technical defect that can be remediated. Identify the applicable `SovereignQuorum` doctrine and regulatory anchor.

---

### C-13 — TreatyInstrument Scope Ambiguity

**Pillar.** Treaty making with external sovereign partners.

**Subsystem.** KoreNation (governance fabric).

**Scenario.** A `TreatyInstrument` in effect for 18 months is invoked by a corridor operation team for a new class of transaction the treaty text does not explicitly mention. The counterparty state asserts the treaty is broad enough to cover the class; the corridor's Compliance Officer asserts it is not.

**Directive.** Determine how the Orientation tier candidate assesses treaty scope ambiguity. Identify the escalation path when internal and counterparty interpretations differ. Identify the sovereign remedy (treaty amendment vs new treaty). Cite the regulatory anchors.

---

### C-14 — SanctionedActionsLedger Sequence Gap

**Pillar.** Governance transparency and public ledger posture.

**Subsystem.** KoreNation (governance fabric).

**Scenario.** The daily compaction cycle of the `SanctionedActionsLedger` detects a monotonic sequence gap between entries 10,441 and 10,443 — entry 10,442 is missing. The corridor processed 3 governance acts in the relevant window.

**Directive.** Determine what a sequence gap means in the context of an append-only ledger. Determine whether the missing entry can be recovered. Determine the sovereign consequence and the regulatory anchors (ISO 37001; Basel Committee). Draft an escalation report.

---

### C-15 — ConsentOfTheGoverned — Revocation After Consent Issued

**Pillar.** Bond of Honour issuance, retention, and revocation.

**Subsystem.** KoreNation (governance fabric).

**Scenario.** Six months after a `ConsentOfTheGoverned` record was issued supporting a governance decision, five of the original consent signatories wish to withdraw their consent, asserting they were misled about the nature of the decision.

**Directive.** Determine whether consent can be retroactively withdrawn. Determine what sovereign process, if any, governs the revocation of a `ConsentOfTheGoverned` record. Determine the regulatory basis. Draft an advisory for the Governance Lead.

---

### C-16 — GovernanceTransparencyReport — Data Accuracy Challenge

**Pillar.** Governance transparency and public ledger posture.

**Subsystem.** KoreID (governance plane).

**Scenario.** A published `GovernanceTransparencyReport` contains a count of ratified `DoctrineEnvelope` records that a sovereign member challenges as inaccurate — the member's own query of the `RatificationLedger` produces a different count.

**Directive.** Determine how the discrepancy is investigated. Determine whether the report must be corrected or retracted. Determine the regulatory anchor (OECD; ISO 37301). Produce a correction workflow outline.

---

### C-17 — PublicRecordBundle — Sealed vs. Unsealed Records

**Pillar.** Role conduct remains attributable under Bond of Honour discipline.

**Subsystem.** KoreID (governance plane).

**Scenario.** A `PublicRecordBundle` is prepared for member review. It includes a reference to a `SovereignJudgement` that the Bond Court has ordered sealed for 18 months pending a related regulatory investigation. An Orientation candidate includes the reference in the bundle in error.

**Directive.** Determine the consequence of publishing a reference to a sealed `SovereignJudgement`. Determine the remediation path. Determine whether the candidate has breached their Bond of Honour. Identify the regulatory anchors (ISO 37001; UN Convention against Corruption).

---

### C-18 — RatificationLedger — Retroactive Entry Request

**Pillar.** Sovereign doctrine authoring and ratification.

**Subsystem.** Sentinel (enforcement lane).

**Scenario.** A governance actor requests that a `RatificationLedger` entry be backdated to align with the informal date of agreement, rather than the date of formal ratification. The actor argues this is an administrative correction.

**Directive.** Explain why backdating an append-only ledger entry is not possible without a system integrity breach. Identify the sovereign consequence of the request. Determine how the historical record can be accurately represented without tampering. Cite ISO 37001 and Basel Committee.

---

### C-19 — EthicsCommitteeManifest — Vacancy During Investigation

**Pillar.** Governance transparency and public ledger posture.

**Subsystem.** Sentinel (enforcement lane).

**Scenario.** The ethics committee loses two of its five members during an active ISO 37001 investigation when both members are placed on a compliance hold. The committee now has three members, creating a potential quorum issue if the committee's constitution requires four for decisions.

**Directive.** Determine the committee's decision-making capacity. Determine whether the `EthicsCommitteeManifest` must be immediately updated. Determine the escalation path for the ongoing investigation. Cite ISO 37001 and the OECD Principles of Corporate Governance.

---

### C-20 — Full Governance Failure Reconstruction

**Pillar.** All seven sovereign pillars.

**Subsystem.** All three (KoreNation, KoreID, Sentinel).

**Scenario.** A retrospective governance audit of a corridor over a 24-month period identifies: (1) three unratified policies in operation; (2) two `GovernanceBallot` closures below constitutional quorum; (3) one `TreatyInstrument` lapsed without disclosure; (4) one `EthicsCommitteeManifest` expired for 22 months; (5) one `BondOfHonour` that was revoked without a `SovereignJudgement` reference; and (6) a `GovernanceTransparencyReport` missing for two consecutive quarters.

**Directive.** Map each failure to its sovereign pillar, subsystem, and regulatory anchor. Prioritise the findings by severity. Determine what remediation steps are required for each finding. Produce a consolidated governance failure report with a recommended remediation timeline. This exercise spans all regulatory anchors and all named concepts and requires citations throughout.


## 5. Evidence Bundle Guidance

Every Active Case submission requires a complete evidence bundle. An incomplete bundle attracts a deduction of 2 marks per missing artefact. An evidence bundle must contain the following elements as a minimum:

| Element | Description | Required |
|---|---|:---:|
| Governance record query artefacts | JSON output from the relevant subsystem API query | Yes |
| Risk register entry | JSON record with severity, concept, regulatory anchor, and escalation reference | Yes |
| Escalation record | Accepted notification to Governance Lead or Sovereign Auditor | Yes |
| Corridor incident log entry | Timestamped log entry signed with LICK HMAC-SHA256 | Yes |
| Candidate declaration | Signed statement that the bundle is complete and submitted under Bond of Honour | Yes |

All artefacts must be LICK HMAC-SHA256 signed by the candidate's persona. All artefacts are retained for seven years.

## 6. Regulatory Anchor Quick Reference

| Anchor | Cases | Primary Pillar |
|---|---|---|
| OECD Principles of Corporate Governance | C-01, C-03, C-04, C-05, C-07, C-09, C-10 | Governance transparency and public ledger posture |
| Basel Committee — Corporate governance principles for banks | C-01, C-02, C-04, C-08, C-10 | Sovereign doctrine authoring and ratification |
| ISO 37001 (Anti-bribery management) | C-02, C-06, C-08, C-10 | Bond of Honour issuance, retention, and revocation |
| ISO 37301 (Compliance management) | C-01, C-03, C-05, C-06, C-10 | Quorum maths for sovereign approvals |
| UN Convention against Corruption | C-02, C-03, C-05, C-07, C-08, C-09, C-10 | Treaty making with external sovereign partners |
'@
Set-Content -Path $path -Value $content -Encoding UTF8
Write-Host "05 lines: $((Get-Content $path).Count)"
