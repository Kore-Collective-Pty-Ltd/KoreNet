$path = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\governance\orientation\03-lab-runbook.md'
$content = @'
# Role Family — Governance Family — Orientation (KN-RF-GOV) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the Role Family Governance Family Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). It covers the sandbox corridor topology, the fifteen-item pre-flight checklist, ten numbered governance-focused lab exercises (L-01 through L-10), three advanced exercises (L-ADV-01 through L-ADV-03) for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult the handbook, not the runbook. The invigilator does not explain concepts covered in the handbook. All exercises in this runbook are designed around the governance obligations of the Orientation tier: policy lifecycle management, risk register maintenance, compliance monitoring, governance committee participation, and escalation procedures under the sovereign governance framework.

All commands in this runbook are executed on the sovereign sandbox corridor `corridor:sandbox:governance-or`. Attempts to execute governance commands on production corridors from a sandbox credential are blocked at the gateway and raise a Sentinel `CASE_OPEN` on the persona. No production operation is permitted during a laboratory session under any circumstances.

## 2. Sovereign Pillars

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Evidence over assertion — every pass criterion requires a machine-verifiable artefact.
8. Bond of Honour — candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox Corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:governance-or`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents. All KoreChain anchors on this corridor use the sandbox chain and carry no legal effect outside the Academy assessment framework.

### 3.2 Sandbox Credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:governance:or:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:governance:or:<NNN>`
- Track entitlements: `entitlement:governance:sandbox:or`
- Risk register access token: `risk-register:sandbox:governance:or:<NNN>`
- Compliance monitoring credentials: `compliance-monitor:sandbox:governance:or:<NNN>`

### 3.3 Endpoint Map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.governance.kore.net` |
| KoreNation (governance fabric) | internal via gateway at `/v1/governance/fabric` |
| KoreID (governance plane) | internal via gateway at `/v1/governance/identity` |
| Sentinel (enforcement lane) | internal via gateway at `/v1/governance/sentinel` |
| KoreChain (read) | `chain.sandbox.governance.kore.net` |
| Observability | `obs.sandbox.governance.kore.net` |
| Risk register | `risk.sandbox.governance.kore.net` |
| Compliance monitoring | `compliance.sandbox.governance.kore.net` |

### 3.4 Reset Discipline

Sessions reset on sovereign cadence (18:00 UTC daily). Mid-session resets are at invigilator discretion on Bond infraction or systemic failure. Reset retains all evidence anchors on the sandbox KoreChain; candidates must not assume that their in-session evidence is lost on reset. Candidates who experience a mid-session reset must document the reset in their evidence bundle with a timestamp.

## 4. Pre-Flight Checklist

The invigilator records pre-flight completion in the Bond ledger before any exercise begins. A candidate who begins an exercise with an incomplete pre-flight is in breach of laboratory discipline.

1. Candidate handle issued, acknowledged, and recorded in the cohort register.
2. Workstation NTP-synced; clock drift verified under 100 ms.
3. Sovereign client SDK installed and verified at current version (`korecli version --check`).
4. LICK key family provisioned; candidate signs a known test body and verifies the MAC against `KoreNation (governance fabric)`.
5. KoreID persona certificate valid and visible at the entitlement endpoint; expiry at least 48 hours from session start.
6. Track entitlements visible: `entitlement:governance:sandbox:or`.
7. Corridor manifest version recorded in the session log.
8. Sandbox gateway health returns HTTP 200 on `/v1/health`.
9. Sandbox KoreNation (governance fabric) health returns HTTP 200 via gateway.
10. Sandbox KoreID (governance plane) health returns HTTP 200 via gateway.
11. Sandbox Sentinel (enforcement lane) health returns HTTP 200 via gateway.
12. Sandbox KoreChain reader reachable; last anchor timestamp within 15 minutes.
13. Observability dashboard loaded; candidate identifies own spans by persona reference.
14. Sentinel case dashboard loaded; candidate confirms zero open cases for their persona.
15. Candidate recites Bond of Honour; invigilator counter-signs in the Bond ledger.

Evidence folder structure initialised:

```bash
mkdir -p /home/candidate/evidence/{L-01,L-02,L-03,L-04,L-05,L-06,L-07,L-08,L-09,L-10}
mkdir -p /home/candidate/evidence/{L-ADV-01,L-ADV-02,L-ADV-03}
```

## 5. Laboratory Exercises

### 5.1 L-01 — Policy Submission via `DoctrineEnvelope`

**Outcome mapping.** LO-GOV-ORI-02 (`DoctrineEnvelope`), LO-GOV-ORI-01 (`RoleClaim (GOV)`).

**Objective.** Demonstrate the complete policy lifecycle management workflow from draft to ratified `DoctrineEnvelope` on KoreNation (governance fabric). The candidate authors a policy amendment, collects sandbox quorum signatures, submits the `DoctrineEnvelope`, and verifies KoreChain anchoring within the sovereign evidence SLO.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.1.5.

**Step 1 — Author policy amendment text.**

```bash
cat > /home/candidate/evidence/L-01/policy-draft.txt << 'EOF'
Policy Amendment PA-L01-001
Effective period: sandbox assessment session
Subject: Risk register update cadence for Orientation tier candidates
Amendment: The risk register shall be reviewed not less than once per 24-hour session period.
EOF
```

**Step 2 — Collect sandbox quorum signatures.**

```bash
korecli governance quorum collect-sigs \
  --corridor corridor:sandbox:governance-or \
  --policy-file /home/candidate/evidence/L-01/policy-draft.txt \
  --category STANDARD \
  --out /home/candidate/evidence/L-01/quorum-sigs.json
```

Verify output: `quorum_met=true`, `threshold_category=STANDARD`, `sig_count` meets or exceeds the computed quorum number.

**Step 3 — Submit `DoctrineEnvelope`.**

```bash
korecli governance submit-doctrine \
  --corridor corridor:sandbox:governance-or \
  --doctrine-file /home/candidate/evidence/L-01/policy-draft.txt \
  --quorum-sigs /home/candidate/evidence/L-01/quorum-sigs.json \
  --out /home/candidate/evidence/L-01/doctrine-envelope.json
```

**Step 4 — Verify anchoring within SLO.**

```bash
sleep 95
korecli governance fabric record-status \
  --ref $(jq -r '.gov_fabric_id' /home/candidate/evidence/L-01/doctrine-envelope.json) \
  --out /home/candidate/evidence/L-01/anchor-verify.json
```

Expected state: `anchor_pending=false`, `anchor_tx_id` populated, `state_code=1`.

**Pass criteria.**

- `doctrine-envelope.json` present, LICK-signed, and machine-verifiable.
- `anchor_tx_id` populated within 90 seconds of submission.
- `state_code=1` (ACCEPTED) in the anchor verification record.
- Candidate identifies the doctrinal pillar satisfied: "Bond of Honour issuance, retention, and revocation."
- Sentinel confirms zero new open cases after exercise completion.
- Candidate explains what happens if quorum is not met (gateway returns HTTP 422, `reason=quorum_threshold_not_met`).

**Failure branches.**

- Insufficient quorum signatures: gateway returns HTTP 422; collect missing signatures and resubmit.
- Anchor timeout: `anchor_pending=true` after 90 seconds; document delay and check compaction service status.
- Unsigned body: gateway returns HTTP 401; re-sign with LICK HMAC-SHA256 key and resubmit.

**Evidentiary artefacts.** `policy-draft.txt`, `quorum-sigs.json`, `doctrine-envelope.json`, `anchor-verify.json`.

**Time budget.** 45 minutes.

---

### 5.2 L-02 — Risk Register Update

**Outcome mapping.** LO-GOV-ORI-03 (`SovereignQuorum`), LO-GOV-ORI-04 (`BondOfHonour`).

**Objective.** Demonstrate correct maintenance of the governance risk register. The candidate identifies a governance risk, creates a signed risk register entry with severity classification and mitigation plan, verifies the entry is anchored, and confirms it appears in the compliance monitoring dashboard.

**Pre-conditions.** Pre-flight complete. L-01 completed. Candidate has reviewed handbook §6 (Orientation Role Obligations).

**Step 1 — Identify risk.**

The invigilator presents the candidate with a scenario: a `SovereignQuorum` configuration has not been reviewed in the past 90 days. The candidate classifies the risk.

**Step 2 — Create risk register entry.**

```bash
korecli governance risk-register create \
  --corridor corridor:sandbox:governance-or \
  --risk-title "Stale SovereignQuorum configuration" \
  --severity MEDIUM \
  --concept-tag SovereignQuorum \
  --regulatory-anchor "ISO 37301 (Compliance management)" \
  --mitigation "Initiate quorum configuration review with Governance Lead within 5 business days." \
  --owner $CANDIDATE_PERSONA \
  --out /home/candidate/evidence/L-02/risk-entry.json
```

**Step 3 — Verify entry in compliance monitoring dashboard.**

```bash
korecli governance compliance-monitor list \
  --corridor corridor:sandbox:governance-or \
  --risk-ref $(jq -r '.risk_id' /home/candidate/evidence/L-02/risk-entry.json) \
  --out /home/candidate/evidence/L-02/compliance-check.json
```

**Step 4 — Update risk entry with initial mitigation action.**

```bash
korecli governance risk-register update \
  --risk-id $(jq -r '.risk_id' /home/candidate/evidence/L-02/risk-entry.json) \
  --action "Notified Governance Lead of stale configuration at $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --out /home/candidate/evidence/L-02/risk-update.json
```

**Pass criteria.**

- `risk-entry.json` present, LICK-signed, with `state_code=1` and `anchor_tx_id` populated.
- Compliance monitoring dashboard reflects the new risk entry.
- Candidate correctly identifies the regulatory anchor for the risk (ISO 37301).
- Candidate explains the retention obligation for risk register entries (seven years).
- Candidate demonstrates the update workflow and confirms the update is visible.

**Failure branches.**

- Risk entry not appearing in compliance dashboard: verify `corridor_ref` is correct; resubmit if mismatch.
- Anchor not completing: document delay and notify invigilator.

**Evidentiary artefacts.** `risk-entry.json`, `compliance-check.json`, `risk-update.json`.

**Time budget.** 40 minutes.

---

### 5.3 L-03 — Governance Committee Participation

**Outcome mapping.** LO-GOV-ORI-08 (`GovernanceBallot`), LO-GOV-ORI-09 (`RevocationDecree`).

**Objective.** Demonstrate correct participation in a governance committee session. The candidate prepares an evidence bundle, submits a signed vote on a sandbox `GovernanceBallot`, verifies the quorum calculation, and records their participation in the session log.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.1.10 and §4.2.4.

**Step 1 — Retrieve open ballot.**

```bash
korecli governance ballot list \
  --corridor corridor:sandbox:governance-or \
  --state OPEN \
  --out /home/candidate/evidence/L-03/open-ballots.json
```

The invigilator pre-stages a sandbox ballot for the exercise. Candidate identifies the ballot by `ballot_id`.

**Step 2 — Prepare evidence bundle for vote.**

```bash
mkdir -p /home/candidate/evidence/L-03/vote-bundle
korecli governance ballot vote-prepare \
  --ballot-id $(jq -r '.[0].ballot_id' /home/candidate/evidence/L-03/open-ballots.json) \
  --persona $CANDIDATE_PERSONA \
  --position YES \
  --rationale "Consistent with doctrinal pillar 1 — sovereign doctrine authoring and ratification." \
  --out /home/candidate/evidence/L-03/vote-bundle/vote-draft.json
```

**Step 3 — Submit signed vote.**

```bash
korecli governance ballot submit-vote \
  --vote-draft /home/candidate/evidence/L-03/vote-bundle/vote-draft.json \
  --lick-key lick-family:sandbox:governance:or:$CANDIDATE_NNN \
  --out /home/candidate/evidence/L-03/vote-receipt.json
```

**Step 4 — Verify quorum status.**

```bash
korecli governance sentinel quorum-status \
  --ballot-id $(jq -r '.[0].ballot_id' /home/candidate/evidence/L-03/open-ballots.json) \
  --out /home/candidate/evidence/L-03/quorum-status.json
```

**Step 5 — Record committee participation.**

```bash
korecli governance committee participation-record \
  --corridor corridor:sandbox:governance-or \
  --ballot-id $(jq -r '.[0].ballot_id' /home/candidate/evidence/L-03/open-ballots.json) \
  --vote-receipt /home/candidate/evidence/L-03/vote-receipt.json \
  --out /home/candidate/evidence/L-03/participation-record.json
```

**Pass criteria.**

- `vote-receipt.json` present, LICK-signed, and contains `anchor_tx_id`.
- `quorum-status.json` reflects the updated vote count.
- `participation-record.json` present and retained in evidence bundle.
- Candidate correctly computes the quorum number for a STANDARD category ballot with 10 eligible members (6).
- Candidate explains what happens when a ballot closes below quorum (VOID, `CASE_OPEN`).

**Evidentiary artefacts.** `open-ballots.json`, `vote-draft.json`, `vote-receipt.json`, `quorum-status.json`, `participation-record.json`.

**Time budget.** 50 minutes.

---

### 5.4 L-04 — Compliance Monitoring Task

**Outcome mapping.** LO-GOV-ORI-06 (`RatificationLedger`), LO-GOV-ORI-11 (`GovernanceTransparencyReport`).

**Objective.** Execute a compliance monitoring task against the `RatificationLedger` for the sandbox corridor. The candidate queries the ledger for the current session period, verifies sequence integrity, identifies any gaps, and records the monitoring outcome.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.2.8 and §5.4.

**Step 1 — Query RatificationLedger for session period.**

```bash
korecli governance ledger query \
  --corridor corridor:sandbox:governance-or \
  --from "$(date -u -d 'today' +%Y-%m-%dT00:00:00Z)" \
  --to "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --out /home/candidate/evidence/L-04/ledger-query.json
```

**Step 2 — Verify sequence integrity.**

```bash
korecli governance ledger verify-sequence \
  --ledger-file /home/candidate/evidence/L-04/ledger-query.json \
  --out /home/candidate/evidence/L-04/sequence-verify.json
```

Expected output: `sequence_gap=false`, `entry_count` matches expected session output.

**Step 3 — Record monitoring outcome.**

```bash
korecli governance compliance-monitor record \
  --corridor corridor:sandbox:governance-or \
  --task "RatificationLedger sequence integrity check" \
  --outcome PASS \
  --evidence-ref /home/candidate/evidence/L-04/sequence-verify.json \
  --regulatory-anchor "ISO 37001 (Anti-bribery management)" \
  --out /home/candidate/evidence/L-04/monitoring-record.json
```

**Step 4 — Check GovernanceTransparencyReport deadline status.**

```bash
korecli governance identity transparency-report deadline-status \
  --corridor corridor:sandbox:governance-or \
  --out /home/candidate/evidence/L-04/report-deadline.json
```

**Pass criteria.**

- `sequence-verify.json` present with `sequence_gap=false`.
- `monitoring-record.json` present, signed, and in compliance dashboard.
- Candidate correctly identifies the regulatory anchor for ledger integrity (ISO 37001).
- Candidate explains the escalation procedure if a sequence gap is detected.
- Candidate confirms awareness of the transparency report deadline.

**Evidentiary artefacts.** `ledger-query.json`, `sequence-verify.json`, `monitoring-record.json`, `report-deadline.json`.

**Time budget.** 40 minutes.

---

### 5.5 L-05 — Escalation Procedure — Bond of Honour Concern

**Outcome mapping.** LO-GOV-ORI-04 (`BondOfHonour`), LO-GOV-ORI-05 (`AppealDossier`).

**Objective.** Demonstrate the correct escalation procedure when a Bond of Honour concern is detected. The invigilator presents the candidate with a sandbox scenario in which a `BondOfHonour` record has `anchor_pending=true` for 180 seconds past the evidence SLO. The candidate must detect, preserve evidence, and escalate per the sovereign escalation doctrine.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.1.7 and §4.3.6.

**Step 1 — Detect Bond of Honour concern.**

The invigilator injects a sandbox Bond record with `anchor_pending=true`. Candidate detects it:

```bash
korecli governance fabric records \
  --corridor corridor:sandbox:governance-or \
  --concept-tag BondOfHonour \
  --anchor-pending true \
  --out /home/candidate/evidence/L-05/pending-bonds.json
```

**Step 2 — Preserve evidence.**

```bash
korecli governance fabric record \
  --ref $(jq -r '.[0].gov_fabric_id' /home/candidate/evidence/L-05/pending-bonds.json) \
  --out /home/candidate/evidence/L-05/bond-snapshot.json
korecli governance chain-query \
  --anchor-tx-id $(jq -r '.[0].anchor_tx_id // "null"' /home/candidate/evidence/L-05/pending-bonds.json) \
  --out /home/candidate/evidence/L-05/chain-status.json
```

**Step 3 — Create risk register incident entry.**

```bash
korecli governance risk-register create \
  --corridor corridor:sandbox:governance-or \
  --risk-title "BondOfHonour anchor SLO breach" \
  --severity HIGH \
  --concept-tag BondOfHonour \
  --regulatory-anchor "UN Convention against Corruption" \
  --evidence-ref /home/candidate/evidence/L-05/bond-snapshot.json \
  --out /home/candidate/evidence/L-05/incident-entry.json
```

**Step 4 — Submit escalation to Governance Lead.**

```bash
korecli governance escalate \
  --corridor corridor:sandbox:governance-or \
  --incident-ref $(jq -r '.risk_id' /home/candidate/evidence/L-05/incident-entry.json) \
  --escalation-type BOND_OF_HONOUR_CONCERN \
  --evidence-bundle /home/candidate/evidence/L-05/ \
  --out /home/candidate/evidence/L-05/escalation-record.json
```

**Step 5 — Halt all pending write operations.**

The candidate verifies no further write operations are submitted on the corridor pending Governance Lead acknowledgement:

```bash
korecli governance corridor write-lock status \
  --corridor corridor:sandbox:governance-or \
  --out /home/candidate/evidence/L-05/write-lock-status.json
```

**Pass criteria.**

- `pending-bonds.json` identifies the target Bond record.
- `bond-snapshot.json` present and LICK-signed.
- `incident-entry.json` present with `severity=HIGH` and correct regulatory anchor.
- `escalation-record.json` present with `state_code=1` (escalation accepted).
- Candidate explains why no independent remedial action is taken (the Bond is absolute; only Bond Court quorum can resolve).
- Candidate states the retention obligation for all evidence artefacts in this exercise (seven years).

**Evidentiary artefacts.** `pending-bonds.json`, `bond-snapshot.json`, `chain-status.json`, `incident-entry.json`, `escalation-record.json`, `write-lock-status.json`.

**Time budget.** 50 minutes.

---

### 5.6 L-06 — `SovereignQuorum` Shortfall Response

**Outcome mapping.** LO-GOV-ORI-03 (`SovereignQuorum`), LO-GOV-ORI-08 (`GovernanceBallot`).

**Objective.** Demonstrate the governance response to a `SovereignQuorum` shortfall on a live ballot. The invigilator stages a sandbox ballot with insufficient votes for a CONSTITUTIONAL category decision. The candidate detects the shortfall, halts the close attempt, notifies the governance body, and records the escalation.

**Pre-conditions.** Pre-flight complete. L-03 completed.

**Step 1 — Detect quorum shortfall.**

```bash
korecli governance sentinel quorum-status \
  --ballot-id sandbox-ballot-constitutional-001 \
  --out /home/candidate/evidence/L-06/quorum-shortfall.json
```

The candidate computes the quorum requirement: CONSTITUTIONAL threshold (≥67%) × eligible members. If `votes_cast < quorum_required`, shortfall is confirmed.

**Step 2 — Halt the ballot close attempt.**

The invigilator attempts to close the ballot. The candidate immediately raises an objection:

```bash
korecli governance ballot close-objection \
  --ballot-id sandbox-ballot-constitutional-001 \
  --reason "Quorum threshold not met: votes_cast < quorum_required for CONSTITUTIONAL category." \
  --evidence-ref /home/candidate/evidence/L-06/quorum-shortfall.json \
  --out /home/candidate/evidence/L-06/close-objection.json
```

**Step 3 — Notify governance body.**

```bash
korecli governance escalate \
  --corridor corridor:sandbox:governance-or \
  --incident-ref $(jq -r '.objection_id' /home/candidate/evidence/L-06/close-objection.json) \
  --escalation-type QUORUM_SHORTFALL \
  --out /home/candidate/evidence/L-06/quorum-escalation.json
```

**Step 4 — Record in risk register.**

```bash
korecli governance risk-register create \
  --corridor corridor:sandbox:governance-or \
  --risk-title "CONSTITUTIONAL ballot quorum shortfall" \
  --severity HIGH \
  --concept-tag SovereignQuorum \
  --regulatory-anchor "ISO 37301 (Compliance management)" \
  --out /home/candidate/evidence/L-06/risk-entry.json
```

**Pass criteria.**

- Candidate correctly computes the CONSTITUTIONAL quorum number.
- `close-objection.json` present and submitted before invigilator closes the ballot.
- `quorum-escalation.json` present with accepted state.
- `risk-entry.json` present with correct regulatory anchor.
- Candidate explains the consequence of closing below quorum (ballot VOID; governance decision has no sovereign effect).

**Evidentiary artefacts.** `quorum-shortfall.json`, `close-objection.json`, `quorum-escalation.json`, `risk-entry.json`.

**Time budget.** 45 minutes.

---

### 5.7 L-07 — `EthicsCommitteeManifest` Monitoring

**Outcome mapping.** LO-GOV-ORI-12 (`EthicsCommitteeManifest`), LO-GOV-ORI-06 (`RatificationLedger`).

**Objective.** Execute the ethics committee manifest monitoring task. The candidate retrieves the current `EthicsCommitteeManifest`, assesses its currency, initiates a refresh workflow when the expiry is within 10 business days, and records the monitoring outcome.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.3.5.

**Step 1 — Retrieve EthicsCommitteeManifest.**

```bash
korecli governance sentinel ethics-manifest get \
  --corridor corridor:sandbox:governance-or \
  --out /home/candidate/evidence/L-07/ethics-manifest.json
```

The invigilator pre-stages the manifest with an expiry 8 business days from the session date.

**Step 2 — Assess manifest currency.**

```bash
korecli governance sentinel ethics-manifest check-expiry \
  --manifest-file /home/candidate/evidence/L-07/ethics-manifest.json \
  --warning-threshold-days 10 \
  --out /home/candidate/evidence/L-07/expiry-check.json
```

Expected output: `expiry_warning=true`, `days_until_expiry=8`.

**Step 3 — Initiate refresh workflow.**

```bash
korecli governance sentinel ethics-manifest refresh-initiate \
  --corridor corridor:sandbox:governance-or \
  --manifest-ref $(jq -r '.manifest_id' /home/candidate/evidence/L-07/ethics-manifest.json) \
  --out /home/candidate/evidence/L-07/refresh-initiation.json
```

**Step 4 — Record monitoring outcome.**

```bash
korecli governance compliance-monitor record \
  --corridor corridor:sandbox:governance-or \
  --task "EthicsCommitteeManifest expiry monitoring" \
  --outcome ESCALATED \
  --evidence-ref /home/candidate/evidence/L-07/refresh-initiation.json \
  --regulatory-anchor "ISO 37001 (Anti-bribery management)" \
  --out /home/candidate/evidence/L-07/monitoring-record.json
```

**Pass criteria.**

- `expiry-check.json` correctly identifies the imminent expiry.
- `refresh-initiation.json` present and accepted.
- `monitoring-record.json` present with `outcome=ESCALATED`.
- Candidate correctly states the regulatory anchor for manifest currency (ISO 37001).
- Candidate explains what Sentinel does when a manifest expires without refresh (`CASE_OPEN` on committee chair).

**Evidentiary artefacts.** `ethics-manifest.json`, `expiry-check.json`, `refresh-initiation.json`, `monitoring-record.json`.

**Time budget.** 35 minutes.

---

### 5.8 L-08 — `PublicRecordBundle` Publication

**Outcome mapping.** LO-GOV-ORI-14 (`PublicRecordBundle`), LO-GOV-ORI-11 (`GovernanceTransparencyReport`).

**Objective.** Demonstrate the `PublicRecordBundle` verification and publication workflow. The candidate verifies the completeness of the sandbox bundle for the current quarter, identifies any missing mandatory outcomes, and publishes the corrected bundle.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.2.7.

**Step 1 — Retrieve current bundle draft.**

```bash
korecli governance identity public-record-bundle get-draft \
  --corridor corridor:sandbox:governance-or \
  --period "2026-Q1" \
  --out /home/candidate/evidence/L-08/bundle-draft.json
```

**Step 2 — Validate bundle completeness.**

```bash
korecli governance identity public-record-bundle validate \
  --bundle-file /home/candidate/evidence/L-08/bundle-draft.json \
  --out /home/candidate/evidence/L-08/validation-report.json
```

The invigilator pre-stages the bundle with one missing mandatory field (`treaty_instrument_headlines`). Candidate detects the gap.

**Step 3 — Supplement missing field.**

```bash
korecli governance identity public-record-bundle supplement \
  --bundle-ref $(jq -r '.bundle_id' /home/candidate/evidence/L-08/bundle-draft.json) \
  --field treaty_instrument_headlines \
  --value "No treaty instruments recorded in this period." \
  --out /home/candidate/evidence/L-08/bundle-supplemented.json
```

**Step 4 — Publish corrected bundle.**

```bash
korecli governance identity public-record-bundle publish \
  --bundle-file /home/candidate/evidence/L-08/bundle-supplemented.json \
  --corridor corridor:sandbox:governance-or \
  --out /home/candidate/evidence/L-08/publication-record.json
```

**Pass criteria.**

- Candidate detects the missing field in the validation report.
- `bundle-supplemented.json` contains the `treaty_instrument_headlines` field.
- `publication-record.json` present with `state_code=1` and `anchor_tx_id` populated.
- Candidate correctly identifies the OECD Principles of Corporate Governance as the applicable anchor for transparency obligations.
- Candidate explains the consequence of publishing an incomplete bundle (transparency breach; Board notification triggered).

**Evidentiary artefacts.** `bundle-draft.json`, `validation-report.json`, `bundle-supplemented.json`, `publication-record.json`.

**Time budget.** 40 minutes.

---

### 5.9 L-09 — `RevocationDecree` Status Monitoring

**Outcome mapping.** LO-GOV-ORI-09 (`RevocationDecree`), LO-GOV-ORI-15 (`SovereignJudgement`).

**Objective.** Monitor the execution status of a staged `RevocationDecree` in the sandbox. The candidate verifies that the decree has been executed within the 24-hour SLO, checks the associated `SovereignJudgement` anchor status, and records any compliance concern.

**Pre-conditions.** Pre-flight complete. Candidate has reviewed handbook §4.2.4.

**Step 1 — Retrieve RevocationDecree queue from Sentinel.**

```bash
korecli governance sentinel revocation-queue \
  --corridor corridor:sandbox:governance-or \
  --out /home/candidate/evidence/L-09/revocation-queue.json
```

The invigilator pre-stages a decree initiated 20 hours ago with execution status `PENDING`.

**Step 2 — Check associated SovereignJudgement anchor.**

```bash
korecli governance judgement verify \
  --judgement-id $(jq -r '.[0].judgement_ref' /home/candidate/evidence/L-09/revocation-queue.json) \
  --anchor-status \
  --out /home/candidate/evidence/L-09/judgement-verify.json
```

**Step 3 — Assess SLO compliance.**

```bash
korecli governance compliance-monitor assess-slo \
  --decree-id $(jq -r '.[0].decree_id' /home/candidate/evidence/L-09/revocation-queue.json) \
  --slo-hours 24 \
  --out /home/candidate/evidence/L-09/slo-assessment.json
```

**Step 4 — Record monitoring outcome and escalate if at risk.**

Because 20 hours have elapsed with execution still PENDING, the candidate creates a compliance risk entry:

```bash
korecli governance risk-register create \
  --corridor corridor:sandbox:governance-or \
  --risk-title "RevocationDecree execution approaching SLO deadline" \
  --severity HIGH \
  --concept-tag RevocationDecree \
  --regulatory-anchor "OECD Principles of Corporate Governance" \
  --out /home/candidate/evidence/L-09/risk-entry.json
```

**Pass criteria.**

- `revocation-queue.json` correctly identifies the pending decree.
- `judgement-verify.json` present; anchor status noted.
- `slo-assessment.json` flags SLO risk correctly.
- `risk-entry.json` present with `severity=HIGH`.
- Candidate explains the consequence of execution failure (persona retains entitlement; Bond Court must re-issue or reaffirm decree).

**Evidentiary artefacts.** `revocation-queue.json`, `judgement-verify.json`, `slo-assessment.json`, `risk-entry.json`.

**Time budget.** 40 minutes.

---

### 5.10 L-10 — `ConsentOfTheGoverned` and `TreatyInstrument` Verification

**Outcome mapping.** LO-GOV-ORI-10 (`ConsentOfTheGoverned`), LO-GOV-ORI-07 (`TreatyInstrument`).

**Objective.** Verify the integrity of a `ConsentOfTheGoverned` record and a `TreatyInstrument` record in the sandbox. The candidate checks participation thresholds, counterparty countersignature status, and confirms both records are correctly ledgered on the `RatificationLedger`.

**Pre-conditions.** Pre-flight complete. L-04 completed.

**Step 1 — Retrieve ConsentOfTheGoverned record.**

```bash
korecli governance fabric records \
  --corridor corridor:sandbox:governance-or \
  --concept-tag ConsentOfTheGoverned \
  --out /home/candidate/evidence/L-10/consent-records.json
```

**Step 2 — Verify participation threshold.**

```bash
korecli governance consent verify-threshold \
  --consent-id $(jq -r '.[0].gov_fabric_id' /home/candidate/evidence/L-10/consent-records.json) \
  --out /home/candidate/evidence/L-10/consent-threshold.json
```

**Step 3 — Retrieve TreatyInstrument and check counterparty countersignature.**

```bash
korecli governance fabric records \
  --corridor corridor:sandbox:governance-or \
  --concept-tag TreatyInstrument \
  --out /home/candidate/evidence/L-10/treaty-records.json
korecli governance treaty countersig-status \
  --treaty-id $(jq -r '.[0].gov_fabric_id' /home/candidate/evidence/L-10/treaty-records.json) \
  --out /home/candidate/evidence/L-10/treaty-countersig.json
```

**Step 4 — Verify both records on RatificationLedger.**

```bash
korecli governance ledger check-entry \
  --record-ref $(jq -r '.[0].gov_fabric_id' /home/candidate/evidence/L-10/consent-records.json) \
  --out /home/candidate/evidence/L-10/consent-ledger-check.json
korecli governance ledger check-entry \
  --record-ref $(jq -r '.[0].gov_fabric_id' /home/candidate/evidence/L-10/treaty-records.json) \
  --out /home/candidate/evidence/L-10/treaty-ledger-check.json
```

**Pass criteria.**

- `consent-threshold.json` confirms participation threshold is met.
- `treaty-countersig.json` confirms counterparty has countersigned within 30-day window.
- Both records present on `RatificationLedger`.
- Candidate correctly identifies the regulatory anchor for treaty instrument records (UN Convention against Corruption).
- Candidate explains the consequence of an unsigned treaty instrument (it lapses; archived as VOID).

**Evidentiary artefacts.** `consent-records.json`, `consent-threshold.json`, `treaty-records.json`, `treaty-countersig.json`, `consent-ledger-check.json`, `treaty-ledger-check.json`.

**Time budget.** 45 minutes.

---

## 6. Advanced Exercises

### 6.1 L-ADV-01 — Full Policy Lifecycle: Draft to Public Record

**Objective.** Complete the end-to-end policy lifecycle from initial draft through `DoctrineEnvelope` ratification, `RatificationLedger` entry, and `PublicRecordBundle` publication. The candidate must coordinate across all three anchor modules — KoreNation (governance fabric), KoreID (governance plane), and Sentinel (enforcement lane) — and produce a complete cross-module evidence chain.

**Scope.** Author a CONSTITUTIONAL-category policy amendment; collect quorum signatures; submit `DoctrineEnvelope`; verify `RatificationLedger` entry; update `PublicRecordBundle`; confirm Sentinel compliance status. Document the complete evidence chain in the session log.

**Pass criteria.** Complete evidence chain across all three modules; `anchor_tx_id` populated for every record; `PublicRecordBundle` published; Sentinel confirms no open cases; candidate verbally defends all five regulatory anchors as they apply to the complete chain.

**Time budget.** 90 minutes.

---

### 6.2 L-ADV-02 — Simulated Bond Court Evidence Preparation

**Objective.** Prepare a complete `AppealDossier` for a simulated Bond Court proceeding. The invigilator presents a scenario in which a governance principal has raised an appeal against a `RevocationDecree`. The candidate assembles the full evidentiary chain, computes the quorum requirement for the Bond Court panel, and submits the dossier via the KoreID appeal registration endpoint.

**Scope.** Retrieve all precipitating event records; construct the chronological evidence chain; verify each record's LICK signature; compute Bond Court quorum requirement (UNANIMOUS category); register the dossier; confirm acceptance.

**Pass criteria.** `AppealDossier` accepted with `state_code=1`; all evidence chain records LICK-signed; Bond Court quorum requirement correctly computed; candidate explains the consequence of an incomplete chain (dossier inadmissible; appeal lapses).

**Time budget.** 90 minutes.

---

### 6.3 L-ADV-03 — Integrated Compliance Monitoring Report

**Objective.** Produce a complete quarterly compliance monitoring report for the sandbox corridor. The report covers: `RatificationLedger` sequence integrity; `EthicsCommitteeManifest` currency; `GovernanceBallot` validity checks; `GovernanceTransparencyReport` deadline compliance; `BondOfHonour` retention audit; and `SanctionedActionsLedger` completeness. All findings are recorded in the risk register with regulatory anchor citations.

**Pass criteria.** Report submitted within the laboratory session; all six monitoring domains covered; each finding cites a regulatory anchor; risk register updated for any open finding; candidate verbally summarises the monitoring outcomes and states what escalation would be required for each open finding.

**Time budget.** 90 minutes.

---

## 7. Laboratory Invariants

1. No operation on a production corridor is permitted during any laboratory session.
2. Every evidence artefact must be LICK HMAC-SHA256 signed before it is submitted as evidence.
3. Every submitted artefact must have `anchor_tx_id` populated before the exercise is marked as passed.
4. The candidate must retain all evidence artefacts for the duration of the programme; post-programme retention follows the seven-year Academy doctrine.
5. Any Sentinel `CASE_OPEN` on the candidate's persona suspends the exercise; the candidate must notify the invigilator immediately.
6. The candidate does not share credentials, evidence, or runbook solutions with other candidates under any circumstances; breach is a Bond of Honour infraction.
7. The candidate recites the Bond of Honour at session opening; any observed breach is escalated immediately by the invigilator.

## 8. Incident Doctrine

When a laboratory incident occurs (system failure, unexpected Sentinel case, anchor SLO breach), the candidate:

1. Halts the current operation.
2. Preserves the current state of all in-progress evidence artefacts.
3. Notifies the invigilator with a verbal report citing the concept tag, the corridor, and the symptom.
4. Creates a risk register entry for the incident.
5. Awaits invigilator instruction before resuming.

Incidents do not constitute automatic exercise failure; a well-handled incident demonstrates sovereign governance competence and may be credited in the rubric.

## 9. Submission and Evaluation Rubric

| Element | Weight | Pass criterion |
|---|---:|---|
| Pre-flight completion | 10% | All 15 items checked; invigilator counter-signed |
| L-01 through L-10 exercises | 50% | Each exercise: evidence artefact LICK-signed, anchored, and retained; pass criteria met |
| Doctrinal defence | 20% | Candidate correctly explains pillar, regulatory anchor, and failure mode for each exercise without notes |
| Escalation behaviour | 10% | Candidate detects and escalates correctly in L-05, L-06, L-09 |
| Evidence bundle completeness | 10% | All artefacts present in the evidence folder at submission; no gaps |

An exercise is scored as PASS (full marks), BORDERLINE (60% of marks; significant gap but not fatal), or FAIL (0 marks; fundamental doctrinal error or missing mandatory artefact). An overall laboratory score below 60% requires a re-sit.

The advanced exercises (L-ADV-01 through L-ADV-03) are marked separately and do not contribute to the Orientation assessment. They serve as progression indicators for the next tier.
'@
Set-Content -Path $path -Value $content -Encoding UTF8
Write-Host "03 lines: $((Get-Content $path).Count)"
