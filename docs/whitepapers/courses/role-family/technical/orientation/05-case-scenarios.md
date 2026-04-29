# Role Family — Technical Family — Orientation (KN-RF-TEC) — Case Scenarios

## 1. Abstract

This document provides the twenty case scenarios for the Technical Family Orientation credential
(`KN-RF-TEC`, reference `KN-CM-RF-TEC-ORI-001`). Cases C-01 through C-10 are active assessment
cases; cases C-11 through C-20 are self-study cases for extended preparation. Each case is
structured identically: a scenario narrative, ten analysis questions, and a fifteen-mark rubric.
Candidates must answer all ten questions per active case in the case-scenario assessment
component.

The case scenarios are drawn from the operational and compliance domains of the Technical Family
and are anchored to real sovereign artefacts, named concepts, Sovereign Pillars, regulatory
standards, and CLI commands documented in the student handbook. Every scenario is plausible within
the KoreNet production environment and designed to produce nuanced doctrine analysis, not binary
recall.

Bond of Honour governs all answers. Evidence assertions must be supported by reference to
specific artefacts and sovereign commands. Speculation without doctrinal grounding earns zero
marks.

---

## 2. Scoring Framework

| Component | Marks per active case | Total for 10 active cases |
|---|---|---|
| Per-question mark (10 questions × 1.5 marks) | 15 | 150 |
| Bond of Honour disciplinary attribution | Assessed per case | Up to 5 bonus marks per case |

### Pass threshold (case-scenario component)
Minimum 60% of available marks across all ten active cases.

### Distinction threshold
80% of available marks including all bonus marks.

### Rubric legend

| Grade | Mark range per case |
|---|---|
| Distinction | 13–15 |
| Merit | 11–12 |
| Pass | 9–10 |
| Near-miss | 7–8 |
| Fail | 0–6 |

---

## 3. Active Cases C-01 through C-10

---

### C-01 — RoleClaim Activation Failure at Onboarding

**Scenario.** Engineer Okafor joins the Technical Family on 1 March 2026. On day one, she
attempts to retrieve her `RoleClaim (TEC)` and receives:

```json
{
  "http_status": 404,
  "reason": "claim_not_found",
  "message": "No RoleClaim(TEC) found for persona:kn:production:payments:tec:analyst-okafor"
}
```

Her manager confirms that the onboarding request was submitted three weeks ago.

**Questions.**

1. State the expected `claim_status` value for a newly activated TEC engineer.
2. Name the artefact a GOV officer must create before a `RoleClaim (TEC)` can be issued.
3. Identify the Sovereign Pillar most directly relevant to this scenario.
4. Write the CLI command Okafor should use to check whether her persona has an active
   `ContributorBond`.
5. Write the CLI command the GOV officer should use to issue a `RoleClaim (TEC)` for Okafor's
   persona. Output to `./okafor-role-claim.json`.
6. After the `RoleClaim (TEC)` is issued, what further artefact must be created before Okafor may
   take any corridor action?
7. State the regulatory standard that governs the identity lifecycle event log for this claim
   issuance.
8. What Bond of Honour obligation does the GOV officer incur upon signing the claim issuance?
9. If the GOV officer fails to issue the claim within the thirty-day SLA, what escalation path
   applies?
10. State the KoreChain anchor requirement for the `RoleClaim (TEC)` issuance record.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All ten answers correct; regulatory and Bond of Honour provisions cited with accuracy |
| 13–14 | Nine answers correct; regulatory standard correctly cited |
| 11–12 | Eight answers correct; Bond of Honour obligation partially addressed |
| 9–10 | Seven answers correct; regulatory standard not cited |
| 7–8 | Six answers; doctrine partially correct |
| 0–6 | Fewer than six correct answers or foundational errors |

---

### C-02 — ChangeEnvelope Anchor Gap

**Scenario.** During a post-deployment audit, the sovereign auditor identifies twelve
`ChangeEnvelope` records in the `corridor:production:settlements` namespace where the
`anchor_tx_id` is populated but `slo_write_met: false`. All twelve records were submitted between
02:00 and 03:00 UTC on 18 April 2026. The `PerformanceBudgetContract` compliance report for that
window shows `slo_write_compliance_pct: 0.0`.

**Questions.**

1. What does `slo_write_met: false` indicate about the anchor latency for these records?
2. Under which Sovereign Pillar does the audit obligation that discovered this gap fall?
3. Name the two SLO thresholds that may have been breached and specify their values.
4. State the first three actions the IncidentScribe must take within 15 minutes of the case
   opening.
5. Write the CLI command to retrieve the SLO compliance report for `corridor:production:settlements`
   for the window `2026-04-18T02:00:00Z` to `2026-04-18T03:00:00Z`.
6. State which regulatory standard requires that this SLO breach be recorded in the sovereign
   evidence trail.
7. The auditor discovers that the KoreChain writer process was paused due to a maintenance window
   that was not formally registered. Under Bond of Honour, who is accountable for the gap?
8. What artefact must the IncidentScribe produce within 24 hours to document root cause and
   corrective action?
9. How long must the postmortem artefact be retained?
10. State the condition under which the `ChangeEnvelope` records with `slo_write_met: false` may
    be considered compliant post-remediation.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; BCBS 239 cited for lineage; corrective artefact named correctly |
| 13–14 | Nine correct; one regulatory standard missing |
| 11–12 | Eight correct; root cause accountability partially addressed |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-03 — ReviewQuorum Onboarding Contention

**Scenario.** A `ReviewQuorum` record `quorum-0x7b3c` is in `state: OPEN` for
`corridor:production:infrastructure`. It has two reviewer signatures but neither reviewer holds a
`CodeCustodyKey`. The `ChangeEnvelope` author, Engineer Petrov, needs the envelope sealed before
the end of the business day. The only `CodeCustodyKey` holder currently rostered is on annual
leave.

**Questions.**

1. Define `CodeCustodyKey` authority and state why it is mandatory for a `ReviewQuorum`.
2. State whether `quorum_met: true` can be reached without a `CodeCustodyKey` holder under
   standard policy.
3. Identify which Sovereign Pillar governs the code-review and sign-off cadence.
4. Under what conditions, if any, can a GOV officer grant a temporary waiver for the
   `CodeCustodyKey` requirement?
5. Write the CLI command to add a `CodeCustodyKey`-bearing reviewer signature to the quorum.
   Use reviewer persona `persona:kn:production:infrastructure:gov:custodian-01` and
   quorum-id `quorum-0x7b3c`. Output to `./quorum-custody-sign.json`.
6. After the `CodeCustodyKey` signature is added, write the CLI command to check that
   `quorum_met: true`.
7. State the Bond of Honour obligation of the `CodeCustodyKey` holder who signs a quorum on
   behalf of a rostered colleague who is on leave.
8. If Engineer Petrov attempts to seal the envelope without quorum_met being true, state the
   expected HTTP response and reason code.
9. Name the audit trail entry that is automatically created when a `CodeCustodyKey` signature is
   added to a `ReviewQuorum`.
10. State the regulatory standard that the `CodeCustodyKey` mechanism satisfies.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; waiver conditions accurately stated; regulatory citation correct |
| 13–14 | Nine correct |
| 11–12 | Eight correct; waiver conditions vague |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-04 — DeployEntitlement Anomaly in Production

**Scenario.** At 11:47 UTC, the Sentinel platform flags an anomalous call:

```json
{
  "anomaly_type": "corridor_mismatch",
  "persona_ref": "persona:kn:production:payments:tec:engineer-11",
  "corridor_attempted": "corridor:production:settlements",
  "entitlement_corridor": "corridor:production:payments",
  "http_status_returned": 403,
  "reason": "corridor_out_of_scope"
}
```

The engineer claims the deployment was authorised by a verbal instruction from the Head of
Settlements during a production incident.

**Questions.**

1. What does `corridor_out_of_scope` signify in the sovereign entitlement model?
2. State whether verbal authorisation constitutes a valid sovereign exception under Bond of
   Honour doctrine.
3. Identify the Sovereign Pillar that governs `DeployEntitlement` and production approval
   separation.
4. Write the CLI command to retrieve Engineer 11's full entitlement list and output to
   `./engineer-11-entitlements.json`.
5. What artefact type must exist before a persona may operate in a corridor outside their
   current `DeployEntitlement` scope?
6. State the Bond of Honour consequence for the engineer who acted on a verbal instruction
   without a sovereign artefact.
7. Name the regulatory standard that requires audit trail evidence for all corridor access events.
8. The Head of Settlements is a GOV persona. Write the CLI command the GOV officer should have
   used to create a temporary corridor extension record before the deployment.
9. What is the retention period for the Sentinel anomaly record produced in this scenario?
10. Under what condition can the `corridor_mismatch` Sentinel case be closed?

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; verbal authorisation impermissibility clearly stated; regulatory citation |
| 13–14 | Nine correct |
| 11–12 | Eight correct; GOV command syntax incomplete |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-05 — SDK Misconfiguration and BuildProvenance Failure

**Scenario.** A build pipeline for the `korenet-swift-gateway` service produces a
`BuildProvenance` record with `all_dependencies_reviewed: false` and five packages listed in
`unreviewed_packages`. The artefact is mistakenly deployed to the staging corridor before the
`ArtefactAttestation` is issued.

**Questions.**

1. State the correct state sequence a `BuildProvenance` record must traverse before a deployment
   may proceed.
2. Name the artefact that must be created and in which state before a deployment is permitted.
3. Write the CLI command to register the first unreviewed package `express@4.18.2` (npm) as
   reviewed by `persona:kn:sandbox:technical:or:candidate-003`. Output to `./pkg-register.json`.
4. After all five packages are approved, write the CLI command to re-run the SBOM check. Input
   SBOM: `./sbom-swift-gateway.json`. Output to `./sbom-recheck.json`.
5. What artefact must be re-issued after the SBOM check passes? Write the CLI command.
6. Identify which Sovereign Pillar governs build provenance and artefact attestation.
7. State the Bond of Honour consequence for the engineer who deployed without an
   `ArtefactAttestation`.
8. State the regulatory standard that requires SBOM review as a software supply chain control.
9. Write the CLI command to create the `ArtefactAttestation` for provenance record
   `bp-0xabcdef01234`. Output to `./artefact-attest.json`.
10. What must the TEC engineer do to remediate the staging corridor deployment that proceeded
    without attestation?

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; SBOM remediation path complete; regulatory standard cited |
| 13–14 | Nine correct |
| 11–12 | Eight correct; remediation steps partial |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-06 — LICK Key Provisioning Failure at Rotation

**Scenario.** Engineer Mbeki initiates a persona key rotation. The rotation submission returns:

```json
{
  "http_status": 422,
  "reason": "family_key_not_found",
  "message": "LICK family key ref lick-family:production:tec:engineer-mbeki not found or inactive."
}
```

The engineer cannot proceed. The deadline for key rotation is in 48 hours.

**Questions.**

1. Define the purpose of the LICK family key in the persona key rotation ceremony.
2. State the expected algorithm for the persona signing key and the LICK HMAC algorithm.
3. Identify the Sovereign Pillar most directly relevant to persona key management.
4. Write the CLI command to check the status of the LICK family key for Engineer Mbeki's persona.
   Output to `./family-key-status.json`.
5. Who holds the authority to provision or reactivate a LICK family key?
6. If the family key is not reactivated within 48 hours, what sovereign state does Mbeki's persona
   enter?
7. State the Bond of Honour implication for the provisioning authority who allowed the family key
   to lapse.
8. After the family key is reactivated, write the complete rotation submission command for
   Engineer Mbeki. Use `~/.korenet/mbeki-new.pem` as the new key and `lick-family:production:tec:engineer-mbeki` as the family key ref.
9. What KoreChain anchor must be verified after a successful rotation?
10. State the regulatory standard that mandates periodic rotation of persona signing keys.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; family key authority correctly identified; regulatory citation |
| 13–14 | Nine correct |
| 11–12 | Eight correct; rotation command incomplete |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-07 — Anchor SLO Breach During Batch Window

**Scenario.** At 00:01 UTC, the KoreChain batch writer processes 200 records. By 00:06 UTC, all
records show `anchor_pending: true`. At 00:07 UTC, the Sentinel platform opens a case for
`slo_batch_breach`. The `PerformanceBudgetContract` reports `slo_batch_compliance_pct: 0.0` for
the window 00:00–00:07 UTC.

**Questions.**

1. State the batch SLO threshold value and specify what it measures.
2. State the write SLO threshold value and explain how it differs from the batch SLO.
3. At what time would the write SLO have been breached for the first batch record (assuming a
   single record submitted at exactly 00:01 UTC)?
4. Write the CLI command to check cadence status and verify the number of pending records.
5. Write the CLI command the IncidentScribe must use to open a dossier stub for the breach,
   using `corridor:production:payments` as the corridor and `anchor_slo_breach` as the trigger.
6. State the three pieces of information that must appear in the first dossier timeline entry.
7. Which Sovereign Pillar governs the postmortem that must follow this incident?
8. Name the regulatory standard under which this performance breach must be reported to the
   sovereign auditor.
9. After the backlog is cleared, state the condition the `PerformanceBudgetContract` compliance
   report must show before the incident can be closed.
10. State the maximum time within which the postmortem corrective action plan must be accepted by
    the Sovereign Auditor.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; timeline for SLO breach correctly calculated; regulatory citation |
| 13–14 | Nine correct |
| 11–12 | Eight correct; timeline calculation incorrect by ≤10 seconds |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-08 — Entitlement Gap Resolution

**Scenario.** An automated compliance scan flags that Engineer Park's `DeployEntitlement` for
`corridor:production:card-processing` expired on 15 March 2026. The current date is 29 April
2026. Engineer Park has deployed two builds to the corridor during the gap period.

**Questions.**

1. State what `DeployEntitlement` expiry implies for all deployments made after the expiry date.
2. Write the CLI command to retrieve Engineer Park's current entitlement list.
3. Identify the Sovereign Pillar that governs entitlement separation from production approvals.
4. State the Bond of Honour consequence for the engineer who deployed after entitlement expiry.
5. State the Bond of Honour consequence for the manager who did not ensure timely entitlement
   renewal.
6. What artefact must be raised to document the two non-compliant deployments?
7. Name the GOV artefact that must be issued to re-establish Park's `DeployEntitlement`.
8. State the regulatory standard that requires entitlement gap events to be documented in the
   audit trail.
9. Under what conditions can the two non-compliant deployments be retrospectively ratified?
10. Write the CLI command to initiate the entitlement renewal for Park's persona on the correct
    corridor. Output to `./park-entitlement-renewal.json`.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; Bond of Honour dual accountability stated; regulatory citation |
| 13–14 | Nine correct |
| 11–12 | Eight correct; one accountability not stated |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-09 — On-Call Manifest Vacancy

**Scenario.** At 23:55 UTC, the platform detects that the `OnCallManifest` for
`corridor:production:settlements` has no rostered IncidentScribe for the upcoming 00:00–08:00 UTC
window. The manifest is in `state: UNSIGNED`.

**Questions.**

1. State the three personnel roles that must be populated in a sovereign `OnCallManifest`.
2. Explain what `state: UNSIGNED` implies and what must happen before the manifest becomes valid.
3. Which Sovereign Pillar governs incident authoring and evidence discipline?
4. Write the CLI command to retrieve the current on-call manifest for the corridor and output to
   `./manifest-settlements.json`.
5. Write the CLI command to assign an IncidentScribe to the manifest. Use
   `persona:kn:production:settlements:tec:scribe-03` and the corridor `corridor:production:settlements`.
6. State the Bond of Honour obligation of the TEC lead who allowed the manifest to reach the
   window without a rostered scribe.
7. What Sentinel alert is raised if no `OnCallManifest` is in `state: ACTIVE` when an incident
   case opens?
8. If an incident opens during the vacancy window, which escalation persona receives the
   auto-assigned dossier?
9. State the regulatory standard that requires documented incident response rostering.
10. After the scribe is assigned, state the additional mandatory step before the manifest
    transitions to `ACTIVE`.

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; escalation persona correctly identified; regulatory citation |
| 13–14 | Nine correct |
| 11–12 | Eight correct |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

### C-10 — PerformanceBudgetContract Variance Analysis

**Scenario.** The weekly PerformanceBudgetContract compliance report for
`corridor:production:payments` shows:

| Metric | Week 16 | Week 17 | Week 18 |
|---|---|---|---|
| `slo_write_compliance_pct` | 100.0 | 99.8 | 97.1 |
| `slo_batch_compliance_pct` | 100.0 | 100.0 | 82.4 |
| `anchor_p99_latency_seconds` | 45 | 67 | 312 |

**Questions.**

1. State the sovereign SLO threshold for write anchors and the threshold for batch anchors.
2. Which week first shows a potential write SLO concern and why?
3. Which week shows a definitive batch SLO breach and state the evidence.
4. Write the CLI command to retrieve the Week 18 compliance report for a 7-day window ending
   `2026-04-29T00:00:00Z`. Output to `./w18-compliance.json`.
5. State what the P99 latency of 312 seconds in Week 18 implies about the 300-second batch SLO.
6. Name the Sovereign Pillar under which TEC engineers must analyse and report SLO trends.
7. Write the CLI command to retrieve the full observability SLO report for the same window.
8. Under Bond of Honour, which persona is accountable for escalating the Week 17 degradation
   before it became a Week 18 breach?
9. State the regulatory standard under which SLO trend data must be retained and for how long.
10. What three artefacts must be produced to formally close the Week 18 breach event?

**Rubric.**

| Mark | Criterion |
|---|---|
| 15 | All correct; P99 latency analysis correct; regulatory citation and retention period |
| 13–14 | Nine correct |
| 11–12 | Eight correct; retention period not stated |
| 9–10 | Seven correct |
| 7–8 | Six correct |
| 0–6 | Fewer than six |

---

## 4. Self-Study Cases C-11 through C-20

Cases C-11 through C-20 are provided for extended self-study. They are not assessed in the
`KN-CM-RF-TEC-ORI-001` credential but are representative of the Intermediate credential scope.
Candidates who achieve Distinction on C-01–C-10 are encouraged to attempt these cases.

**C-11** — Multi-corridor `ChangeEnvelope` orchestration across two production corridors.
**C-12** — `ChaosDrillLog` gap exceeding 90 days: remediation and re-attestation path.
**C-13** — `ArtefactAttestation` revocation after a supply chain compromise discovery.
**C-14** — `ReattestationWindow` dispute between manager and Sovereign Auditor.
**C-15** — `SandboxEnvelope` scope negotiation for a new API surface requiring GOV consent.
**C-16** — `BuildProvenance` chain-of-custody handover between two engineering families.
**C-17** — BCBS 239 data lineage reporting using KoreChain anchor trails.
**C-18** — `ContributorBond` reinstatement after a disciplinary conduct review.
**C-19** — `OnCallManifest` handover during a corridor migration to a new family.
**C-20** — `PerformanceBudgetContract` renegotiation following a capacity expansion.

---

*This case-scenario document is a sovereign assessment instrument for the Kore Nation Academy
`KN-CM-RF-TEC-ORI-001` credential. Bond of Honour governs all candidate work.*

---

## 5. Per-Case Answer Keys (Invigilator Reference)

The following answer keys are provided to invigilators. Do not distribute to candidates before
assessment submission.

---

### C-01 Answer Key

1. `claim_status: ACTIVE`
2. GOV must create a `RoleClaim` issuance authorisation record (a GOV-signed `RoleClaim` grant).
3. Sovereign Pillar 1 — Engineering boundaries and GOV consent.
4. `korecli identity contributor-bond --persona persona:kn:production:payments:tec:analyst-okafor`
5. `korecli persona issue-claim --claim-type RoleClaim-TEC --persona persona:kn:production:payments:tec:analyst-okafor --issuing-gov-persona persona:kn:production:gov:officer-01 --out ./okafor-role-claim.json`
6. A `ContributorBond` must be created and in `ACTIVE` state.
7. ISO/IEC 27001 — identity lifecycle event logging.
8. The GOV officer incurs personal Bond of Honour accountability for the veracity of the claim.
9. Escalation to the Sovereign Conduct Board via the Faculty Assessment Committee.
10. The issuance record must be anchored on KoreChain within the 90-second write SLO.

---

### C-02 Answer Key

1. `slo_write_met: false` means the anchor latency exceeded 90 seconds for the record.
2. Sovereign Pillar 5 — Postmortem ownership and corrective action doctrine (auditor review).
3. Write SLO: 90 seconds; Batch SLO: 300 seconds.
4. Open Sentinel case, acknowledge within 15 minutes, open incident dossier stub.
5. `korecli obs slo-report --corridor corridor:production:settlements --window 2026-04-18T02:00:00Z/2026-04-18T03:00:00Z --out ./slo-report-settlements.json`
6. BCBS 239 — risk data aggregation and reporting; requires evidence trail for SLO breaches.
7. The TEC lead and the platform operations persona who scheduled the maintenance window without registering it are jointly accountable under Bond of Honour.
8. An `IncidentScribe` postmortem with a root cause analysis and corrective action plan.
9. 7 years.
10. All twelve records must be re-anchored with `slo_write_met` re-evaluated; or a corrective action note confirming the records are retroactively accepted as non-remedial must be signed by the Sovereign Auditor.

---

### C-03 Answer Key

1. `CodeCustodyKey` authority certifies that the reviewer has verified the commit heritage and build lineage; it is required to ensure the code review chain is anchored to a build authority.
2. No; standard policy requires at least one `CodeCustodyKey` holder; without one, `quorum_met` cannot be set to `true`.
3. Sovereign Pillar 4 — Sovereign code-review and sign-off cadence.
4. A GOV officer may grant a temporary waiver for a defined time window only when an emergency change is in progress and the waiver itself is anchored as a GOV exception record.
5. `korecli review sign-quorum --quorum-id quorum-0x7b3c --reviewer-persona persona:kn:production:infrastructure:gov:custodian-01 --code-custody --out ./quorum-custody-sign.json`
6. `korecli review get-quorum --quorum-id quorum-0x7b3c --out ./quorum-0x7b3c-check.json`
7. The holder incurs personal Bond of Honour accountability for the code heritage verification they are signing; acting for an absent colleague does not reduce this accountability.
8. HTTP 422; reason: `quorum_not_met`.
9. A `CodeCustodyKey` sign event record, anchored on KoreChain.
10. ISO/IEC 27001 — code review controls as part of change management.

---

### C-04 Answer Key

1. `corridor_out_of_scope` means the persona's `DeployEntitlement` does not grant access to the attempted corridor.
2. Verbal authorisation is not a sovereign artefact and confers no entitlement; it is expressly impermissible under Bond of Honour doctrine.
3. Sovereign Pillar 2 — Deployment entitlements and separation from production approvals.
4. `korecli entitlement list-entitlements --persona persona:kn:production:payments:tec:engineer-11 --out ./engineer-11-entitlements.json`
5. A GOV-issued `DeployEntitlement` record for the target corridor.
6. Bond of Honour breach; the engineer is subject to a conduct review; the action must be documented in an incident dossier.
7. SOC 2 Type II — audit trail for all access events.
8. `korecli entitlement create-corridor-extension --from-corridor corridor:production:payments --to-corridor corridor:production:settlements --persona persona:kn:production:payments:tec:engineer-11 --gov-authoriser persona:kn:production:gov:head-settlements --out ./corridor-extension.json`
9. 7 years.
10. The Sentinel case can be closed only after an incident dossier is raised, reviewed, and signed; the engineer's conduct has been reviewed; and the Sovereign Auditor has acknowledged the anomaly record.

---

### C-05 Answer Key

1. Correct sequence: `BuildProvenance` with `all_dependencies_reviewed: true` → `ArtefactAttestation` in `ATTESTED` state → then deployment permitted.
2. `ArtefactAttestation` in `ATTESTED` state.
3. `korecli dependency-registry register --package-name express --package-version 4.18.2 --package-type npm --reviewed-by persona:kn:sandbox:technical:or:candidate-003 --out ./pkg-register.json`
4. `korecli dependency-registry check-sbom --sbom ./sbom-swift-gateway.json --out ./sbom-recheck.json`
5. `BuildProvenance` must be re-issued; command: `korecli build attest-provenance --artefact-ref build:production:korenet-swift-gateway:v<version> --sbom ./sbom-swift-gateway.json --signer persona:kn:sandbox:technical:or:candidate-003 --out ./provenance-new.json`
6. Sovereign Pillar 1 — Engineering boundaries (build authorisation and SBOM review are in-scope TEC obligations but GOV consent is required for production promotion).
7. Bond of Honour breach; engineer must raise an incident dossier and notify the IncidentScribe.
8. ISO/IEC 27001 — software supply chain controls; NIST SP 800-53 — supply chain risk management.
9. `korecli build attest-artefact --provenance-ref bp-0xabcdef01234 --corridor corridor:production:payments --out ./artefact-attest.json`
10. The staging deployment must be rolled back or re-approved with a valid `ArtefactAttestation`; an incident dossier must document the gap.

---

### C-06 Answer Key

1. The LICK family key is the sovereign sponsoring key that validates the new persona signing key during rotation; it anchors the rotation record to the family identity hierarchy.
2. RSA-4096 for the persona signing key; HMAC-SHA256 for LICK envelope signing.
3. Sovereign Pillar 7 — Role conduct remains attributable under Bond of Honour discipline (persona key integrity is a foundational attribution control).
4. `korecli lick check-family-key --family-key-ref lick-family:production:tec:engineer-mbeki --out ./family-key-status.json`
5. The sovereign LICK provisioning authority (a GOV officer or designated LICK administrator).
6. The persona enters `KEY_ROTATION_OVERDUE` state; corridor operations may be suspended depending on policy; a Sentinel case is opened.
7. The provisioning authority has a Bond of Honour obligation to maintain family key availability; lapse without registered maintenance constitutes a conduct event.
8. `korecli lick submit-rotation --persona persona:kn:production:tec:engineer-mbeki --new-key ~/.korenet/mbeki-new.pem --old-key ~/.korenet/persona-signing.pem --family-key-ref lick-family:production:tec:engineer-mbeki --out ./rotation-submission.json`
9. The rotation record `anchor_tx_id` must be verified with `anchor_pending: false` and `slo_write_met: true`.
10. NIST SP 800-53 — key management controls (periodic key rotation requirement).

---

### C-07 Answer Key

1. Batch SLO: 300 seconds; it measures the maximum latency from record submission to KoreChain commit for any record in the batch window.
2. Write SLO: 90 seconds; it measures individual record anchor latency; the batch SLO covers aggregate latency for all records in a cadence window.
3. 00:01:30 UTC (90 seconds after the first record was submitted at 00:01 UTC).
4. `korecli chain cadence-status --profile ~/.korenet/candidate-<NNN>.toml --out ./cadence-status.json`
5. `korecli incident open-stub --persona persona:kn:production:payments:tec:on-call-01 --corridor corridor:production:payments --trigger anchor_slo_breach --description "Batch SLO breach: 200 records pending beyond 300 seconds at 00:07 UTC 2026-04-29" --out ./incident-stub.json`
6. (1) Observation timestamp in ISO 8601 UTC; (2) number of affected records; (3) persona handle of the author (Bond attribution).
7. Sovereign Pillar 5 — Postmortem ownership and corrective action doctrine.
8. BCBS 239 — risk data aggregation; the SLO breach constitutes a data integrity event.
9. `slo_batch_compliance_pct: 100.0` for the window after remediation; and `pending_records: 0` in the cadence status.
10. 14 calendar days.

---

### C-08 Answer Key

1. All deployments made after entitlement expiry are non-compliant; they are treated as unauthorised corridor access events.
2. `korecli entitlement list-entitlements --persona persona:kn:production:card-processing:tec:engineer-park --out ./park-entitlements.json`
3. Sovereign Pillar 2 — Deployment entitlements and separation from production approvals.
4. Engineer Park is in breach of Bond of Honour; the deployments must be documented in an incident dossier; a conduct review may follow.
5. The manager is jointly accountable for not ensuring timely entitlement renewal; this is a Bond of Honour supervisory obligation under Sovereign Pillar 6.
6. An incident dossier documenting both non-compliant deployments.
7. A GOV-issued `DeployEntitlement` renewal authorisation record.
8. SOC 2 Type II — audit trail and access control compliance.
9. Retrospective ratification requires a GOV officer to issue a signed exception record acknowledging the deployments, plus a Sovereign Auditor review; both signatures must be anchored.
10. `korecli entitlement renew-deploy --persona persona:kn:production:card-processing:tec:engineer-park --corridor corridor:production:card-processing --gov-authoriser persona:kn:production:gov:officer-01 --out ./park-entitlement-renewal.json`

---

### C-09 Answer Key

1. On-call lead, IncidentScribe, and escalation persona.
2. `UNSIGNED` means the manifest has not been countersigned by the required authority; it cannot accept incident assignments until signed and in `ACTIVE` state.
3. Sovereign Pillar 3 — Incident authoring and evidence discipline.
4. `korecli on-call-manifest current --corridor corridor:production:settlements --out ./manifest-settlements.json`
5. `korecli on-call-manifest assign-scribe --corridor corridor:production:settlements --scribe-persona persona:kn:production:settlements:tec:scribe-03 --out ./manifest-scribe-assign.json`
6. The TEC lead has a Bond of Honour supervisory obligation to ensure manifest completeness before each on-call window; failure is a conduct event.
7. A `MANIFEST_VACANT` Sentinel alert.
8. The escalation persona defined in the platform's default incident escalation policy (typically the GOV on-call persona).
9. ISO/IEC 20000-1 — IT service management; incident management rostering.
10. The manifest must be countersigned by the TEC lead and anchored before transitioning to `ACTIVE`.

---

### C-10 Answer Key

1. Write SLO: 90 seconds; Batch SLO: 300 seconds.
2. Week 17 — `slo_write_compliance_pct: 99.8` indicates one or more write anchors exceeded 90 seconds; the P99 latency rose from 45 to 67 seconds, suggesting degradation approaching the threshold.
3. Week 18 — `slo_batch_compliance_pct: 82.4` is below 100%; the P99 latency of 312 seconds exceeds the 300-second batch SLO.
4. `korecli performance-budget compliance-report --contract-id <contract_id> --window 2026-04-22T00:00:00Z/2026-04-29T00:00:00Z --out ./w18-compliance.json`
5. P99 latency of 312 seconds means that 1% or more of batch records exceeded the 300-second batch SLO; `slo_batch_compliance_pct: 82.4` confirms systemic breach.
6. Sovereign Pillar 5 — Postmortem ownership; and Sovereign Pillar 6 — Continuous re-attestation and monitoring.
7. `korecli obs slo-report --corridor corridor:production:payments --window 2026-04-22T00:00:00Z/2026-04-29T00:00:00Z --out ./w18-obs-slo.json`
8. The TEC lead who reviewed the Week 17 report is accountable under Bond of Honour for not escalating the degradation trend before it became a breach.
9. BCBS 239 — SLO trend data is risk reporting data; retention: 7 years.
10. (1) Incident dossier with root cause; (2) corrective action plan accepted by the Sovereign Auditor; (3) KoreChain-anchored postmortem closure record.

---

*End of Case Scenarios Document — `KN-CM-RF-TEC-ORI-001`*
*Bond of Honour governs all candidate and invigilator use of this document.*

---

## 6. Self-Study Case Structures (C-11 through C-20)

Each self-study case below contains the scenario narrative and ten questions only; answer keys are
not provided. Candidates should draft model answers and submit them to the Faculty Mentor for
informal feedback.

---

### C-11 — Multi-Corridor ChangeEnvelope Orchestration

**Scenario.** A cross-corridor release requires two separate `ChangeEnvelope` records — one for
`corridor:production:payments` and one for `corridor:production:settlements`. Each envelope must
be sealed independently, but both must be available before the coordinated deployment window opens.

1. State the sovereign requirement for deploying a change that spans multiple corridors.
2. Can a single `ReviewQuorum` satisfy both envelopes? Why or why not?
3. State the sequencing constraint: must both envelopes be sealed before either deployment
   proceeds, or may they proceed independently?
4. Write the CLI command to create the second envelope for the settlements corridor.
5. State the Bond of Honour accountability when a multi-corridor deployment fails on one corridor
   but succeeds on another.
6. State which Sovereign Pillar governs multi-corridor change authority.
7. Name the artefact that records the coordinated deployment window.
8. State the KoreChain anchor requirement for the coordination record.
9. Name the regulatory standard that applies to cross-corridor change management.
10. Describe the postmortem obligation if the coordinated deployment fails mid-execution.

---

### C-12 — ChaosDrillLog Gap Exceeding 90 Days

**Scenario.** A periodic compliance scan identifies that
`persona:kn:production:infrastructure:tec:lead-07` has not participated in a documented chaos
drill for 110 days. The maximum interval is 90 days.

1. State the exact sovereign requirement for chaos drill frequency.
2. Write the CLI command to retrieve the last drill log entry for the affected persona.
3. State what Sentinel alert is raised when the 90-day threshold is exceeded.
4. State the Bond of Honour consequence for the TEC lead.
5. State the Bond of Honour consequence for the manager who did not monitor drill compliance.
6. Describe the re-attestation trigger that this gap should produce.
7. Write the CLI command to record a new drill entry for the affected persona.
8. State the regulatory standard that the drill log satisfies.
9. After the new drill entry is recorded, state the further actions required to close the gap.
10. State the maximum chain anchor latency permitted for the new drill log entry.

---

### C-13 — ArtefactAttestation Revocation After Supply Chain Compromise

**Scenario.** A zero-day vulnerability is disclosed for `lodash@4.17.20`, which is listed as a
reviewed dependency in three `BuildProvenance` records currently in production. All three
`ArtefactAttestation` records must be revoked immediately.

1. Define the revocation state for an `ArtefactAttestation`.
2. Write the CLI command to revoke an `ArtefactAttestation` by its id `aat-0x1234abcd`.
3. State what happens to the associated production deployments after attestation revocation.
4. Name the artefact that must be raised to document the supply chain event.
5. State the Bond of Honour obligation of the TEC engineer who originally approved the
   dependency.
6. State the two mandatory remediation actions before new attestations can be issued.
7. State which Sovereign Pillar governs this supply chain event.
8. State the regulatory standard that mandates supply chain compromise response.
9. Write the CLI command to check all active attestations that reference `lodash@4.17.20`.
10. State the KoreChain anchor requirement for the revocation records.

---

### C-14 — ReattestationWindow Dispute

**Scenario.** A `ReattestationWindow` is in `COMPLETED` state with the manager's signature but
the Sovereign Auditor has returned it to `OPEN` state, citing insufficient evidence for one of
the five competence domains.

1. State the four possible states of a `ReattestationWindow`.
2. State what authority allows the Sovereign Auditor to return a window to `OPEN` state.
3. State the Bond of Honour obligation of the persona when the window is returned.
4. Write the CLI command to retrieve the current window and its dispute annotation.
5. State the evidence the persona must supply for the disputed competence domain.
6. State the maximum time the persona has to respond to the dispute before the window becomes
   `OVERDUE`.
7. State the Sovereign Pillar that governs re-attestation.
8. State the regulatory standard under which the dispute record must be retained.
9. Write the CLI command to re-submit the window with the additional evidence.
10. Name the artefact automatically created when the Sovereign Auditor accepts the re-submission.

---

### C-15 — SandboxEnvelope Scope Negotiation

**Scenario.** A new API surface requires the candidate to test operations categorised as
`write-privileged` in the sandbox corridor. The current `SandboxEnvelope` scope does not include
`write-privileged`. A GOV officer must expand the scope.

1. Define the `SandboxEnvelope` and its role in limiting TEC operations.
2. State the sovereign process for expanding the scope of an active `SandboxEnvelope`.
3. Name the GOV artefact that authorises the scope expansion.
4. Write the CLI command to request a scope expansion for `write-privileged` on the current
   envelope.
5. State the Bond of Honour implication if the TEC engineer proceeds without the scope expansion.
6. State which Sovereign Pillar governs scope boundary definition.
7. Name the anchor record that must be created when the scope expansion is approved.
8. State the SLO within which the anchor must be committed.
9. State the regulatory standard that the scope negotiation log satisfies.
10. Describe how the TEC engineer verifies the expansion is active before proceeding.

---

### C-16 through C-20 — Summary Questions Only

Candidates should research and draft answers to the following for self-study.

**C-16 — BuildProvenance chain-of-custody handover:**
State the artefact used to transfer provenance custodianship between families. Identify the two
Bond of Honour signatories required. State the KoreChain anchor requirement.

**C-17 — BCBS 239 data lineage reporting:**
Explain how KoreChain anchor trails satisfy BCBS 239 data lineage requirements. Identify the
three fields in a `ChangeEnvelope` that support lineage tracing. State the reporting cadence.

**C-18 — ContributorBond reinstatement:**
State the five conditions that must be met before a `ContributorBond` can transition from
`SUSPENDED` to `ACTIVE`. Name the two signatories required for reinstatement. State the
mandatory re-attestation step.

**C-19 — OnCallManifest handover during corridor migration:**
State the sovereign process for transferring on-call responsibility when a corridor migrates to a
new engineering family. Identify the mandatory overlap period and the handover artefact.

**C-20 — PerformanceBudgetContract renegotiation:**
State the process for renegotiating SLO thresholds in a `PerformanceBudgetContract`. Identify
the two authorising parties. State the KoreChain anchor requirement for the new contract.

---

## 7. Bond of Honour Attribution Checklist for Case Responses

Before submitting a case-scenario response, candidates must confirm the following:

| Check | Description |
|---|---|
| BH-01 | All assertions reference a named sovereign artefact or Sovereign Pillar |
| BH-02 | All persona references use the canonical form `persona:kn:<tier>:<family>:<track>:<handle>` |
| BH-03 | No answer relies on verbal or informal authorisation as a valid sovereign act |
| BH-04 | Regulatory standards are cited by name (not paraphrased) where required |
| BH-05 | All CLI commands reference `korecli` and include the mandatory `--out` flag where the question requests file output |
| BH-06 | Postmortem obligations include the 7-year retention requirement where evidence is discussed |
| BH-07 | Bond of Honour accountability is stated for each persona named in a conduct scenario |
| BH-08 | State machine answers use the exact state names defined in the handbook |

Candidates who satisfy all eight Bond of Honour checks across an active case earn the full five
bonus marks available for that case.

---

*End of Case Scenarios Document — `KN-CM-RF-TEC-ORI-001`.*
*All case content is sovereign; it may not be reproduced outside the Kore Nation Academy without
written Faculty authorisation.*
