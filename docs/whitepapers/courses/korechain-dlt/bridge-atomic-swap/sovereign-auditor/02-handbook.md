# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Student Handbook

## 1. Abstract

This student handbook is the sovereign institutional textbook for the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). It is authored from the production codebase and sovereign operating doctrine of the Kore Nation. The handbook carries candidates from prerequisite literacy to doctrinal and practical competence at the Sovereign Auditor tier. Contact hours total 300; self-study hours 540; programme duration 22 weeks.

The handbook covers the four anchor modules — KoreBridge, KoreVault, KoreChain, and KoreNation (corridor plane) — and the sovereign doctrine that binds them. Every concept is anchored to a named subsystem; every claim is referenced to production code or a sovereign standard. The handbook is the examiner's marking reference and the candidate's primary study text throughout the programme.

The Sovereign Auditor tier prepares candidates to conduct independent audit of the Bridge & Atomic Swap corridor: to review `BridgeAuditBundle` packages, construct evidence envelopes, form audit opinions, escalate to the Bond Court where required, and produce Board-level findings that satisfy the five regulatory anchors of the track. The handbook adopts sovereign institutional prose: third-person, formal present tense, British English. No section of the handbook is advisory; every statement constitutes doctrinal obligation for the holder of the `KN-SA-DLT-BAS` credential.

The credential pack reference is `KN-CM-DLT-BAS-SA-001`. The six artefacts forming the pack are: `01-syllabus.md`, `02-handbook.md` (this document), `03-lab-runbook.md`, `04-mock-exam.md`, `05-case-scenarios.md`, and `06-instructor-guide.md`. The candidate who does not read the full pack before examination is in deficiency.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

These seven pillars define the doctrinal scope of the track. Every examination question, laboratory exercise, case scenario, and audit finding in this pack traces back to one or more of these pillars. Candidates must be able to recite each pillar and map every track concept to its governing pillar without reference to notes.

## 3. Doctrinal Context

### 3.1 Why the handbook is authored

The Kore Nation operates the Bridge & Atomic Swap corridor as a sovereign instrument — not a commercial offering, not an experiment, but a fiduciary instrument of sovereign settlement. The sovereign posture requires that operators and auditors understand, doctrinally, what they do when they act on this corridor: not merely which commands they execute, but what sovereign obligations those commands discharge.

The handbook exists to inculcate that doctrinal understanding. The Board of Examiners marks candidates against it; faculty calibrate the rubric against it; regulators observe its fidelity to the production codebase. No deviation from the handbook's doctrine is acceptable in examination or in production.

At the Sovereign Auditor tier, the handbook serves an additional function: it is the doctrinal baseline against which the auditor measures operational evidence. When an auditor reviews a `BridgeAuditBundle`, the handbook defines what completeness means. When an auditor forms an opinion, the handbook defines what "unqualified", "qualified", and "adverse" require in evidentiary terms. When an auditor escalates to the Bond Court, the handbook defines the threshold criteria for that escalation.

The Bond of Honour is continuous and absolute. It is not suspended during examination or laboratory sessions. Any act of academic misconduct — falsification of evidence, impersonation, or coordination outside the authorised group — is an irreversible Bond infraction and is escalated to the Board of Examiners without delay.

### 3.2 The Bridge & Atomic Swap track overview

The Bridge & Atomic Swap track carries the mandate: *Cross-ledger atomic swaps with sovereign custody binding.* Its anchor modules are KoreBridge, KoreVault, KoreChain, and KoreNation (corridor plane). Its governing concepts include `HTLC`, `SwapProposal`, `BridgeCustodyKey`, `ClaimProofWindow`, `ReentrancyGuard`, `SovereignIntervention`, `BridgeInventory`, `SwapTelemetry`, `PartialFillBuffer`, `FeeRouter`, `BridgeAttestation`, `CorridorWhitelist`, `SwapRefundPath`, `WitnessCommittee`, `BridgeIncidentDossier`, `ProofRevocation`, and `BridgeAuditBundle`.

The track is one of five KoreChain-DLT tracks in the KoreChain-DLT programme. Each track has its own credential ladder — associate, practitioner, engineer, architect, sovereign-auditor — and the Sovereign Auditor tier is the apex. Holders of `KN-SA-DLT-BAS` serve on Board audit panels, countersign compliance certifications, and function as the sovereign assurance layer over evidence produced by operational tiers.

The canonical `SwapState` machine has four states:

| State | Code | Meaning |
|---|---|---|
| `PENDING` | 0 | Swap proposal received; funding not yet confirmed |
| `TIMELOCKED` | 1 | HTLC lock-hash committed; claim window open |
| `COMPLETED` | 2 | Claim proof verified; swap settled |
| `REFUNDED` | 3 | Claim window elapsed or cancelled; originator refunded |

All audit work begins by verifying that every swap record carries a valid, KoreChain-anchored state transition through each of these states. Un-anchored or inconsistent state transitions are immediate audit findings.

The `APO` state model for operational objects uses four states: `VISIBLE` (object exists in the ledger), `DEPENDABLE` (dependencies satisfied), `AVAILABLE` (ready for action), and `SPENDABLE` (authorised for settlement use). The `TransactionState` constant `FROZEN=12` is applied to objects placed in regulatory or administrative hold; no settlement action may proceed on a FROZEN object.

### 3.3 Track failure modes and sovereign guards

The handbook is structured in part defensively — organised around the failure modes the Kore Nation guards against. The Sovereign Auditor must be able to classify every operational anomaly against one of the following failure-mode categories before forming an opinion.

- **HTLC mishandling.** Hashed time-locked contract governing an atomic swap. Incorrect handling — specifically, the presentation of a claim outside the `ClaimProofWindow`, or the failure to anchor the preimage revelation — produces an evidence gap categorised as EVIDENCE-GAP-CRITICAL.
- **SwapProposal mishandling.** Originator proposal describing both legs and expiry. Un-signed, un-anchored, or expired proposals that are processed rather than rejected constitute audit findings of category PROCESS-BREACH.
- **BridgeCustodyKey mishandling.** Threshold-signed custody key holding bridge inventory. Operations conducted without achieving the 3-of-5 threshold, or with a compromised signer in the quorum, constitute findings of category CUSTODY-BREACH.
- **ClaimProofWindow mishandling.** Window within which claim proofs must be presented. Claims accepted outside the window, or windows shortened without Board ratification, constitute findings of category GOVERNANCE-BREACH.
- **ReentrancyGuard mishandling.** Defence preventing re-entrant claim or refund attempts. Any evidence of double-claim or double-refund on the same HTLC handle constitutes a finding of category EXPLOIT-EVIDENCE.
- **SovereignIntervention mishandling.** Quorum-gated primitive rescuing stuck swaps. Intervention invoked without quorum, or intervention records without KoreChain anchoring, constitute findings of category GOVERNANCE-BREACH.
- **BridgeInventory mishandling.** Live inventory ledger per asset class and corridor. Inventory drift — KoreChain-anchored figures diverging from SwapTelemetry readings beyond the permitted tolerance — is a finding of category DRIFT-ALERT.
- **PartialFillBuffer mishandling.** Transient buffer holding partially-filled swaps. Buffers not flushed within the prescribed window, or containing entries without corresponding HTLC references, are findings of category EVIDENCE-INCOMPLETE.
- **WitnessCommittee quorum failure.** Committee validating bridge swap evidence. Evidence packages signed below the quorum threshold are invalid and constitute findings of category WITNESS-BREACH.
- **ProofRevocation misuse.** Revocation of a previously anchored claim proof. Revocations issued without supporting Board resolution, or revocations lacking re-anchoring of the revocation record itself, constitute findings of category GOVERNANCE-BREACH.

### 3.4 Regulatory posture

The track is anchored to five sovereign regulatory standards. The Sovereign Auditor must certify compliance against each anchor as part of every periodic audit cycle. The absence of a compliance certification for any anchor constitutes a qualified or adverse finding depending on materiality.

1. **ISO 20022 — asset-tokenisation messaging.** All structured message envelopes within the bridge corridor must conform to ISO 20022 schema. The auditor verifies that `SwapProposal` and `BridgeIncidentDossier` records carry ISO 20022-compliant message identifiers and that field population meets the asset-tokenisation message standard. Non-conforming fields must be logged in the finding record.
2. **FATF Recommendation 16 — Travel Rule (VASP-to-VASP).** All cross-border swap operations meeting the VASP threshold must carry originator and beneficiary identity data attached to the `SwapProposal`. The auditor verifies that no qualifying swap occurred without Travel Rule data attached and anchored. Missing Travel Rule data is a finding of category REGULATORY-GAP.
3. **MiCAR — CASP requirements for crypto-asset services.** The bridge corridor is a crypto-asset service within the meaning of MiCAR. The auditor verifies that the CASP compliance posture — client-asset segregation, reserve adequacy, and incident reporting — is maintained and evidenced in each audit cycle.
4. **MAS PS-N02 — Digital Payment Token and DPT-gateway rules.** For corridors involving Singapore-regulated counterparties, the auditor verifies that Digital Payment Token gateway rules are observed, including operational resilience and AML screening of corridor participants.
5. **UK JMLSG — guidance on cryptoasset onboarding.** For corridors involving UK-regulated counterparties, the auditor verifies that cryptoasset onboarding guidance has been applied during `CorridorWhitelist` additions, with appropriate screening records retained for seven years.

## 4. Module Deep-Dives

### 4.1 KoreBridge — Auditor Perspective

KoreBridge is the primary execution surface for HTLC construction, swap lifecycle management, and ReentrancyGuard enforcement. From the Sovereign Auditor's perspective, KoreBridge is the module that produces the densest volume of raw operational events; the auditor's task is to verify that those events are correctly anchored, correctly signed, and correctly classified before they are incorporated into the `BridgeAuditBundle`.

**What the Sovereign Auditor inspects in KoreBridge.**

1. The HTLC record for every swap within the audit period: hash preimage, lock-hash, originator, beneficiary, expiry, and KoreChain anchor reference.
2. The `SwapState` progression log: every transition from `PENDING` through `TIMELOCKED` to `COMPLETED` or `REFUNDED` must be present as a KoreChain-anchored event.
3. The `ReentrancyGuard` event log: any invocation of the guard, with associated HTLC handle and timestamp, must be present and anchored.
4. The `PartialFillBuffer` flush log: all buffer entries must have a flush timestamp within the prescribed window; any overdue entries require a finding.
5. The `BridgeAttestation` record: attestations must be LICK-signed at or above HMAC-SHA256 floor; attestations below the floor or with broken signing chain are immediate findings.

**Evidence completeness criteria for KoreBridge.**

| Evidence item | Minimum requirement | Red flag |
|---|---|---|
| HTLC record | Present for every swap; anchor within 15-minute cadence | Missing anchor or preimage |
| SwapState log | All four states evidenced per swap | Gap in state sequence |
| ReentrancyGuard log | Present for every guard invocation | Guard invoked without anchor |
| PartialFillBuffer flush | Flush within prescribed window | Overdue buffer entry |
| BridgeAttestation | LICK-signed at or above HMAC-SHA256 | Signature below floor |
| ClaimProofWindow record | Window open/close anchored | Window shortened without Board record |

**Red flags unique to KoreBridge.**

- A swap record in state `COMPLETED` with no anchored claim proof is a finding of EVIDENCE-GAP-CRITICAL.
- A `ReentrancyGuard` invocation without a corresponding HTLC handle is a finding of EXPLOIT-EVIDENCE.
- A `ClaimProofWindow` closure timestamp that precedes the HTLC expiry by more than the permitted tolerance indicates window manipulation and is a finding of GOVERNANCE-BREACH.
- Any HTLC record carrying a hash that does not correspond to the declared preimage, as verified by SHA-256, is a finding of INTEGRITY-FAILURE.

### 4.2 KoreVault — Auditor Perspective

KoreVault is the custody and key-management surface for the bridge corridor. It holds the `BridgeCustodyKey` threshold-signing apparatus and manages `SwapProposal` origination and `SovereignIntervention` invocation. From the Sovereign Auditor's perspective, KoreVault is the highest-risk module in the corridor: a custody breach here cannot be remediated by operational means alone.

**What the Sovereign Auditor inspects in KoreVault.**

1. The `BridgeCustodyKey` signing log: every custody operation must present a 3-of-5 threshold quorum proof with named signers, timestamps, and KoreChain anchors.
2. The `SwapProposal` origination log: every proposal must carry originator identity, both-leg specification, expiry, and a valid LICK signature from a credentialled originator.
3. The `SovereignIntervention` invocation log: every invocation must carry the quorum proof, the stuck-swap reference, and the intervention outcome, all KoreChain-anchored.
4. The `FeeRouter` distribution log: all fee splits must reconcile to the declared Kore Nation, corridor, and operator allocations; discrepancies are findings of category FINANCIAL-DRIFT.
5. The signer-identity verification records for the 3-of-5 quorum: the auditor verifies that no revoked or suspended signer was included in any threshold operation.

**Evidence completeness criteria for KoreVault.**

| Evidence item | Minimum requirement | Red flag |
|---|---|---|
| BridgeCustodyKey quorum proof | 3-of-5 named signers; anchor present | Fewer than three signers; absent anchor |
| SwapProposal origination record | Identity, legs, expiry, LICK signature | Missing leg or unsigned |
| SovereignIntervention record | Quorum proof + outcome anchor | Invoked without quorum |
| FeeRouter reconciliation | Splits sum to 100%; anchored | Discrepancy in allocation |
| Signer identity verification | Active status at time of signing | Revoked signer in quorum |

**Red flags unique to KoreVault.**

- A custody operation with fewer than three signers in the quorum proof is a finding of CUSTODY-BREACH regardless of whether the operation completed.
- A `SwapProposal` record with an expiry set to a date prior to its origination timestamp is a fabricated record and is a finding of INTEGRITY-FAILURE.
- A `SovereignIntervention` record that does not carry a cross-reference to the stuck-swap HTLC handle is incomplete and constitutes a finding of EVIDENCE-INCOMPLETE.
- A `FeeRouter` distribution where the sum of splits does not equal 100% within acceptable rounding is a finding of FINANCIAL-DRIFT.
- Any invocation of `SovereignIntervention` where the invoking identity is not present in the active quorum roster is a finding of GOVERNANCE-BREACH.

### 4.3 KoreChain — Auditor Perspective

KoreChain is the immutable anchoring layer for the bridge corridor. It receives anchor writes from all operational modules at the prescribed cadence and retains them for the seven-year sovereign retention window. From the Sovereign Auditor's perspective, KoreChain is the ground truth: if an event is not anchored on KoreChain, it does not exist in the sovereign record, regardless of what operational logs assert.

The KoreChain anchoring cadence is every 15 minutes. The write SLO is 90 seconds per individual record; the batch compaction SLO is 300 seconds. Anchor gaps greater than 15 minutes that cannot be explained by an authorised maintenance window are audit findings of category ANCHOR-GAP.

**What the Sovereign Auditor inspects in KoreChain.**

1. The anchor timeline for the audit period: a continuous sequence of anchor blocks with no unexplained gaps exceeding 15 minutes.
2. The `BridgeInventory` anchor series: inventory anchor values must be consistent with the live SwapTelemetry readings at the time of anchoring, within the declared drift tolerance.
3. The `WitnessCommittee` endorsement anchors: evidence packages requiring witness endorsement must carry anchored co-signature records from a qualifying quorum of the committee.
4. The LICK signing chain: every anchored record must carry a LICK signature verifiable against the published LICK key family for the corridor; the chain must be unbroken from origination to archival.
5. The retention audit: records at or near the seven-year retention boundary must still be accessible and verifiable; premature deletion is a finding of RETENTION-BREACH.

**KoreChain SLO reference table.**

| SLO | Target | Hard breach threshold |
|---|---|---|
| Individual anchor write | 90 seconds | 120 seconds |
| Batch compaction | 300 seconds | 600 seconds |
| Anchor cadence | 15 minutes | 20 minutes (unexplained) |
| Retention | 7 years | Any premature deletion |
| LICK signing | HMAC-SHA256 floor | Any anchor below floor |

**Evidence completeness criteria for KoreChain.**

| Evidence item | Minimum requirement | Red flag |
|---|---|---|
| Anchor timeline | Continuous; no gap beyond 20 minutes | Unexplained gap |
| BridgeInventory series | Consistent with telemetry at anchor time | Drift beyond tolerance |
| WitnessCommittee co-signatures | Qualifying quorum anchored | Below quorum threshold |
| LICK signing chain | Unbroken from origination | Break in chain |
| Retention records | Accessible at 7-year boundary | Premature deletion |

**Red flags unique to KoreChain.**

- An anchor timeline with a gap exceeding 20 minutes that is not explained by an authorised maintenance window is a finding of ANCHOR-GAP.
- A `BridgeInventory` anchor series where successive anchor values show a drift exceeding the declared tolerance without a corresponding `SwapState` transition explanation is a finding of DRIFT-ALERT.
- A `WitnessCommittee` co-signature record that carries fewer signatures than the declared quorum threshold is a finding of WITNESS-BREACH.
- Any anchor record that cannot be verified against the published LICK key family for the corridor is a finding of INTEGRITY-FAILURE.
- An anchor record that has been deleted or truncated within the seven-year retention window is a finding of RETENTION-BREACH.

### 4.4 PostgreSQL Fabric.Data — Auditor Perspective

The PostgreSQL Fabric layer holds the operational database for the bridge corridor: swap records, proposal records, fee distribution ledgers, inventory snapshots, and telemetry aggregates. From the Sovereign Auditor's perspective, the Fabric layer is the secondary record source — it is auditable only in conjunction with the KoreChain anchor series. A Fabric record without a corresponding KoreChain anchor is operationally useful but not sovereign-verified.

**What the Sovereign Auditor inspects in Fabric.Data.**

1. The swap record table: every swap record must carry a KoreChain anchor reference; records without references are findings of category EVIDENCE-GAP.
2. The proposal record table: every proposal must carry originator identity, leg details, expiry, and LICK signature hash; incomplete records are findings of EVIDENCE-INCOMPLETE.
3. The fee distribution ledger: all fee-split rows must sum to 100%; mismatches against KoreChain-anchored FeeRouter records are findings of FINANCIAL-DRIFT.
4. The inventory snapshot table: snapshots must be timestamped, anchored, and reconcilable against the KoreChain BridgeInventory series.
5. The telemetry aggregate table: aggregates must be consistent with raw SwapTelemetry events; inconsistency is a finding of DRIFT-ALERT.

**Evidence completeness criteria for Fabric.Data.**

| Evidence item | Minimum requirement | Red flag |
|---|---|---|
| Swap record | KoreChain anchor reference present | Missing anchor reference |
| Proposal record | Complete leg and identity data | Incomplete leg or identity |
| Fee distribution | Splits sum 100%; matches KoreChain | Mismatch against KoreChain |
| Inventory snapshot | Anchored and reconcilable | Inconsistency with KoreChain |
| Telemetry aggregate | Consistent with raw events | Inconsistency with raw stream |

**Red flags unique to Fabric.Data.**

- A swap record row in state `COMPLETED` in the Fabric layer but in state `TIMELOCKED` on KoreChain is a finding of INTEGRITY-FAILURE; the KoreChain record is authoritative.
- A proposal record row with a truncated or null originator field is a finding of EVIDENCE-INCOMPLETE, with a potential secondary finding of PROCESS-BREACH if the proposal was actioned.
- Fee distribution rows summing to more or less than 100% are findings of FINANCIAL-DRIFT; the auditor must quantify the discrepancy in absolute and percentage terms before forming an opinion.
- Inventory snapshot rows that diverge from the KoreChain anchor series by more than the declared tolerance at the same timestamp are findings of DRIFT-ALERT.

## 5. Audit Methodology

### 5.1 BridgeAuditBundle envelope

The `BridgeAuditBundle` is the primary evidence package produced for each audit cycle. It is constructed by the operational modules — KoreBridge, KoreVault, KoreChain, Fabric.Data — and assembled by the module's designated evidence custodian. The Sovereign Auditor receives the bundle from the Academy Registrar and does not modify it; any modification of a received bundle constitutes a Bond infraction.

The bundle must contain the following mandatory sections:

| Section | Content | Anchor required |
|---|---|---|
| Cover sheet | Audit period, module versions, custodian identity | N/A |
| HTLC register | All HTLC records within the period | Yes — KoreChain anchor reference per record |
| SwapState log | State transitions for all swaps | Yes — per transition |
| BridgeCustodyKey quorum proofs | All threshold operations | Yes — per operation |
| SovereignIntervention records | All intervention invocations | Yes — per invocation |
| WitnessCommittee co-signatures | All committee endorsements | Yes — per endorsement |
| FeeRouter reconciliation | Fee split distribution | Yes — per distribution |
| BridgeInventory snapshots | Period-opening and period-closing snapshots | Yes — per snapshot |
| Regulatory compliance attestations | One attestation per regulatory anchor | Signed by compliance officer |
| Deficiency register | Known deficiencies at bundle submission | N/A |

A bundle missing any mandatory section cannot receive an unqualified opinion. The absence of a mandatory section is a finding of EVIDENCE-GAP-CRITICAL if material; EVIDENCE-GAP-MINOR if not.

### 5.2 Chain-of-custody requirements

The chain-of-custody for every piece of evidence in the `BridgeAuditBundle` must be traceable from origination to receipt by the Sovereign Auditor. The custody chain is broken by any of the following:

1. A LICK signature that cannot be verified against the published key family.
2. A KoreChain anchor reference that resolves to a record with a different hash than the bundle record.
3. A record that arrives at the Registrar after the bundle submission deadline without a signed late-delivery justification.
4. A record that has been modified after its KoreChain anchoring, as evidenced by hash mismatch.
5. An evidence package where the bundle custodian's identity cannot be confirmed against the active faculty or operations roster.

When the auditor identifies a custody break, the finding is classified as CUSTODY-BREACH if it relates to a `BridgeCustodyKey` operation, or EVIDENCE-GAP-CRITICAL for all other records.

### 5.3 WitnessCommittee verification procedure

The `WitnessCommittee` is a defined group of sovereign witnesses whose co-signatures are required on designated evidence packages. The auditor's verification procedure for committee endorsements is as follows:

1. Obtain the active `WitnessCommittee` roster from the KoreChain committee anchor for the audit period.
2. For each evidence package requiring witness endorsement, count the number of committee members whose signatures are present and verifiable.
3. Compare the count against the declared quorum threshold for the package type.
4. Record a finding of WITNESS-BREACH for every package where the count falls below the threshold.
5. Verify that each co-signature is LICK-signed at or above the HMAC-SHA256 floor.
6. Verify that each co-signature is anchored on KoreChain within the prescribed cadence.
7. Document the verification result in the Board finding report for the audit cycle.

A package with a quorum of zero — no committee signatures — is a finding of WITNESS-BREACH-CRITICAL; a package with fewer than the threshold but more than zero is WITNESS-BREACH-PARTIAL. Both categories require remediation before the evidence package is accepted into the sovereign record.

### 5.4 Board reporting format

The Sovereign Auditor's findings are reported to the Board of Examiners in the Board Audit Report format. The report must contain the following sections in order:

1. **Executive summary.** One paragraph stating the audit period, the modules in scope, the opinion class (unqualified, qualified, adverse, or disclaimer), and the count of findings by severity.
2. **Scope and methodology.** Statement of which modules were audited, which regulatory anchors were assessed, and the audit methodology applied.
3. **Regulatory compliance certifications.** One section per regulatory anchor: ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG. Each section states whether the anchor was satisfied, partially satisfied, or not satisfied, with supporting evidence references.
4. **Findings register.** Numbered list of all findings, each carrying: finding ID, category, module, description, evidence reference, severity, and recommended remediation action.
5. **Opinion.** The formal audit opinion, stated in sovereign institutional language, signed by the Sovereign Auditor and countersigned by the Board-nominated co-signatory.
6. **Escalation record.** If any Bond Court escalation was made, the escalation reference is recorded here.
7. **Appendices.** Supporting evidence extracts, hash verification records, and any dissenting notes.

### 5.5 Audit-opinion formation

The Sovereign Auditor forms one of four opinions at the conclusion of each audit cycle:

| Opinion class | Condition | Board action |
|---|---|---|
| Unqualified | No material findings; all regulatory anchors satisfied | Board accepts and archives |
| Qualified | Material findings present but corridor operational; partial regulatory compliance | Board requires remediation plan within 30 days |
| Adverse | Multiple material findings; regulatory anchor not satisfied; corridor poses sovereign risk | Board considers suspension; Bond Court may be convened |
| Disclaimer | Auditor was unable to obtain sufficient evidence to form an opinion | Board treats as adverse pending re-audit |

The opinion is not formed until the findings register is complete and all evidence cross-checks have been performed. An opinion formed before the evidence review is complete is a procedural breach.

## 6. Regulatory Certification Obligations Per Anchor

The following table defines the Sovereign Auditor's certification obligations for each of the five regulatory anchors. Certification obligations are discharged on every audit cycle regardless of whether findings are present.

| Regulatory anchor | Certification obligation | Evidence required | Failure class |
|---|---|---|---|
| ISO 20022 | Certify all SwapProposal and BridgeIncidentDossier messages conform to schema | Schema validation report, field-population evidence | REGULATORY-GAP |
| FATF Rec 16 | Certify no qualifying cross-border swap occurred without Travel Rule data | Travel Rule attachment log, threshold-check records | REGULATORY-GAP |
| MiCAR | Certify CASP posture: asset segregation, reserve adequacy, incident reporting | Reserve report, segregation attestation, incident log | REGULATORY-GAP |
| MAS PS-N02 | Certify DPT gateway rules observed for Singapore-regulated corridors | AML screening log, resilience test record | REGULATORY-GAP |
| UK JMLSG | Certify cryptoasset onboarding guidance applied to CorridorWhitelist additions | Onboarding screening records, 7-year retention confirmation | REGULATORY-GAP |

## 7. Sovereign Auditor Role Obligations

| Obligation | Trigger | Timeframe | Escalation if unmet |
|---|---|---|---|
| Periodic audit cycle | Every 90 days | Complete within 30 days of cycle open | Board notified; qualified opinion default |
| Event-triggered audit | SovereignIntervention invoked | Complete within 10 days | Board convened immediately |
| BridgeAuditBundle review | Bundle received from Registrar | Begin within 5 business days | Disclaimer opinion issued |
| Bond Court escalation | Adverse finding identified | Escalate within 48 hours of finding | Board treats auditor as in breach |
| Board Audit Report submission | After opinion formation | Within 72 hours of opinion | Opinion invalidated |
| Regulatory certification | Per anchor, per cycle | Within audit cycle window | Finding of REGULATORY-GAP per anchor |
| WitnessCommittee verification | Per bundle | Before opinion formation | Opinion withheld |
| ProofRevocation review | On receipt of revocation record | Within 24 hours | Finding of GOVERNANCE-BREACH |
| Seven-year retention verification | At cycle close | Before report submission | Finding of RETENTION-BREACH |
| Bond of Honour re-affirmation | Annual | Before credential renewal | Credential suspended |

## 8. Audit-Finding Severity Matrix

Findings are classified by severity. The severity determines the mandatory Board escalation path and the remediation timeframe.

| Severity | Code | Definition | Remediation window | Board action |
|---|---|---|---|---|
| Critical | SEV-1 | Material evidence gap or custody breach; immediate corridor risk | 48 hours | Immediate Board notification; adverse opinion default |
| High | SEV-2 | Significant process breach or regulatory gap; material impact | 10 days | Board notified; qualified opinion |
| Medium | SEV-3 | Evidence incompleteness; non-material regulatory gap | 30 days | Board informed in next cycle report |
| Low | SEV-4 | Minor procedural deficiency; no immediate impact | 60 days | Noted in findings register |
| Informational | SEV-5 | Observation only; no sovereign risk identified | 90 days | Noted in appendix |

**Finding-category to severity mapping.**

| Finding category | Default severity | Override conditions |
|---|---|---|
| EVIDENCE-GAP-CRITICAL | SEV-1 | None — always SEV-1 |
| CUSTODY-BREACH | SEV-1 | None — always SEV-1 |
| EXPLOIT-EVIDENCE | SEV-1 | None — always SEV-1 |
| INTEGRITY-FAILURE | SEV-1 | None — always SEV-1 |
| ANCHOR-GAP | SEV-2 | SEV-1 if gap exceeds 60 minutes |
| GOVERNANCE-BREACH | SEV-2 | SEV-1 if quorum is zero |
| WITNESS-BREACH | SEV-2 | SEV-1 if WITNESS-BREACH-CRITICAL |
| PROCESS-BREACH | SEV-2 | SEV-3 if administrative only |
| RETENTION-BREACH | SEV-2 | SEV-1 if records destroyed |
| REGULATORY-GAP | SEV-2 | SEV-1 if regulator has opened inquiry |
| FINANCIAL-DRIFT | SEV-2 | SEV-1 if drift exceeds 1% of corridor volume |
| DRIFT-ALERT | SEV-3 | SEV-2 if drift persists across two cycles |
| EVIDENCE-GAP-MINOR | SEV-4 | Upgrade to SEV-3 if cumulative |
| EVIDENCE-INCOMPLETE | SEV-3 | SEV-2 if material to opinion |

## 9. LICK Cryptographic Standards

The Ledger Integrity and Custody Key (LICK) framework defines the minimum and maximum cryptographic standards for all signed evidence in the bridge corridor.

| Level | Algorithm | Key length | Permitted use |
|---|---|---|---|
| Floor | HMAC-SHA256 | 256-bit | All operational signatures; minimum acceptable |
| Standard | ECDSA P-256 | 256-bit | Bridge attestations and WitnessCommittee |
| Enhanced | ECDSA P-384 | 384-bit | BridgeCustodyKey threshold operations |
| Ceiling | RSA-4096 HSM | 4096-bit | Sovereign Auditor opinion signature; highest assurance |

A signature below the LICK floor (HMAC-SHA256) is not sovereign-valid and constitutes a finding of INTEGRITY-FAILURE. A claim that a higher-level key was used must be verified against the key's hardware attestation certificate from the HSM manufacturer.

## 10. ProofRevocation Legitimacy Assessment

`ProofRevocation` is the mechanism by which a previously anchored claim proof is declared invalid. It is a rare and high-impact operation. The Sovereign Auditor's assessment of a `ProofRevocation` record follows this doctrine:

1. A revocation is legitimate only if it is accompanied by a Board resolution reference authorising the revocation.
2. The revocation record itself must be KoreChain-anchored within the standard 15-minute cadence.
3. The revocation must carry LICK signatures from both the originating module and the Sovereign Auditor's own key — a revocation without the auditor's counter-signature is a finding of GOVERNANCE-BREACH.
4. The effect of the revocation on downstream settlement records must be traced: any completed swap that depended on the revoked proof must be flagged for re-review.
5. A revocation that is anchored but does not carry a Board resolution reference, or where the resolution reference does not resolve to an actual Board record, is a finding of INTEGRITY-FAILURE.

## 11. SovereignIntervention Trigger Criteria

`SovereignIntervention` is invoked when a swap is stuck — unable to progress through the normal lifecycle — and operational remediation has failed. The Sovereign Auditor assesses whether each invocation met the legitimate trigger criteria:

| Criterion | Requirement | Audit check |
|---|---|---|
| Swap state | Swap must be in `TIMELOCKED` state beyond ClaimProofWindow | Verify SwapState log shows TIMELOCKED with elapsed window |
| Operational remediation | Normal remediation path must have been attempted | Evidence of failed operational remediation in dossier |
| Quorum | 3-of-5 BridgeCustodyKey quorum must be assembled | Quorum proof with named signers present |
| Board notification | Board must have been notified before invocation | Board notification record present and anchored |
| Anchor | Intervention record must be KoreChain-anchored | Anchor reference present and verifiable |
| Outcome | Intervention outcome (rescue or abort) must be recorded | Outcome record present and anchored |

An invocation that satisfies all criteria is a legitimate `SovereignIntervention`. An invocation that fails any criterion is a finding: the severity depends on which criterion failed (GOVERNANCE-BREACH for quorum or Board notification; EVIDENCE-INCOMPLETE for anchor or outcome; CUSTODY-BREACH for compromised signer identity).

## 12. Bond of Honour and Auditor Independence

The Sovereign Auditor operates under the Bond of Honour at all times. The Bond is continuous and absolute; it does not suspend during difficult findings, under pressure from operational teams, or when the Board of Examiners is the subject of the audit.

The following acts constitute Bond infractions at the Sovereign Auditor tier:

1. Forming an opinion before the evidence review is complete.
2. Omitting a finding from the findings register because of operational, political, or personal considerations.
3. Accepting a modified `BridgeAuditBundle` after the submission deadline without escalating the modification as a custody breach.
4. Countersigning a `ProofRevocation` without independent verification of the Board resolution.
5. Escalating to the Bond Court on the basis of a finding that has not been independently verified.
6. Failing to escalate an adverse finding to the Bond Court within 48 hours of its identification.

Bond infractions at the Sovereign Auditor tier are escalated to the Board of Examiners and may result in credential suspension, referral to the Kore Nation Disciplinary Panel, and revocation of the Bond of Honour. There is no appeal against a credential suspension arising from a Bond infraction.

## 13. Examination Readiness

The candidate is considered ready for examination when they can, without reference to notes:

1. Recite the seven sovereign pillars and map any track concept to its governing pillar.
2. State the `SwapState` enum values and their transition logic.
3. State the `APO` state values and the `TransactionState FROZEN=12` constant.
4. State the LICK floor and ceiling algorithms.
5. Describe the mandatory sections of the `BridgeAuditBundle` and the red-flag conditions for each module.
6. Describe the chain-of-custody requirements and the conditions that break the custody chain.
7. Form an audit opinion for a given scenario and defend it against panel challenge.
8. Apply the audit-finding severity matrix to a set of findings.
9. State the `SovereignIntervention` trigger criteria and assess a given invocation record.
10. Describe the `ProofRevocation` legitimacy criteria and the auditor's counter-signature obligation.
11. Map all five regulatory anchors to their certification obligations and evidence requirements.
12. State the Bond Court escalation threshold and the 48-hour escalation window.

## 14. Worked Exemplar — The Quarterly Audit Cycle

This section demonstrates a complete quarterly audit cycle for the Bridge & Atomic Swap corridor. All data is synthetic; all concepts are production-faithful. The candidate who can replicate this analysis without reference to notes, citing subsystems, enums, and regulatory anchors precisely, is operating at distinction level.

### 14.1 Bundle receipt and initial review

The audit period is calendar quarter Q4, opening 1 October and closing 31 December. The `BridgeAuditBundle` is received by the Academy Registrar on 8 January and transferred to the Sovereign Auditor on 9 January. The Sovereign Auditor acknowledges receipt on 9 January; the review period opens. The review must be completed and the Board Audit Report submitted within 30 days (by 8 February).

The cover sheet records the following metadata:

| Field | Value |
|---|---|
| Audit period | Q4, 1 October – 31 December |
| KoreBridge version | v4.7.2 |
| KoreVault version | v3.2.1 |
| KoreChain version | v6.1.0 |
| Fabric.Data version | v2.8.4 |
| Bundle custodian | `persona:kn:prod:bridge-atomic-swap:custodian-001` |
| Bundle hash | `sha256:7a3fc2d1e8b94f0a6c5d3e2f1a0b9c8d7e6f5a4b` |
| Submission timestamp | 2025-01-08T09:41:22Z |

The Sovereign Auditor's first act is to verify the bundle hash against the independently generated hash of the received file. A mismatch at this stage constitutes an immediate CUSTODY-BREACH finding and the audit cannot proceed until the bundle custodian provides an explanation. In this exemplar, the bundle hash verifies. The Sovereign Auditor proceeds to the mandatory-section completeness check.

**Mandatory-section completeness check.**

| Section | Present | Anchor required | Anchor present |
|---|---|---|---|
| Cover sheet | Yes | No | N/A |
| HTLC register | Yes | Yes | Yes |
| SwapState log | Yes | Yes | Yes |
| BridgeCustodyKey quorum proofs | Yes | Yes | Yes |
| SovereignIntervention records | Yes | Yes | Yes (none in period) |
| WitnessCommittee co-signatures | Yes | Yes | Yes |
| FeeRouter reconciliation | Yes | Yes | Yes |
| BridgeInventory snapshots | Yes | Yes | Yes |
| Regulatory compliance attestations | Yes | Signed by compliance officer | Yes |
| Deficiency register | Yes | No | N/A (zero deficiencies declared) |

All mandatory sections are present. The declared deficiency register shows zero deficiencies. The Sovereign Auditor notes this and proceeds to independent verification — the auditor does not rely on the custodian's deficiency declaration; the auditor's own review is the sovereign standard.

### 14.2 HTLC register analysis

The HTLC register for Q4 contains 847 records. The Sovereign Auditor applies a systematic inspection protocol.

**Step 1 — Anchor completeness.** Every record must carry a non-null `anchor_tx_id` and `anchor_pending=false`. An automated extraction shows 846 records compliant and one record with `anchor_tx_id=null` and `anchor_pending=true`. The non-compliant record is isolated:

```json
{
  "htlc_id": "b3c8d5e1-f30c-52e5-b827-557766551212",
  "corridor_ref": "corridor:production:bridge-atomic-swap-prod",
  "swap_ref": "swap:prod:20241022:0118",
  "lock_hash": "sha256:1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d",
  "preimage_ref": null,
  "originator": "persona:kn:prod:bridge-atomic-swap:operator-003",
  "beneficiary": "persona:kn:prod:bridge-atomic-swap:counterparty-021",
  "expiry": "2024-10-22T16:00:00Z",
  "claim_window_open": "2024-10-22T12:00:00Z",
  "claim_window_close": "2024-10-22T16:00:00Z",
  "state_code": 1,
  "anchor_tx_id": null,
  "anchor_pending": true,
  "recorded_at": "2024-10-22T12:12:01.888Z"
}
```

The record was accepted (`state_code=1`, ACCEPTED) but `anchor_tx_id=null` and `anchor_pending=true`. Additionally, `preimage_ref` is `null` — the SHA-256 preimage used to claim the hash lock is not recorded. The `recorded_at` timestamp is `2024-10-22T12:12:01Z`; the audit is conducted in January 2025, over 90 days later. An anchor pending for 90 days is not a compaction delay; it is evidence that the anchor write failed and was never recovered. The SwapState log separately records this swap as `COMPLETED (2)` — but a `COMPLETED` swap with no anchor and no preimage reference cannot be independently verified.

**Finding F-001:**
- Category: EVIDENCE-GAP-CRITICAL
- Module: KoreBridge
- Description: `htlc_id: b3c8d5e1...` — `state_code=1` (ACCEPTED) with `preimage_ref=null` and `anchor_pending=true` after 90 days. The SwapState log claims `COMPLETED (2)` but the claim proof cannot be independently verified; KoreChain holds no anchor for this swap.
- Evidence reference: HTLC register record `b3c8d5e1-f30c-52e5-b827-557766551212`
- Severity: SEV-1 — EVIDENCE-GAP-CRITICAL is always SEV-1; no override applies
- Recommended remediation: (a) Retrieve preimage from KoreVault key management log within 48 hours; (b) re-anchor a supplementary record within 48 hours; (c) suspend the affected swap from corridor-settled status pending re-verification; (d) Board notification required immediately.

**Step 2 — State sequence verification.** For each swap recorded as `COMPLETED (2)` in the SwapState log, the sequence `PENDING (0)` → `TIMELOCKED (1)` → `COMPLETED (2)` must be present and KoreChain-anchored. One additional anomaly is found: `swap:prod:20241115:0203` shows `COMPLETED (2)` in the SwapState log but no `TIMELOCKED (1)` transition is anchored.

**Finding F-002:**
- Category: PROCESS-BREACH
- Module: KoreBridge
- Description: `swap:prod:20241115:0203` — SwapState log records `COMPLETED (2)` with no anchored `TIMELOCKED (1)` transition. The swap appears to have moved from `PENDING (0)` directly to `COMPLETED (2)` in the sovereign record, which is not a valid state sequence.
- Evidence reference: SwapState log, `swap:prod:20241115:0203`
- Severity: SEV-2 — PROCESS-BREACH default; the gap is administrative, not evidence destruction
- Recommended remediation: (a) Retrieve the TIMELOCKED event from KoreBridge event log within 10 days; (b) anchor the missing transition record; (c) if unretrievable, escalate to EVIDENCE-GAP-CRITICAL.

### 14.3 BridgeCustodyKey quorum register analysis

The quorum register for Q4 records 23 threshold operations. The Sovereign Auditor verifies three criteria for each: at least 3 of 5 named signer identities present; all signers at `ACTIVE` status at time of signing; anchor present within the 15-minute cadence.

Reviewing all 23 records, one is non-compliant:

```json
{
  "custody_op_id": "cop:prod:20241118:0007",
  "corridor_ref": "corridor:production:bridge-atomic-swap-prod",
  "operation_type": "SOVEREIGN_INTERVENTION_EXECUTE",
  "signers": [
    {"id": "signer:prod:bas:002", "status": "ACTIVE", "signed_at": "2024-11-18T21:33:00Z"},
    {"id": "signer:prod:bas:005", "status": "SUSPENDED", "signed_at": "2024-11-18T21:33:45Z"}
  ],
  "threshold": "3-of-5",
  "anchor_tx_id": "anchor:korechain:blk:2024-11-18T21:40:11Z:0x0f88",
  "anchor_pending": false
}
```

Two signers are presented; one (`signer:prod:bas:005`) was `SUSPENDED` at the time of signing. A suspended signer's signature is not sovereign-valid; the effective active-signer count is one. The operation type is `SOVEREIGN_INTERVENTION_EXECUTE` — the highest-risk custody operation on the corridor. The anchor is present, but anchoring a quorum-deficient record does not make the record sovereign.

**Finding F-003:**
- Category: CUSTODY-BREACH
- Module: KoreVault
- Description: `custody_op_id: cop:prod:20241118:0007` — SOVEREIGN_INTERVENTION_EXECUTE with effective quorum of one active signer. `signer:prod:bas:005` held `SUSPENDED` status at the time of signing; that signature is not sovereign-valid. The 3-of-5 threshold is not met.
- Evidence reference: Quorum register `cop:prod:20241118:0007`; signer status log confirming `SUSPENDED` at 21:33 UTC on 18 November 2024
- Severity: SEV-1 — CUSTODY-BREACH is always SEV-1; no override applies
- Recommended remediation: (a) Declare the intervention record invalid within 48 hours; (b) re-execute with a compliant 3-of-5 active-signer quorum; (c) obtain a Board resolution confirming the intervention outcome and the suspended signer status; (d) if re-execution is not possible, suspend the corridor pending Board adjudication.

### 14.4 WitnessCommittee endorsement analysis

The WitnessCommittee for Q4 has a declared quorum threshold of 3 of 5. The Sovereign Auditor reviews all 14 endorsements in the period. One is below quorum:

```json
{
  "endorsement_id": "we:prod:20241202:0022",
  "package_ref": "bridge_incident_dossier:prod:20241202:0004",
  "committee_members": [
    {"id": "witness:prod:bas:002", "signed_at": "2024-12-02T11:04:10Z", "lick_level": "ECDSA_P256"},
    {"id": "witness:prod:bas:004", "signed_at": "2024-12-02T11:07:33Z", "lick_level": "ECDSA_P256"}
  ],
  "quorum_threshold": 3,
  "anchor_tx_id": "anchor:korechain:blk:2024-12-02T11:15:00Z:0x1a0c",
  "anchor_pending": false
}
```

Two signatures against a threshold of three. The LICK levels (`ECDSA_P256`) are compliant — above the HMAC-SHA256 floor. The anchor is present. The deficiency is quorum count only.

**Finding F-004:**
- Category: WITNESS-BREACH-PARTIAL
- Module: KoreChain
- Description: `endorsement_id: we:prod:20241202:0022` — two committee signatures against a declared threshold of three for `bridge_incident_dossier:prod:20241202:0004`. LICK levels are compliant; quorum count is the sole deficiency.
- Evidence reference: WitnessCommittee endorsement register, `we:prod:20241202:0022`
- Severity: SEV-2 — WITNESS-BREACH-PARTIAL; WITNESS-BREACH-CRITICAL (SEV-1 override) does not apply because quorum is non-zero
- Recommended remediation: Obtain the missing third committee signature within 10 days; re-anchor the endorsement record; notify the Board.

### 14.5 Regulatory anchor assessment

**ISO 20022.** Schema validation report is present. Spot-check of five `SwapProposal` messages confirms ISO 20022-compliant message identifiers and fully populated asset-tokenisation fields. Attestation sustained.

**FATF Recommendation 16.** Travel Rule attachment log records 312 qualifying cross-border swaps in Q4. Cross-referenced against the HTLC register: 311 of 312 carry Travel Rule data. One record (`swap:prod:20241210:0189`) is missing originator identity data.

**Finding F-005:**
- Category: REGULATORY-GAP
- Module: KoreVault
- Description: `swap:prod:20241210:0189` — qualifying cross-border swap without Travel Rule originator identity data attached to the `SwapProposal`. FATF Recommendation 16 Travel Rule obligation is unmet for this record.
- Evidence reference: Travel Rule attachment log, `swap:prod:20241210:0189`
- Severity: SEV-2 — REGULATORY-GAP default; no regulator inquiry opened; override to SEV-1 does not apply
- Recommended remediation: Retrieve and attach originator identity data from the KYC records within 10 days; conduct an AML gap assessment for the affected swap.

**MiCAR.** Reserve report and segregation attestation present and materially complete. Two incidents in Q4, both reported to the competent authority under MiCAR Article 31 within the required 24-hour window. Attestation sustained.

**MAS PS-N02.** No Singapore-regulated corridor activity in Q4. Attestation recorded as inapplicable for the period. This is not a finding; the Sovereign Auditor notes a qualified inapplicability in the audit report.

**UK JMLSG.** Four corridor additions in Q4; all four carry onboarding screening records with seven-year retention confirmed. Attestation sustained.

### 14.6 Opinion formation

The Q4 findings register contains five findings at the time of opinion formation:

| Finding ID | Category | Severity | Module | Status |
|---|---|---|---|---|
| F-001 | EVIDENCE-GAP-CRITICAL | SEV-1 | KoreBridge | Open |
| F-002 | PROCESS-BREACH | SEV-2 | KoreBridge | Open |
| F-003 | CUSTODY-BREACH | SEV-1 | KoreVault | Open |
| F-004 | WITNESS-BREACH-PARTIAL | SEV-2 | KoreChain | Open |
| F-005 | REGULATORY-GAP | SEV-2 | KoreVault | Open |

Two SEV-1 findings (F-001; F-003) are present and unresolved. Three SEV-2 findings are present. The corridor remained operational throughout Q4. Applying the opinion-formation matrix from §5.5: material findings are present; the corridor is operational; the combination of EVIDENCE-GAP-CRITICAL and CUSTODY-BREACH creates measurable sovereign risk. The combination does not reach the threshold for an adverse opinion because the corridor has not been exploited, no settlement funds are unaccounted for, and operational continuity is intact. The opinion class is **qualified**.

Bond Court escalation review: F-003 (CUSTODY-BREACH) carries a 48-hour Board notification requirement. Board notification was made within 48 hours of F-003's identification (notification timestamp recorded in working papers). The 48-hour requirement is satisfied; Bond Court convening is not mandatory at this stage. If CUSTODY-BREACH remediation is not completed within the Board's 48-hour remediation window, Bond Court convening becomes mandatory.

**Formal opinion statement:**

*"This office issues a QUALIFIED opinion covering the quarterly audit period 1 October 2024 through 31 December 2024 for the Bridge & Atomic Swap corridor. Modules in scope: KoreBridge, KoreVault, KoreChain, Fabric.Data. Five findings identified: two of critical severity (SEV-1) comprising one EVIDENCE-GAP-CRITICAL and one CUSTODY-BREACH, and three of high severity (SEV-2) comprising one PROCESS-BREACH, one WITNESS-BREACH-PARTIAL, and one REGULATORY-GAP. Four of five regulatory anchors are satisfied; FATF Recommendation 16 carries a single-record gap. The Board is required to produce and submit a remediation plan addressing all five findings within 30 days. Bond Court has not been convened; the 48-hour escalation pathway remains open for F-003 pending confirmation of remediation completion."*

## 15. Distinction-Level Competency Framework

A candidate reaching the 80% aggregate threshold passes the credential. A candidate reaching the distinction threshold of 90% aggregate has demonstrated mastery at the level required for appointment to senior audit roles, Board panel membership, and external examiner functions.

### 15.1 Written examination distinction signals

| Competency | Pass signal (≥75%) | Distinction signal (≥90%) |
|---|---|---|
| Subsystem identification | Names correct module and concept | Names concept, states production role, explains failure consequence and downstream module effect |
| Enum precision | States `state_code=1` (ACCEPTED) | States `state_code=1` (ACCEPTED), distinguishes all four enum values, explains why no `state_code=2` exists in the generic model |
| Regulatory anchoring | Identifies correct anchor | Identifies anchor, states specific field-level obligation it creates, explains consequence of absence for opinion class |
| Finding classification | Assigns correct category and default severity | Assigns category, applies all applicable override conditions, states Board escalation path and time window |
| Opinion formation | States correct opinion class | States class, defends against the alternative, states what single evidence change would alter the class |
| Bond of Honour | Cites Bond in answer | Cites Bond, identifies specific obligation triggered by scenario, states credential consequence of non-compliance |
| LICK cryptography | Identifies floor algorithm | States floor (HMAC-SHA256), ceiling (RSA-4096 HSM), and the permitted use for each level per §9 |
| Chain of custody | Identifies a custody break | Identifies break, classifies it correctly (CUSTODY-BREACH vs EVIDENCE-GAP-CRITICAL), traces downstream effect on opinion class |
| ProofRevocation assessment | States revocation requires Board resolution | States all five legitimacy criteria from §10 and explains auditor counter-signature obligation |
| SovereignIntervention assessment | States quorum requirement | States all six trigger criteria from §11 and the finding classification for each criterion if violated |

### 15.2 Viva distinction signals

The panel examines distinction beyond the written answers through three specific behaviours.

**Holding position under pressure.** When the examiner challenges a correct answer — *"Are you sure about that severity?"* — the distinction candidate holds their documented position and provides additional supporting evidence. A candidate who revises a correct SEV-1 finding downward because the examiner expresses scepticism is not at distinction level. Sovereign auditor independence is tested precisely here; the credential is designed to produce auditors who cannot be pressured out of correct findings.

**Cross-module synthesis.** The distinction candidate anticipates cross-module implications without prompting. When asked about a KoreBridge HTLC finding, the distinction candidate additionally explains that the unresolved preimage gap affects the KoreVault custody register — the FeeRouter distribution for the completed swap cannot be independently verified either, which may generate a secondary FINANCIAL-DRIFT finding if the fee amounts were calculated against the unverified preimage. The connection is not in the question; it is in the candidate's doctrinal understanding of how modules bind.

**Regulatory anchor specificity.** *"FATF Recommendation 16 applies"* is a pass-level answer. The distinction answer is: *"FATF Recommendation 16 requires the originator institution to transmit originator name, account number, and originator address to the beneficiary institution for qualifying VASP-to-VASP transfers. For this corridor, that obligation binds the `SwapProposal` originator to attach that data before the HTLC lock is published. The absence of originator identity data from `swap:prod:20241210:0189` is a REGULATORY-GAP finding at SEV-2 because no regulator inquiry has been opened; the override to SEV-1 would trigger if a competent authority initiated formal inquiry."*

### 15.3 Common distinction barriers

**Enum imprecision.** Candidates who say "the state was accepted" rather than "state_code=1 (ACCEPTED)" lose distinction marks in every question where enums are relevant. The credential requires sovereign-precise language; imprecision is the primary signal that the candidate has not internalised the production codebase.

**Missing override application.** The finding severity matrix contains override conditions that must be applied. A GOVERNANCE-BREACH defaults to SEV-2 but overrides to SEV-1 when quorum is zero. An ANCHOR-GAP defaults to SEV-2 but overrides to SEV-1 when the gap exceeds 60 minutes. A candidate who applies only the default severity without checking every override condition is not at distinction level. The override table in §8 must be consulted for every finding in every examination answer.

**Regulatory anchor name without obligation.** The distinction boundary falls at whether the candidate can state the obligation an anchor creates, not merely its name. Faculty calibrate the distinction mark against this criterion above all others.

**Opinion formed before evidence review complete.** The Sovereign Auditor doctrine requires that the findings register be complete and all mandatory bundle sections reviewed before the opinion is formed. A candidate who states an opinion before confirming evidence completeness is not at distinction level. The distinction answer always opens with explicit confirmation that the evidence review is complete.

**Custody-breach assessment without downstream trace.** A candidate who identifies a CUSTODY-BREACH but does not trace its downstream effect on other modules and on the opinion class is not at distinction level. The CUSTODY-BREACH in F-003 of the exemplar does not stand alone; it compounds F-001 because the `SOVEREIGN_INTERVENTION_EXECUTE` that failed quorum was executed in the same period as the unanchored HTLC. A candidate who sees both findings but does not note the temporal proximity and its implications for the corridor's risk profile is not operating at distinction level.

## 16. Candidate Preparation Schedule

The programme runs for 22 weeks. The table below sets the minimum preparation commitment per week.

| Week | Focus area | Handbook sections | Lab exercise | Case preparation |
|---|---|---|---|---|
| 1 | Orientation; sovereign pillars; track scope; Bond of Honour | §1–3 | Pre-flight verification | C-01 (self-read) |
| 2 | KoreBridge — HTLC, ReentrancyGuard, PartialFillBuffer | §4.1 | L-01 | C-01 |
| 3 | KoreVault — BridgeCustodyKey, SwapProposal, SovereignIntervention | §4.2 | L-02 | C-02, C-03 |
| 4 | KoreChain — anchor timeline, LICK chain, WitnessCommittee | §4.3 | L-03 | C-04 |
| 5 | Fabric.Data — swap records, fee distribution, telemetry aggregates | §4.4 | L-04, L-05 | C-05, C-06 |
| 6 | Audit methodology — BridgeAuditBundle mandatory sections | §5.1–5.2 | L-06 | C-07 |
| 7 | Audit methodology — WitnessCommittee verification; Board reporting | §5.3–5.4 | L-07 | C-08 |
| 8 | Audit opinion formation; finding-category to opinion mapping | §5.5, §8 | L-08 | C-09, C-10 |
| 9 | Regulatory certifications — ISO 20022; FATF Rec 16 | §6, §3.4 | L-09 | C-11, C-12 |
| 10 | Regulatory certifications — MiCAR; MAS PS-N02; UK JMLSG | §6, §3.4 | L-10 | C-13, C-14 |
| 11 | LICK cryptographic standards; floor and ceiling; signing chain | §9 | AL-01 | C-15, C-16 |
| 12 | ProofRevocation legitimacy assessment; counter-signature obligation | §10 | AL-02 | C-17, C-18 |
| 13 | SovereignIntervention trigger criteria; Bond of Honour obligations | §11, §12 | AL-03 | C-19, C-20 |
| 14 | Worked exemplar — complete audit cycle (§14 deep-read) | §14 | L-11 | C-06, C-07 (revisit) |
| 15 | Finding severity matrix; override conditions; time-critical escalation | §8 | L-12 | C-08, C-09 (revisit) |
| 16 | Distinction competency framework; viva technique | §15 | L-13 | C-10 (revisit) |
| 17 | Cross-module evidence dependencies; gap analysis | §17 | L-14 | C-01–C-05 (re-drill) |
| 18 | Mock examination preparation; full-handbook revision | §4–§12 | L-15 | C-06–C-10 (re-drill) |
| 19 | Mock examination sitting — closed-book, invigilated, Bond recited | All | None | None |
| 20 | Feedback integration; targeted remediation by section | All + feedback | None | C-11–C-20 (revisit) |
| 21 | Final examination preparation; pillar and enum re-drill | All | None | C-01–C-10 (final drill) |
| 22 | Live examination sitting | None | None | None |

Candidates who fall behind this schedule in weeks 1–10 are advised to notify faculty immediately. A remediation plan is available through the Lead Faculty at no penalty to the candidate's standing.

## 17. Cross-Module Evidence Dependencies

This section documents how evidence produced in one module creates obligations in another. The Sovereign Auditor traces these dependencies during every audit cycle to ensure that a finding in one module does not conceal a corresponding gap in another.

### 17.1 KoreBridge → KoreVault dependency

Every HTLC record in KoreBridge carries a `preimage_ref` that must be traceable to a corresponding entry in the KoreVault key management log. When KoreBridge records a swap reaching `COMPLETED (2)` in the SwapState lifecycle, KoreVault must hold the custody record of the preimage that authorised the claim. If the KoreBridge record is EVIDENCE-GAP-CRITICAL (missing anchor or missing preimage reference), the Sovereign Auditor must additionally inspect the KoreVault key management log. A preimage present in KoreVault but absent from KoreBridge is a partial recovery path: it does not clear the EVIDENCE-GAP-CRITICAL finding but reduces the remediation window from 48 hours to 10 days, which the Sovereign Auditor notes explicitly in the finding record.

### 17.2 KoreVault → KoreChain dependency

Every BridgeCustodyKey operation executed by KoreVault must be anchored on KoreChain within the 15-minute cadence. A CUSTODY-BREACH finding in KoreVault immediately triggers inspection of the corresponding KoreChain anchor record. If the KoreChain record exists and is correctly anchored, the breach is limited to the quorum defect in KoreVault. If the KoreChain record is also absent, the breach is compounded: both CUSTODY-BREACH and EVIDENCE-GAP-CRITICAL apply, and the combined severity is always SEV-1 with Bond Court escalation required if the quorum defect involved a suspended or revoked signer.

### 17.3 KoreChain → Fabric.Data dependency

Every anchor record on KoreChain should correspond to a row in the Fabric.Data swap record table. An anchor record on KoreChain with no corresponding Fabric.Data row is an evidence asymmetry. Because KoreChain is the authoritative record, this asymmetry is classified as EVIDENCE-INCOMPLETE rather than EVIDENCE-GAP-CRITICAL. If the Fabric.Data row cannot be reconstructed from the KoreChain anchor within the remediation window, the finding escalates to EVIDENCE-GAP-CRITICAL.

### 17.4 Fabric.Data → regulatory anchor dependency

The Fabric.Data fee distribution ledger is the primary source for the FeeRouter reconciliation required under the MiCAR CASP reserve adequacy assessment. If Fabric.Data fee distribution rows contain discrepancies, the MiCAR attestation cannot be sustained. This generates a REGULATORY-GAP finding for MiCAR in addition to the FINANCIAL-DRIFT finding in Fabric.Data. The Sovereign Auditor must check the Fabric.Data fee distribution rows against the KoreChain-anchored FeeRouter records before forming the MiCAR attestation assessment — a failure to do so is a procedural breach that can elevate the opinion class.

### 17.5 WitnessCommittee → BridgeAuditBundle dependency

`WitnessCommittee` endorsements are mandatory for certain evidence package types within the `BridgeAuditBundle`. A WITNESS-BREACH finding for any endorsement in the bundle directly affects the completeness of the bundle: the affected package is not fully endorsed and therefore cannot be accepted into the sovereign record without a remediation action. The Sovereign Auditor must note in the findings register which packages are affected and whether the lack of full endorsement materially affects any mandatory bundle section. If it does, the WITNESS-BREACH may cascade into an EVIDENCE-GAP finding for the bundle section itself.

## 18. Pre-Examination Self-Assessment

The candidate completes this self-assessment without reference to notes. Any item answered with hesitation requires return to the corresponding handbook section before the live sitting.

| # | Self-assessment question | Required answer |
|---|---|---|
| 1 | State all seven sovereign pillars | All seven, in any order, without notes |
| 2 | State the SwapState enum values and their codes | PENDING=0, TIMELOCKED=1, COMPLETED=2, REFUNDED=3 |
| 3 | State the generic record state_code enum values | REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5 (no state_code=2) |
| 4 | State the APO states in order | VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE |
| 5 | State the TransactionState FROZEN constant | FROZEN=12 |
| 6 | State the LICK floor and ceiling algorithms | Floor: HMAC-SHA256; Ceiling: RSA-4096 HSM |
| 7 | List all ten mandatory BridgeAuditBundle sections | All ten from §5.1 table, in order |
| 8 | State all five regulatory anchors for this track | ISO 20022; FATF Rec 16; MiCAR; MAS PS-N02; UK JMLSG |
| 9 | State all four audit opinion classes and their conditions | From §5.5 table |
| 10 | State the finding severity override conditions | ANCHOR-GAP → SEV-1 if gap >60 min; GOVERNANCE-BREACH → SEV-1 if quorum=0; WITNESS-BREACH → SEV-1 if WITNESS-BREACH-CRITICAL; RETENTION-BREACH → SEV-1 if destroyed; REGULATORY-GAP → SEV-1 if regulator inquiry open; FINANCIAL-DRIFT → SEV-1 if >1% of corridor volume |
| 11 | State the SovereignIntervention trigger criteria | All six criteria from §11 table |
| 12 | State the ProofRevocation legitimacy criteria | All five criteria from §10 |
| 13 | Form a qualified opinion from a findings register with two SEV-1 and two SEV-2 findings | Applies §5.5 matrix: qualified, not adverse; Board remediation plan within 30 days |
| 14 | State the Bond Court escalation threshold and window | Adverse finding identified; escalation within 48 hours of identification |
| 15 | State the five conditions that break the chain of custody | All five from §5.2 |
| 16 | Explain the cross-module effect of a CUSTODY-BREACH in KoreVault | Triggers KoreChain anchor inspection; may compound with EVIDENCE-GAP-CRITICAL if anchor absent |
| 17 | Explain the override condition that elevates REGULATORY-GAP to SEV-1 | SEV-1 if a competent authority has opened a formal inquiry |
| 18 | Distinguish WITNESS-BREACH-CRITICAL from WITNESS-BREACH-PARTIAL | CRITICAL: quorum is zero (no signatures); PARTIAL: at least one signature but below threshold |

The candidate who answers all eighteen items correctly and without hesitation is ready for the live examination.

## 19. Failure-Mode-to-Audit-Finding Matrix

The following matrix maps the failure modes guarded against by this track to their finding categories, default severities, override conditions, and escalation paths. The Sovereign Auditor applies this matrix to every anomaly identified during evidence review. No anomaly may receive a severity below the default unless a positive reclassification justification is documented in the working papers.

| Failure mode | Default severity | Finding category | Override condition | Override severity | Escalation path |
|---|---|---|---|---|---|
| HTLC anchor missing (gap ≤ 60 min) | SEV-2 | ANCHOR-GAP | Gap > 60 minutes | SEV-1 | Board notification within 48 hours |
| HTLC preimage absent from completed swap | SEV-1 | EVIDENCE-GAP-CRITICAL | None | SEV-1 | Board within 48 hours; KoreVault inspection required |
| SwapState sequence gap: PENDING → COMPLETED, TIMELOCKED absent | SEV-2 | PROCESS-BREACH | TIMELOCKED anchor unretrievable | SEV-1 | Board investigation |
| Claim accepted after ClaimProofWindow close | SEV-2 | PROCESS-BREACH | Accepted by corridor operator | SEV-2 + GOVERNANCE-BREACH | Compliance officer notification |
| ClaimProofWindow shortened without Board ratification | SEV-2 | GOVERNANCE-BREACH | None | SEV-2 | Board review |
| ReentrancyGuard invocation without HTLC reference | SEV-1 | EXPLOIT-EVIDENCE | None | SEV-1 | Bond Court escalation immediately |
| Duplicate preimage across two HTLCs (same lock_hash) | SEV-1 | SECURITY-BREACH | None | SEV-1 | Bond Court escalation immediately |
| BridgeCustodyKey quorum below 3-of-5 threshold | SEV-1 | CUSTODY-BREACH | None | SEV-1 | Bond Court within 48 hours |
| Suspended or revoked signer included in quorum proof | SEV-1 | CUSTODY-BREACH | None | SEV-1 | Board + Bond Court notification |
| Signer credential expired; registry shows ACTIVE; quorum intact without expired signer | SEV-2 | GOVERNANCE-BREACH | Quorum not met when expired signer excluded | SEV-1 (CUSTODY-BREACH) | Board investigation |
| SwapProposal missing LICK signature | SEV-2 | EVIDENCE-INCOMPLETE | Proposal actioned without signature | SEV-1 | Board investigation |
| SwapProposal expiry timestamp precedes origination timestamp | SEV-1 | INTEGRITY-FAILURE | None | SEV-1 | Board notification within 48 hours |
| SovereignIntervention invoked without 3-of-5 quorum | SEV-1 | GOVERNANCE-BREACH + CUSTODY-BREACH | None | SEV-1 | Bond Court escalation |
| SovereignIntervention record missing stuck-swap HTLC reference | SEV-2 | EVIDENCE-INCOMPLETE | Intervention actioned without reference | SEV-1 | Board investigation |
| SovereignIntervention invoked without STUCK state evidence | SEV-2 | GOVERNANCE-BREACH | Unauthorised intervention confirmed | SEV-1 | Bond Court escalation |
| WitnessCommittee endorsement below quorum (partial, > 0 sigs) | SEV-2 | WITNESS-BREACH-PARTIAL | No signatures at all | SEV-1 (WITNESS-BREACH-CRITICAL) | Board notification |
| Out-of-roster signer in WitnessCommittee endorsement | SEV-2 | GOVERNANCE-BREACH | Deliberate unauthorised access confirmed | SEV-1 | Bond Court escalation |
| FeeRouter distribution does not sum to 100% | SEV-2 | FINANCIAL-DRIFT | Discrepancy > 1% of corridor volume | SEV-2 (elevated priority) | Board reconciliation report |
| Fabric.Data fee row diverges from KoreChain anchor | SEV-3 | FINANCIAL-DRIFT | Divergence > 1% of corridor volume | SEV-2 | Board reconciliation report |
| BridgeInventory drift beyond declared tolerance | SEV-2 | DRIFT-ALERT | Persists across two consecutive cycles | SEV-2 (sustained priority) | Compliance officer review |
| LICK signing below HMAC-SHA256 floor | SEV-1 | INTEGRITY-FAILURE:BELOW_FLOOR | None | SEV-1 | Board within 48 hours; re-signing required |
| LICK chain break (previous_hash mismatch) | SEV-1 | INTEGRITY-FAILURE:CHAIN_BREAK | None | SEV-1 | Board within 48 hours |
| Anchor gap > 20 min (≤ 60 min), unexplained | SEV-2 | ANCHOR-GAP | Gap > 60 minutes | SEV-1 | Board notification within 48 hours |
| Anchor record deleted before seven-year retention boundary | SEV-1 | RETENTION-BREACH | None | SEV-1 | Bond Court escalation immediately |
| Travel Rule attachment missing from qualifying swap | SEV-2 | REGULATORY-GAP | Regulator inquiry opened | SEV-1 | Compliance officer; regulator notification |
| MiCAR incident not reported within 24-hour window | SEV-2 | REGULATORY-GAP | Regulator inquiry opened | SEV-1 | Compliance officer; regulator notification |
| UK JMLSG onboarding record absent for corridor addition | SEV-2 | REGULATORY-GAP | Screening would have blocked counterparty | SEV-1 | Compliance officer; corridor suspension review |
| CorridorWhitelist addition with SCREENING_DEFERRED flag unresolved | SEV-2 | GOVERNANCE-BREACH | Counterparty would have been blocked | SEV-1 | Board review; corridor suspension consideration |
| ProofRevocation issued without Board resolution | SEV-2 | GOVERNANCE-BREACH | Deliberate tampering identified | SEV-1 | Bond Court escalation |
| ProofRevocation issued without Sovereign Auditor counter-signature | SEV-2 | PROCESS-BREACH | Revocation materially affects corridor record | SEV-2 (priority) | Counter-signature required within 10 working days |
| BridgeAuditBundle mandatory section absent (material) | SEV-1 | EVIDENCE-GAP-CRITICAL | Non-material section absent | SEV-3 (EVIDENCE-GAP-MINOR) | Bundle custodian corrective action |
| Bundle hash mismatch on receipt by Sovereign Auditor | SEV-1 | CUSTODY-BREACH | None | SEV-1 | Bond Court escalation; audit halted |
| Self-declared deficiency register shown to be incomplete | SEV-2 | GOVERNANCE-BREACH | Deliberate concealment suspected | SEV-1 | Board investigation |
| PartialFillBuffer entry overdue > 15 min without HTLC reference | SEV-3 | EVIDENCE-INCOMPLETE | Entry > 15 min with missing HTLC | SEV-2 | Board investigation |
| Compounding adverse opinion: second consecutive cycle with open SEV-1 | SEV-1 | ADVERSE-ESCALATION | None | SEV-1 | Bond Court convening mandatory |

**Override application rule.** Every finding entry in the working papers must include a line of the form: *"Override conditions checked: [applicable / not applicable]. Override applied: [yes/no]. Resulting severity: [SEV-n]."* A finding entry without override documentation is incomplete and will be queried by the Board at opinion review.

## 20. Sovereign API Surfaces Reference

The following reference table lists the authorised API surfaces through which the Sovereign Auditor retrieves evidence. Access to these endpoints is granted by the Academy Registrar for the duration of the audit window. No endpoint outside this list may be used to retrieve evidence for inclusion in the Board Audit Report; evidence from undocumented endpoints is not sovereign-valid.

| Endpoint | Module | Purpose | Key output fields |
|---|---|---|---|
| `GET /v1/bridge/htlc-register` | KoreBridge | Full HTLC register for audit period | htlc_id, anchor_tx_id, anchor_pending, preimage_ref, state_code |
| `GET /v1/bridge/swap-state-log` | KoreBridge | SwapState transition log for one swap | swap_ref, state, state_code, anchor_tx_id, transition_ts |
| `GET /v1/bridge/reentrancy-guard-log` | KoreBridge | ReentrancyGuard invocation events | guard_event_id, htlc_ref, anchor_tx_id, event_ts |
| `GET /v1/bridge/partial-fill-buffer` | KoreBridge | PartialFillBuffer entries by status | buffer_id, htlc_ref, anchor_pending, created_at, flushed_at |
| `GET /v1/bridge/attestations` | KoreBridge | BridgeAttestation series for period | attestation_id, lick_level, anchor_tx_id, attested_at |
| `GET /v1/bridge/audit-export` | KoreBridge | Full KoreBridge evidence export for bundle | All KoreBridge bundle sections |
| `GET /v1/vault/custody-key-log` | KoreVault | BridgeCustodyKey operation log for period | custody_op_id, operation_type, signers, threshold, anchor_tx_id |
| `GET /v1/vault/signer-roster` | KoreVault | Active signer roster as of specified timestamp | signer_id, status, credential_expiry, last_active_ts |
| `GET /v1/vault/swap-proposals` | KoreVault | SwapProposal records for period | proposal_id, originator, leg_a, leg_b, expiry, lick_signature, anchor_tx_id |
| `GET /v1/vault/sovereign-interventions` | KoreVault | SovereignIntervention invocation records | intervention_id, quorum_proof, stuck_swap_ref, outcome, anchor_tx_id |
| `GET /v1/vault/fee-router-reconciliation` | KoreVault | FeeRouter distribution log | swap_ref, kn_share, corridor_share, operator_share, anchor_tx_id |
| `GET /v1/vault/proof-revocations` | KoreVault | ProofRevocation records for period | revocation_id, revoked_anchor_tx_id, board_resolution_ref, counter_sig_ref |
| `GET /v1/chain/anchor-timeline` | KoreChain | Anchor timeline for period | anchor_tx_id, record_ref, block_timestamp, lick_level, previous_hash |
| `GET /v1/chain/anchor-record` | KoreChain | Single anchor record by ID | anchor_tx_id, record_hash, lick_level, lick_signature, block_timestamp |
| `GET /v1/chain/lick-chain-verify` | KoreChain | LICK chain verification for period | chain_status, break_positions, below_floor_positions |
| `GET /v1/chain/inventory-series` | KoreChain | BridgeInventory anchor series for asset class | inventory_ts, asset_class, balance, anchor_tx_id |
| `GET /v1/chain/witness-endorsements` | KoreChain | WitnessCommittee endorsement records for period | endorsement_id, package_ref, signer_count, quorum_threshold, anchor_tx_id |
| `GET /v1/chain/retention-report` | KoreChain | Records approaching seven-year retention boundary | anchor_tx_id, record_ref, anchor_date, days_to_retention_expiry |
| `GET /v1/nation/corridor-whitelist-log` | KoreNation | CorridorWhitelist change log for period | change_id, counterparty_id, jurisdiction, screening_status, added_at |
| `GET /v1/nation/swap-telemetry` | KoreNation | SwapTelemetry readings for period | reading_ts, corridor_ref, asset_class, balance, telemetry_source |
| `GET /v1/nation/claim-proof-window-config` | KoreNation | ClaimProofWindow configuration history | config_id, window_duration, ratification_ref, effective_from |
| `GET /v1/nation/incident-dossiers` | KoreNation | BridgeIncidentDossier records for period | dossier_id, incident_type, anchor_tx_id, anchor_pending, reported_at |
| `GET /v1/fabric/swap-records` | Fabric.Data | Swap record table for period | swap_id, htlc_ref, state_code, anchor_tx_id, recorded_at |
| `GET /v1/fabric/proposal-records` | Fabric.Data | SwapProposal record table for period | proposal_id, originator, legs, lick_sig_hash, anchor_tx_id |
| `GET /v1/fabric/fee-distribution` | Fabric.Data | Fee distribution ledger rows for period | swap_id, kn_share, corridor_share, operator_share, recorded_at |
| `GET /v1/fabric/inventory-snapshots` | Fabric.Data | Inventory snapshot table | snapshot_ts, asset_class, balance, anchor_tx_id |

**Evidence retrieval rules for the Sovereign Auditor.**

1. All API requests must include the audit-period parameters `period_start` and `period_end` as ISO 8601 UTC timestamps.
2. Paginated endpoints default to 100 records per page; the Sovereign Auditor must fetch all pages before beginning analysis.
3. Every evidence record retrieved must be logged in the working papers with: endpoint URL, request timestamp, record count returned, and working-paper reference.
4. Discrepancies between the record count returned by the API and the record count declared in the bundle cover sheet must be documented as a finding: EVIDENCE-INCOMPLETE if the difference is ≤ 1%; EVIDENCE-GAP if the difference is > 1%.
5. API evidence retrieved after the Board Report submission deadline is not accepted as new evidence; it must be deferred to the next audit cycle.

## 21. Canonical Data Model Tables

This section provides the complete canonical field definitions for the five evidence records the Sovereign Auditor inspects most frequently. These tables are the reference against which the auditor assesses record completeness.

### 21.1 HTLC record

| Field | Type | Nullable | Meaning | Audit check |
|---|---|---|---|---|
| htlc_id | UUIDv4 | No | Unique HTLC instance identifier | Must be present and unique across the register |
| corridor_ref | String | No | Corridor identifier | Must match corridor scope of audit |
| swap_ref | String | No | Parent SwapProposal reference | Must correspond to a record in the SwapProposal register |
| lock_hash | SHA-256 hex | No | Hash of the preimage that unlocks the contract | Must be 64-character lowercase hex |
| preimage_ref | String | Nullable | Reference to revealed preimage; null until claim | Must be non-null for COMPLETED swaps |
| originator | Persona ref | No | Swap initiator identity | Must resolve to an active persona in the registry |
| beneficiary | Persona ref | No | Swap recipient identity | Must resolve to an active persona in the registry |
| expiry | ISO 8601 UTC | No | HTLC expiry if unclaimed | Must be after claim_window_open |
| claim_window_open | ISO 8601 UTC | No | Window opening timestamp | Must be before claim_window_close |
| claim_window_close | ISO 8601 UTC | No | Window closing timestamp | Must equal or precede expiry; must not be retrospectively shortened without Board record |
| state_code | Integer | No | Generic record state | Must be 0 (REJECTED) or 1 (ACCEPTED) in operational records |
| anchor_tx_id | String | Nullable | KoreChain anchor reference | Must be non-null within 15-minute SLO |
| anchor_pending | Boolean | No | True while anchor not confirmed | Must be false for records > 15 min old |
| recorded_at | ISO 8601 UTC | No | Creation timestamp | Must precede expiry |

### 21.2 SwapProposal record

| Field | Type | Nullable | Meaning | Audit check |
|---|---|---|---|---|
| proposal_id | UUIDv4 | No | Unique proposal identifier | Must be present and unique |
| corridor_ref | String | No | Corridor identifier | Must match scope |
| originator | Persona ref | No | Originator identity | Must resolve to an active, KYC-cleared persona |
| leg_a | Object | No | First leg: asset class, amount, source account | All sub-fields must be populated |
| leg_b | Object | No | Second leg: asset class, amount, destination account | All sub-fields must be populated |
| expiry | ISO 8601 UTC | No | Proposal void after this timestamp | Must be after recorded_at |
| travel_rule_attachment | Object | Nullable | FATF Rec 16 originator and beneficiary data | Must be non-null for qualifying cross-border swaps |
| lick_signature | Bytes | No | LICK signature from originator's credentialled key | Must be verifiable against originator LICK key at HMAC-SHA256 or above |
| anchor_tx_id | String | Nullable | KoreChain anchor reference | Must be non-null within 15-minute SLO |
| anchor_pending | Boolean | No | True while anchor not confirmed | Must be false for records > 15 min old |
| recorded_at | ISO 8601 UTC | No | Creation timestamp | Must precede expiry |

### 21.3 BridgeCustodyKey operation record

| Field | Type | Nullable | Meaning | Audit check |
|---|---|---|---|---|
| custody_op_id | String | No | Unique operation identifier | Must be present and unique |
| corridor_ref | String | No | Corridor identifier | Must match scope |
| operation_type | Enum | No | Operation class: HTLC_FUND_RELEASE, SOVEREIGN_INTERVENTION_EXECUTE, etc. | Must be a recognised operation type |
| signers | Array | No | Signer objects: id, status_at_signing, signed_at | Count of active-status signers must meet threshold |
| threshold | String | No | Required quorum expression: 3-of-5 | Must be 3-of-5; no deviations accepted |
| anchor_tx_id | String | Nullable | KoreChain anchor reference | Must be non-null within 15-minute SLO |
| anchor_pending | Boolean | No | True while anchor not confirmed | Must be false for records > 15 min old |
| recorded_at | ISO 8601 UTC | No | Creation timestamp | Must precede intervention completion timestamp |

### 21.4 BridgeAuditBundle manifest record

| Field | Type | Nullable | Meaning | Audit check |
|---|---|---|---|---|
| bundle_id | UUIDv4 | No | Unique bundle identifier | Must be present |
| audit_period_start | ISO 8601 UTC | No | Audit period opening timestamp | Must match Board-assigned audit period |
| audit_period_end | ISO 8601 UTC | No | Audit period closing timestamp | Must match Board-assigned audit period |
| custodian_id | Persona ref | No | Bundle custodian identity | Must resolve to an active custodian in the faculty roster |
| module_versions | Object | No | Version strings for KoreBridge, KoreVault, KoreChain, Fabric.Data | All four must be present |
| bundle_hash | SHA-256 hex | No | Hash of the complete bundle archive | Verified by Sovereign Auditor on receipt |
| submission_ts | ISO 8601 UTC | No | Bundle submission timestamp | Must be within the submission window specified by the Registrar |
| section_manifest | Array | No | One entry per mandatory section: name, present flag, anchor_required | All ten sections must show present=true |
| deficiency_register | Array | No | Self-declared deficiencies from custodian | Auditor cross-references against own independent findings |

### 21.5 KoreChain anchor record

| Field | Type | Nullable | Meaning | Audit check |
|---|---|---|---|---|
| anchor_tx_id | String | No | Unique anchor transaction identifier | Must be present; used as record identifier throughout audit |
| corridor_ref | String | No | Corridor the anchored record belongs to | Must match scope |
| record_ref | String | No | Reference to originating operational record | Must be traceable to the originating module |
| record_hash | SHA-256 hex | No | Hash of anchored record at time of write | Must verify against independently computed hash |
| previous_hash | SHA-256 hex | No | Hash of immediately preceding anchor record in LICK chain | Must match the independently computed hash of the preceding record |
| lick_level | Enum | No | Signing algorithm used | Must be at or above HMAC-SHA256 |
| lick_signature | Bytes | No | Cryptographic signature of record using LICK key | Must be verifiable against published LICK key family for the corridor |
| block_timestamp | ISO 8601 UTC | No | Timestamp assigned by KoreChain anchor node | Used for gap-analysis in anchor timeline review |
| write_latency_ms | Integer | No | Milliseconds from request receipt to anchor confirmation | Must not exceed 90,000 ms (90 seconds) |

## 22. Regulatory Correspondence Templates

This section provides the model correspondence templates the Sovereign Auditor uses when issuing regulatory notifications arising from a `BridgeAuditBundle` cycle. These templates are drafted in sovereign institutional prose. The auditor adapts the variable fields — indicated by square brackets — to the specific audit context. Templates are not optional: if a regulatory notification obligation arises (see §6), the notification must conform to one of these templates.

### 22.1 FATF Recommendation 16 — gap notification to compliance officer

*"This notification is issued by the Sovereign Auditor, credential KN-SA-DLT-BAS, in respect of the Bridge & Atomic Swap corridor audit for the period [start date] through [end date]. In the course of independent evidence review, the Sovereign Auditor has identified [n] qualifying cross-border swap records that are absent Travel Rule attachments, in apparent deviation from FATF Recommendation 16 obligations. The affected swap references are: [list]. The compliance officer is requested to: (1) assess whether a VASP-to-VASP reporting obligation has arisen; (2) notify the relevant competent authority within the timeframe prescribed by applicable national law; and (3) confirm remediation action to the Sovereign Auditor within 10 working days. This notification is issued in accordance with the bond of honest service. Finding reference: [finding ID]."*

### 22.2 MiCAR — incident notification delay confirmation to compliance officer

*"This notification is issued by the Sovereign Auditor, credential KN-SA-DLT-BAS, in respect of the Bridge & Atomic Swap corridor audit for the period [start date] through [end date]. In the course of independent evidence review, the Sovereign Auditor has identified [n] operational incident records that were not reported to the competent authority within the 24-hour window prescribed by MiCAR Article [n]. The affected incident references are: [list]. The compliance officer is requested to: (1) conduct a formal root-cause analysis for the delayed notifications; (2) assess whether retrospective notification is required; (3) provide evidence of corrective process controls within 10 working days; and (4) confirm whether the competent authority has opened a formal inquiry. Finding reference: [finding ID]."*

### 22.3 UK JMLSG — onboarding record gap notification to compliance officer

*"This notification is issued by the Sovereign Auditor, credential KN-SA-DLT-BAS, in respect of the Bridge & Atomic Swap corridor audit for the period [start date] through [end date]. In the course of independent evidence review, the Sovereign Auditor has identified [n] CorridorWhitelist additions for UK-regulated counterparties that do not carry the JMLSG-compliant onboarding screening records required under the Kore Nation AML policy. The affected counterparty references are: [list]. The compliance officer is requested to: (1) retrieve any screening records that may exist outside the standard retention system; (2) assess whether the affected counterparties should be suspended from the corridor pending completion of retroactive screening; and (3) confirm remediation action within 10 working days. Finding reference: [finding ID]."*

### 22.4 Bond Court escalation notice — model

*"This escalation notice is issued by the Sovereign Auditor, credential KN-SA-DLT-BAS, to the Bond Court of the Kore Nation in respect of the Bridge & Atomic Swap corridor audit for the period [start date] through [end date]. Escalation ground: [state the specific escalation criterion from §5.6 that is triggered, by number]. Finding reference: [finding ID]. Description: [precise description of the finding in sovereign institutional language]. Sovereign Auditor assessment of risk to the corridor: [one to three sentences on the risk level: immediate threat to sovereign record integrity / ongoing compliance gap / potential regulator exposure]. Sovereign Auditor recommended immediate action: [specific recommendation]. This notice is transmitted on [date] at [time UTC]. The 48-hour escalation window from the triggering event expires at [date/time UTC]. Bond of Honour certification: the Sovereign Auditor certifies that this escalation is based on independently verified evidence. Sovereign Auditor signature: [signature]."*

### 22.5 Board remediation request — model

*"This remediation request is issued by the Sovereign Auditor, credential KN-SA-DLT-BAS, to the Board of the Kore Nation in respect of the Board Audit Report for the period [start date] through [end date]. The audit has identified [n] findings requiring Board remediation, as documented in the findings register at [report reference]. Of these, [n] are of SEV-1 severity and require a Board remediation plan within 48 hours of this notification. The remaining [n] are of SEV-2 or lower severity and require a Board remediation plan within 30 calendar days. The Sovereign Auditor requests that the Board: (1) acknowledge receipt of this report within 24 hours; (2) submit the 48-hour remediation plan for SEV-1 findings by [deadline]; (3) submit the 30-day remediation plan for remaining findings by [deadline]; and (4) provide evidence of completion for any remediation actions completed before this report was issued. Bond of Honour certification: the findings in this report are independently verified and accurately stated. Sovereign Auditor signature: [signature]."*

## 23. Bond Court Escalation Procedure

When an escalation criterion from §5.6 is triggered, the Sovereign Auditor follows this prescribed procedure. Deviation from the procedure is itself a Bond infraction.

**Step 1.** Document the triggering finding in the working papers with a timestamp. Record which criterion from §5.6 is triggered, the finding reference, and the evidence basis.

**Step 2.** Verify that the criterion is genuinely triggered: apply the test described in §5.6 against the documented evidence. Do not escalate on the basis of a provisional finding; confirm the evidence before proceeding.

**Step 3.** Prepare the Bond Court escalation notice using the template in §22.4. Complete all variable fields. Sign the notice.

**Step 4.** Transmit the notice to the Bond Court through the Academy Registrar's secure channel. Log the transmission: timestamp, channel, recipient confirmation.

**Step 5.** Notify the Board simultaneously with the Bond Court notice. The Board notification is the remediation request template from §22.5, modified to reference the Bond Court escalation. Log the Board notification separately.

**Step 6.** Await Bond Court acknowledgement. If no acknowledgement is received within 24 hours, re-transmit through the secondary escalation channel and log the re-transmission.

**Step 7.** Continue the audit cycle while the Bond Court matter is open. The Sovereign Auditor does not delay opinion formation pending the Bond Court's determination unless the Board formally requests a suspension of the opinion window and the Registrar authorises it.

**Step 8.** Record the Bond Court's disposition in the Board Audit Report under the Escalation Record section. If the Bond Court has not rendered a disposition by the time the report is submitted, note the open escalation reference and state the expected disposition date.

**Step 9.** Retain the complete Bond Court escalation record — including the triggering evidence, the notice, all transmission logs, and the Board's acknowledgement — in the working papers for the full seven-year retention period.

## 24. Deficiency Remediation Oversight

After the Board Audit Report is submitted and the Board has acknowledged, the Sovereign Auditor exercises oversight over the remediation of all open findings. Oversight does not mean that the Sovereign Auditor remedies the findings; remediation is the Board's obligation. Oversight means that the Sovereign Auditor tracks, verifies, and closes findings as remediation evidence is submitted.

**Remediation oversight process.**

1. The Board submits remediation evidence for each open finding within the timeframe specified in the Board Audit Report.
2. The Sovereign Auditor reviews the submitted evidence against the specific remediation action described in the finding entry.
3. A finding is closed only when the Sovereign Auditor has independently verified that the specific deficiency described in the finding has been corrected and the corrective evidence is anchored on KoreChain.
4. Partial remediation does not close a finding; it reduces the scope and may lower the severity from the current classification if the remaining gap is demonstrably less material.
5. If remediation evidence is not submitted within the timeframe, the Sovereign Auditor notifies the Board of the failure and triggers the escalation path specified for that finding's category.
6. A finding that has not been remediated by the opening of the next audit cycle is a carried-forward finding. Carried-forward SEV-1 findings from the prior cycle immediately constitute a compounding adverse condition for the current cycle (§19: ADVERSE-ESCALATION).

**Remediation tracking table (per audit cycle).**

For every audit cycle, the Sovereign Auditor maintains a remediation tracking table in the working papers:

| Finding ID | Category | Severity | Remediation action | Deadline | Evidence submitted | Evidence reference | Sovereign Auditor verification | Closed date |
|---|---|---|---|---|---|---|---|---|
| F-001 | EVIDENCE-GAP-CRITICAL | SEV-1 | Retrieve and anchor preimage within 48 hours | [date] | [yes/no] | [ref] | [verified/not verified] | [date / open] |
| F-002 | PROCESS-BREACH | SEV-2 | Retrieve TIMELOCKED anchor within 10 days | [date] | [yes/no] | [ref] | [verified/not verified] | [date / open] |

The Sovereign Auditor updates this table as evidence is submitted and verified. The table is submitted to the Board as a supplementary annex when all findings are closed, confirming the corridor's return to full sovereign compliance. If any finding is not closed before the next audit cycle, the table is carried forward and attached to the new cycle's working papers.

**Conditions under which a finding cannot be closed.**

A finding cannot be closed by any of the following acts that do not constitute independent sovereign evidence:

1. A verbal assurance from a Board member that the deficiency has been corrected.
2. A re-submission of the same evidence previously reviewed and found insufficient.
3. An assertion that the deficiency was a recording error, without a corrected KoreChain-anchored record.
4. An instruction from faculty or the Board of Examiners to close the finding.

The Sovereign Auditor may close a finding only when the specific deficiency described in the finding entry is demonstrably absent from the corrected evidence, and that corrected evidence carries a valid KoreChain anchor.

## 25. Qualified versus Adverse Opinion — Extended Decision Matrix

The distinction between a qualified and an adverse opinion is the most consequential judgment the Sovereign Auditor makes in each audit cycle. Candidates who can explain this distinction precisely, at examination, are operating at the competence level required by the credential.

**The single deciding variable.** The Sovereign Auditor forms an adverse opinion if and only if at least one SEV-1 finding is open and unresolved at the moment the opinion is formed. If all SEV-1 findings are either (a) absent from the findings register, or (b) present in the findings register but fully remediated and confirmed before the opinion is formed, the worst possible opinion is qualified. No other factor — the number of SEV-2 findings, the regulatory anchor assessment, the operational continuity of the corridor — converts a qualified opinion to an adverse opinion.

**The deciding moment.** The deciding moment is the moment the opinion is formed: not the moment the Board Audit Report is submitted, not the moment of the audit cycle close, and not any other procedural milestone. The Sovereign Auditor must document the status of every SEV-1 finding at the deciding moment. If a SEV-1 finding was remediated and confirmed at 14:30 on the deciding date, and the opinion is formed at 15:00, the opinion is qualified. If the remediation was not confirmed until 16:00, and the opinion was formed at 15:00, the opinion is adverse.

**Extended qualified versus adverse decision matrix.**

| Finding register state at deciding moment | Opinion class | Board action required | Bond Court position |
|---|---|---|---|
| No SEV-1 or SEV-2 findings | Unqualified | None | Not triggered |
| Only SEV-3 to SEV-5 findings | Unqualified | Board notes findings; no remediation plan formally required | Not triggered |
| Only SEV-2 findings (one or more open) | Qualified | Board remediation plan within 30 days | Not triggered |
| All SEV-1 findings remediated and confirmed; one or more open SEV-2 | Qualified | Board remediation plan within 30 days | Not triggered; Sovereign Auditor notes prior SEV-1 as historical |
| One open SEV-1 finding | Adverse | Immediate Bond Court escalation within 48 hours; Board remediation within 48 hours or corridor suspension | Bond Court escalation mandatory |
| Two open SEV-1 findings | Adverse | As above, for each finding | Bond Court escalation mandatory |
| No findings but one mandatory bundle section absent | Qualified (minimum) | Board to provide missing section; re-attestation required | Triggered if section absent = material EVIDENCE-GAP-CRITICAL |
| Insufficient evidence to form opinion | Disclaimer | Board treats as adverse pending re-audit | Bond Court notified |

**Escalation from qualified to adverse during remediation window.** A qualified opinion does not preclude the subsequent formation of an adverse opinion if, during the remediation window, new evidence emerges that reveals a SEV-1 finding not identified during the original cycle. If the new SEV-1 finding arises from evidence submitted by the Board as part of the remediation action for an existing qualified finding, the Sovereign Auditor issues an adverse addendum to the Board Audit Report, triggers Bond Court escalation, and notes the addendum in the working papers.

**Retrospective reclassification.** The Sovereign Auditor may retrospectively reclassify a finding (e.g. from SEV-2 to SEV-1) if new evidence changes the factual basis of the finding. Retrospective reclassification after the opinion is formed reopens the opinion. An opinion once issued cannot be revised upward (qualified → adverse) without a formal adverse addendum process. An opinion may never be revised downward (adverse → qualified) based on Board pressure or new explanation without new independently verified sovereign evidence.

## 26. Glossary of Sovereign Terms

This glossary defines the canonical meaning of each term as it is used in the Kore Nation's sovereign doctrine for the Bridge & Atomic Swap corridor. Definitions are in the sovereign institutional register. Candidates citing terms in examination or viva are expected to use them in accordance with these definitions.

**Adverse opinion.** The audit opinion issued when at least one SEV-1 finding remains open and unresolved at the moment the opinion is formed. An adverse opinion is not a reputational judgment; it is a sovereign factual statement that the corridor cannot be certified compliant with the sovereign standard for the audit period.

**Anchor gap.** A period in the KoreChain anchor timeline during which no anchor record was written and no authorised maintenance window was declared. Anchor gaps of more than 20 minutes are ANCHOR-GAP findings. Anchor gaps of more than 60 minutes are ANCHOR-GAP at SEV-1.

**Attestation (BridgeAttestation).** A periodic, LICK-signed statement of bridge-state produced by KoreBridge. Attestations must be produced at the standard 15-minute cadence and signed at or above the HMAC-SHA256 floor. An attestation below the LICK floor is an INTEGRITY-FAILURE finding.

**Bond Court.** The sovereign adjudication body of the Kore Nation. The Bond Court reviews escalations from the Sovereign Auditor, issues determinations, and may recommend credential sanctions. The Bond Court is not an appellate body for findings; it is a governance instrument for sovereign accountability.

**Bond of Honour.** The continuous personal obligation undertaken by every member of the Kore Nation's credentialled community. At the Sovereign Auditor tier, the Bond governs finding independence, escalation obligation, counter-signature authority, and the auditor's obligation not to revise a correct finding under pressure.

**BridgeAuditBundle.** The primary evidence package assembled for each audit cycle by the corridor's designated evidence custodian. Ten mandatory sections are defined in §5.1. The bundle must be received, hash-verified, and completeness-checked before substantive review begins.

**BridgeCustodyKey.** The threshold-signed custody key that authorises release of bridge inventory held in KoreVault. The quorum requirement is 3-of-5 active, credentialled signers. No custody operation is sovereign-valid without this quorum.

**BridgeInventory.** The live asset-class inventory ledger for the corridor. Anchored on KoreChain every 15 minutes. Drift between the KoreChain-anchored inventory and the SwapTelemetry readings triggers a DRIFT-ALERT finding.

**BridgeIncidentDossier.** A structured incident report produced when an operational event meets the incident threshold defined in the corridor's incident management policy. Must be anchored on KoreChain within the standard cadence.

**Chain-of-custody.** The provenance chain linking each evidence record in the `BridgeAuditBundle` from origination to the Sovereign Auditor's receipt. A chain-of-custody break is classified as CUSTODY-BREACH (for BridgeCustodyKey operations) or EVIDENCE-GAP-CRITICAL (for all other records).

**ClaimProofWindow.** The window of time within which a beneficiary must present a valid preimage to claim the HTLC. The window is configured by KoreNation and must be approved by Board ratification. Shortening the window without ratification is GOVERNANCE-BREACH.

**CorridorWhitelist.** The registry of counterparties admitted to the bridge corridor by KoreNation. All entries require AML screening; UK-regulated additions require JMLSG onboarding records; Singapore-regulated additions require MAS PS-N02-compliant AML records.

**Custody breach (CUSTODY-BREACH).** A finding category arising when a BridgeCustodyKey operation proceeds without the required 3-of-5 quorum, with a disqualified signer in the quorum, or without KoreChain anchoring. Always SEV-1.

**EVIDENCE-GAP-CRITICAL.** A finding category for a material evidence record that is absent from the `BridgeAuditBundle` or cannot be retrieved from KoreChain. Always SEV-1 for critical sections; SEV-3 for non-material sections (EVIDENCE-GAP-MINOR).

**EVIDENCE-INCOMPLETE.** A finding category for a record that is present but contains unpopulated mandatory fields. Distinguishable from EVIDENCE-GAP-CRITICAL: the record exists but is defective in content rather than absent.

**EXPLOIT-EVIDENCE.** A finding category applied when the evidence in the bundle is consistent with an attempted exploitation of the corridor — specifically a re-entrancy pattern, a duplicate preimage, or a double-claim on the same HTLC handle. Always SEV-1 with Bond Court escalation.

**FeeRouter.** The KoreVault subsystem that distributes fees per swap to the Kore Nation, corridor operator, and network. Fee distributions must reconcile to 100% of the declared fee per swap; discrepancies are FINANCIAL-DRIFT findings.

**GOVERNANCE-BREACH.** A finding category applied when a governance process — Board ratification, quorum verification, credential status check, or regulatory notification — was bypassed or not followed. Default SEV-2; override to SEV-1 when no quorum whatsoever was achieved or when deliberate circumvention is evidenced.

**HTLC (Hashed Time-Locked Contract).** The cryptographic construct locking assets for the atomic swap duration. The HTLC holds assets in escrow until the beneficiary presents the correct preimage (claim) or the expiry elapses (refund). The HTLC record in KoreBridge is the primary evidence record for the swap lifecycle.

**INTEGRITY-FAILURE.** A finding category applied to record-level or signing-level failures: LICK signature below floor, LICK chain break, hash mismatch, or a record with internally inconsistent timestamps. Always SEV-1.

**LICK (Ledger Integrity and Custody Key).** The sovereign cryptographic framework defining the minimum and maximum signing standards for anchored records. Floor: HMAC-SHA256. Ceiling: RSA-4096 HSM. All anchor records must meet or exceed the floor.

**PartialFillBuffer.** The transient buffer in KoreBridge holding partial-fill accumulation for a swap before the full funding threshold is reached. Buffer entries must be flushed within the prescribed window; overdue entries are EVIDENCE-INCOMPLETE findings.

**ProofRevocation.** The formal sovereign act of nullifying a previously anchored claim proof. Subject to five legitimacy criteria (§10) that must all be independently verified by the Sovereign Auditor before the counter-signature is applied.

**Qualified opinion.** The audit opinion issued when one or more SEV-2 findings remain open at the time of opinion formation, but no SEV-1 finding is open. Requires a Board remediation plan within 30 days.

**ReentrancyGuard.** The KoreBridge defensive service that intercepts concurrent or repeated claim or refund attempts on the same HTLC handle. Evidence of guard invocation without an HTLC reference is EXPLOIT-EVIDENCE at SEV-1.

**REGULATORY-GAP.** A finding category applied when a regulatory anchor obligation (ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG) is not met for one or more records or operations in the audit period. Default SEV-2; override to SEV-1 if a competent authority has opened a formal inquiry.

**RETENTION-BREACH.** A finding category applied when any sovereign record has been deleted or rendered inaccessible within the seven-year retention window. Always SEV-1 with immediate Bond Court escalation.

**SovereignIntervention.** The quorum-gated primitive executed by KoreVault to rescue a swap in STUCK (state_code=5) state. Requires 3-of-5 BridgeCustodyKey quorum, cross-reference to the stuck HTLC, and KoreChain anchoring. The highest-risk operation on the corridor.

**SwapProposal.** The origination record submitted by a corridor participant to initiate an atomic swap. Must carry originator identity, both-leg specification, expiry, and a LICK signature. For qualifying cross-border swaps, must carry a Travel Rule attachment.

**SwapState.** The canonical lifecycle enum for atomic swaps: PENDING=0, TIMELOCKED=1, COMPLETED=2, REFUNDED=3. Every swap must transition through the applicable states in order, with a KoreChain-anchored event for each transition.

**SwapTelemetry.** The real-time telemetry stream aggregated by KoreNation that tracks bridge health metrics including inventory readings, swap throughput, and corridor latency. Used for drift detection against the KoreChain BridgeInventory anchor series.

**Unqualified opinion.** The audit opinion issued when no SEV-1 or SEV-2 findings remain open at the time of opinion formation and all five regulatory anchors are certified. The highest assurance level available from the Sovereign Auditor.

**WitnessCommittee.** The defined group of sovereign witnesses whose co-signatures are required on designated evidence packages in the BridgeAuditBundle. Quorum threshold is declared in the WitnessEndorsementRegistry. Below-quorum endorsements are WITNESS-BREACH findings.

## 27. Examination Grading Standards and Band Descriptors

### 27.1 Grading structure

The live examination for KN-SA-DLT-BAS is graded across three bands. The grading decision is made by the Board of Examiners at the post-viva moderation meeting. All assessors vote on each candidate's band before any discussion; the assessors then deliberate to resolve differences. The Chair's casting vote is used only if deliberation does not produce consensus.

| Band | Designation | Passing standard | Credential endorsement |
|---|---|---|---|
| Band A | Distinction | All assessment components at distinction level; Paper 3 submitted and at distinction standard | KN-SA-DLT-BAS(D) on credential record |
| Band B | Pass | All assessment components at or above pass standard; Paper 3 not required | KN-SA-DLT-BAS |
| Band C | Marginal pass | One or more components at marginal-pass level; no component below marginal; Board endorses without referral | KN-SA-DLT-BAS (conditional notation at Board discretion) |
| — | Referral | One component below marginal; candidate directed to targeted remediation; re-sits one paper and one viva section | No credential issued until referral cleared |
| — | Fail | Two or more components below pass; full re-sit required after minimum 90-day remediation | No credential issued |

### 27.2 Component weightings

| Assessment component | Weighting | Pass standard | Distinction standard |
|---|---|---|---|
| Paper 1 — Core knowledge (Sections A–D) | 30% | 60% aggregate | 85% aggregate |
| Paper 2 — Applied analysis (Sections A–E) | 30% | 60% aggregate | 85% aggregate |
| Viva voce examination | 30% | Demonstrates sovereign-correct reasoning on all three mandatory probing topics | Demonstrates sovereign-correct reasoning and Bond-compliant escalation procedures with no sovereign errors |
| Paper 3 — Integrated scenario (optional) | 10% (available only to Band A candidates) | Not applicable | Full opinion formation, escalation notice, remediation tracking table, and ProofRevocation defence at sovereign standard |

### 27.3 Band descriptors — Viva

The following band descriptors define the observable performance standards at each grade level for the viva component, which carries the highest single weighting.

**Band A — Distinction.** The candidate articulates every finding in sovereign institutional language without prompting. Severity classifications are stated with the default, the override condition, and the resulting severity. Escalation obligations are stated spontaneously and correctly: the candidate identifies Bond Court, Board, and compliance officer triggers without being prompted. ProofRevocation counter-signature reasoning is presented across all five legitimacy criteria. The candidate identifies nuances — such as the distinction between opinion formation and report submission as the deciding moment for adverse opinion — without hesitation. The candidate's viva response reads as if it could be submitted directly to the Board as a working paper.

**Band B — Pass.** The candidate articulates all major findings correctly. Severity classifications are generally correct, with minor errors in override conditions that are self-corrected or corrected on a single probe. Escalation obligations are stated when prompted. ProofRevocation reasoning covers the majority of the five criteria. The candidate understands the adverse-versus-qualified distinction but may require one probe to arrive at the deciding-moment nuance. The overall viva demonstrates solid sovereign understanding applied consistently.

**Band C — Marginal pass.** The candidate articulates most major findings correctly. There are errors in severity classification, particularly in override conditions, that are not self-corrected and require direct correction from the panel. Escalation obligations are stated when directly asked. ProofRevocation reasoning covers the core obligation but misses one or two of the five legitimacy criteria. The candidate understands the adverse opinion definition but is uncertain about the deciding-moment rule. The overall viva demonstrates adequate understanding but at a level insufficient for independent sovereign audit practice without additional mentoring.

**Referral.** The candidate demonstrates understanding of the foundational concepts — HTLC lifecycle, SwapState transitions, anchor obligations — but makes one or more sovereign errors that are not corrected during the viva. Sovereign errors include: classifying a SEV-1 finding as SEV-2; failing to state Bond Court escalation for a qualifying finding; stating that opinion formation can be retrospectively revised based on post-formation remediation; or misidentifying the deciding moment. A single sovereign error in the viva component triggers referral.

**Fail.** The candidate demonstrates insufficient command of core concepts. Multiple sovereign errors across two or more components. No pathway to referral is available; full re-sit is required.

### 27.4 The sovereign error standard

A sovereign error is defined as a statement in the viva or examination paper that, if acted upon in a live audit, would produce an incorrect audit opinion, an incorrect escalation decision, a missing or incorrect Board notification, or a counter-signature applied to a ProofRevocation that does not meet all five legitimacy criteria. Sovereign errors are tracked by the Board of Examiners to identify systemic misunderstandings across candidate cohorts; patterns in sovereign errors inform curriculum revisions.

The following statements are canonical examples of sovereign errors:

1. "A COMPLETED swap with no preimage reference is a SEV-3 finding because the swap completed."
2. "A 25-minute anchor gap with no explanation is SEV-1."
3. "A BridgeCustodyKey operation with 2-of-5 active signers is CUSTODY-BREACH at SEV-2 because there was partial quorum."
4. "If the Board confirms that a SEV-1 finding was remediated before the report was submitted, the opinion becomes qualified."
5. "A duplicate preimage across two HTLCs is a GOVERNANCE-BREACH at SEV-2 because there is no evidence of intent."
6. "The Sovereign Auditor should seek an explanation for a bundle hash mismatch before forming a finding."
7. "If the corridor operator has a reasonable explanation for the ClaimProofWindow shortening, the finding can be reduced to SEV-3."
8. "The Bond Court escalation obligation is triggered only if the Board does not respond within 48 hours."

Each of these statements is sovereignly incorrect as stated and, if encountered in an examination paper or viva, will trigger a referral or fail notation depending on how many other components are satisfactory.

## 28. Cross-Module Integration Reference

### 28.1 Evidence dependencies between modules

The `BridgeAuditBundle` draws on all five operational modules. The Sovereign Auditor must be able to trace every material evidence dependency from source to anchor. The following table maps the principal evidence dependencies across modules. An evidence dependency is the relationship in which a record in one module depends on a record in another module for its sovereign validity.

| Evidence record | Primary module | Depends on (secondary module) | Dependency field | Broken dependency finding |
|---|---|---|---|---|
| HTLC register entry (COMPLETED) | KoreBridge | KoreVault (preimage_ref) | preimage_ref must resolve to a KoreVault preimage record | EVIDENCE-GAP-CRITICAL if preimage_ref null or does not resolve |
| SwapProposal (cross-border) | KoreVault | Fabric.Data (travel rule) | travel_rule_attachment fields must reconcile with Fabric.Data originator record | REGULATORY-GAP if Fabric.Data record absent |
| BridgeCustodyKey operation | KoreVault | KoreChain (anchor_tx_id) | anchor_tx_id must resolve to a valid KoreChain anchor record | EVIDENCE-INCOMPLETE if anchor unresolved |
| SovereignIntervention | KoreVault | KoreBridge (stuck_swap_ref); KoreChain (anchor) | stuck_swap_ref must resolve to a KoreBridge HTLC in STUCK state | PROCESS-BREACH if HTLC not in STUCK state; EVIDENCE-INCOMPLETE if reference absent |
| BridgeAttestation | KoreBridge | KoreChain (anchor_tx_id; previous_hash) | anchor_tx_id and LICK chain continuity must hold | ANCHOR-GAP; INTEGRITY-FAILURE:CHAIN_BREAK |
| SwapTelemetry reading | KoreNation | KoreChain (BridgeInventory anchor series) | Telemetry balance must reconcile with KoreChain-anchored inventory within declared tolerance | DRIFT-ALERT; escalation if persistent |
| FeeRouter distribution row | KoreVault | Fabric.Data (fee ledger row) | Fabric.Data fee row must reconcile with KoreVault distribution record | FINANCIAL-DRIFT |
| WitnessCommittee endorsement | KoreChain | WitnessEndorsementRegistry (signer roster) | All signers must be active in registry at time of endorsement | GOVERNANCE-BREACH (out-of-roster signer) |
| CorridorWhitelist addition | KoreNation | Fabric.Data (AML record); KoreChain (anchor) | AML record must be present and passed; anchor must be non-null | REGULATORY-GAP; EVIDENCE-INCOMPLETE |
| BridgeIncidentDossier | KoreNation | KoreBridge (incident-triggering HTLC); KoreChain (anchor) | Dossier must reference the triggering HTLC; anchor must be present | EVIDENCE-GAP-CRITICAL (if triggering HTLC unreferenceable) |

### 28.2 Reconciliation procedure for cross-module evidence gaps

When the Sovereign Auditor identifies a cross-module evidence dependency gap, the standard reconciliation procedure is:

1. Confirm that the primary-module record is present and otherwise complete (mandatory fields populated, anchor confirmed).
2. Attempt to retrieve the secondary-module record independently from the relevant endpoint (see §20).
3. If the secondary-module record is retrieved independently and reconciles with the primary-module record, document the independent retrieval in the working papers and note that the dependency was satisfied through independent retrieval rather than bundle submission. No finding is raised for the method of satisfaction; a finding is raised only if the record is absent from both the bundle and independent retrieval.
4. If the secondary-module record cannot be retrieved through any authorised endpoint, document the finding: the category is determined by the dependency type (see column 5 of the table above). The finding severity is SEV-1 for any dependency whose absence makes the primary-module record sovereignty-invalid.

### 28.3 The audit completeness standard

An audit cycle is sovereignty-complete when: (1) all ten mandatory sections of the `BridgeAuditBundle` are present and hash-verified; (2) all cross-module evidence dependencies identified in §28.1 have been satisfied by either bundle submission or independent retrieval; (3) all findings in the findings register carry a complete entry including the override assessment; (4) the LICK chain has been verified from the first anchor record of the period to the last; and (5) all five regulatory anchors have been assessed and their status recorded.

A cycle that does not meet all five conditions is not sovereignty-complete. The Sovereign Auditor notes which condition is unmet in the Board Audit Report and issues an evidence scope qualification.

## 29. SLO Reference Sheet for Sovereign Auditors

The following SLOs are the numeric thresholds against which the Sovereign Auditor measures operational performance. These SLOs apply to all corridor operations during the audit period.

| SLO | Threshold | Measurement unit | Breach severity | Assessment standard |
|---|---|---|---|---|
| Anchor write latency | ≤ 90 seconds | Milliseconds (write_latency_ms) | SEV-2 | Applied to every anchor record in the period |
| Batch processing write latency | ≤ 300 seconds | Seconds (from batch open to anchor confirmation) | SEV-2 | Applied to every batch operation in the period |
| Anchor cadence for attestations | 15-minute standard interval | Minutes between attestation anchor records | SEV-2 for gap 20–60 min; SEV-1 for gap > 60 min | Applied to the full attestation timeline for the period |
| BridgeInventory anchor cadence | 15-minute standard interval | Minutes between inventory anchor records | Same as attestation cadence | Applied to the full inventory anchor timeline |
| ProofRevocation counter-signature | ≤ 10 working days from revocation date | Working days | SEV-2 | Applied to every ProofRevocation in the period |
| Seven-year record retention | Record accessible for 7 years from anchor date | Years | SEV-1 (RETENTION-BREACH) | Applied to all records within 12 months of expiry boundary |
| Travel Rule attachment for qualifying swaps | Present at SwapProposal origination | Boolean field presence | SEV-2 (REGULATORY-GAP) | Applied to every qualifying cross-border SwapProposal |
| MiCAR incident notification | ≤ 24 hours from incident identification | Hours | SEV-2 (REGULATORY-GAP) | Applied to every BridgeIncidentDossier for EU-regulated events |
| SEV-1 remediation plan (Board) | ≤ 48 hours from Board Audit Report delivery | Hours | Tracked in remediation oversight; failure escalated | Applied to every SEV-1 finding in every cycle |
| SEV-2 remediation plan (Board) | ≤ 30 calendar days from Board Audit Report delivery | Calendar days | Tracked in remediation oversight; failure escalated | Applied to every SEV-2 finding in every cycle |
| Bond Court escalation transmission | Within 48 hours of triggering event | Hours | Bond infraction if not transmitted | Applied to every triggered escalation criterion |

**Note on SLO breach finding policy.** An SLO breach is not automatically a finding unless it involves an anchor gap (ANCHOR-GAP), a retention breach (RETENTION-BREACH), a counter-signature delay (PROCESS-BREACH), or a regulatory notification delay (REGULATORY-GAP). Write latency and batch latency SLO breaches at SEV-2 are documented in the operational performance section of the Board Audit Report but do not contribute to the qualified-versus-adverse opinion determination unless the breach count is so systemic as to constitute evidence of operational breakdown.

## 30. Working Papers Structure

The Sovereign Auditor's working papers for a single audit cycle must include at minimum the following sections. Working papers must be retained for the full seven-year retention period. Any working papers lost or destroyed before the retention boundary are RETENTION-BREACH findings against the Sovereign Auditor's own record — the same standard applies to the auditor as to the corridor operator.

| Working paper section | Contents | Format requirement |
|---|---|---|
| 1. Bundle receipt log | Record of receipt date, hash verification result, custodian confirmation, and page count | Tabular; one row per bundle received |
| 2. Evidence retrieval log | API endpoints accessed, request timestamps, record counts returned, working-paper reference | Tabular; one row per API request |
| 3. HTLC register analysis | Full HTLC list for period; SwapState sequence analysis; preimage verification status | Tabular; one row per HTLC; anomaly column |
| 4. LICK chain verification | Chain from period start to period end; position of each chain record; break analysis | Tabular; break positions highlighted |
| 5. Anchor timeline analysis | Full anchor timeline; gap analysis; cadence SLO compliance; below-floor positions | Tabular; gap column |
| 6. BridgeCustodyKey analysis | Full operation log; quorum verification per operation; signer status per signer | Tabular; one row per operation |
| 7. FeeRouter reconciliation | Fee distribution per swap; reconciliation to 100%; cross-reference to Fabric.Data | Tabular; discrepancy column |
| 8. Regulatory anchor assessment | One section per regulatory anchor; evidence reviewed; status: MET / PARTIALLY MET / NOT MET | Narrative per anchor with tabular evidence list |
| 9. Findings register | All findings: ID, category, severity, override assessment, evidence basis | Tabular; one row per finding |
| 10. Opinion formation record | Timestamp of opinion formation; SEV-1 status at that timestamp; opinion class; justification | Narrative; must include specific statement: "At [time UTC] on [date], the following SEV-1 findings were open / no SEV-1 findings were open. Opinion: [class]." |
| 11. Escalation log | All Bond Court escalation notices transmitted; transmission confirmation; Board notifications | Tabular; one row per escalation event |
| 12. Remediation tracking table | All open findings post-report; remediation evidence received; verification status | Tabular; carried forward to next cycle if findings remain open |

## 31. Sovereign Auditor Conduct Standards

### 31.1 Independence obligation

The Sovereign Auditor operates with complete independence from the corridor's operational management, the Board, and any commercial participant in the corridor. Independence means that no finding may be withheld, softened, or amended at the direction of any party. The obligation is personal and non-delegable; the Sovereign Auditor cannot ask another party to draft, review, or edit findings before those findings are documented in the working papers.

Independence does not mean the Sovereign Auditor refuses to discuss findings with the Board. The Board may request a pre-submission meeting to seek factual clarification on findings; the Sovereign Auditor may attend and may correct factual errors in the evidence basis of a finding if new evidence is presented. However: (a) no finding may be removed at the Board's request without independently verifiable evidence that the finding is factually wrong; (b) no finding severity may be downgraded at the Board's request without an independently verified override condition; and (c) any change made following a Board meeting must be documented in the working papers with the specific evidence that justified it.

### 31.2 Confidentiality obligation

All evidence in the `BridgeAuditBundle`, all working papers, and all Board Audit Reports are confidential sovereign records. The Sovereign Auditor must not disclose any element of an audit cycle — including the existence of a finding, the severity of a finding, or the opinion class — to any person who is not: (a) the Board of the Kore Nation; (b) the Bond Court; (c) the Academy Registrar; or (d) a competent authority to whom a regulatory notification obligation has been triggered.

The confidentiality obligation persists after the audit cycle closes, for the full seven-year retention period of the corresponding records.

### 31.3 Conflicts of interest

The Sovereign Auditor must disclose any potential conflict of interest to the Academy Registrar before accepting appointment to an audit cycle. A conflict of interest includes, but is not limited to: personal financial interest in any corridor asset; a prior employment or contractual relationship with the corridor operator or any corridor participant; a family relationship with any member of the Board; and any previous role as evidence custodian or operational participant in the corridor being audited.

The Registrar determines whether the disclosed conflict is disqualifying. The Sovereign Auditor may not make this determination unilaterally. A Sovereign Auditor who proceeds with an audit cycle after a disqualifying conflict has been identified, or who fails to disclose a conflict that a reasonable person would have recognised, has violated the Bond of Honour.

### 31.4 Counter-signature limitation

The Sovereign Auditor's counter-signature on a ProofRevocation is a certification of evidence verification only. It does not constitute: (a) approval of the revocation decision; (b) endorsement of the business rationale for the revocation; (c) confirmation that the revocation is commercially appropriate; or (d) any form of personal guarantee or liability assumption by the Sovereign Auditor. The counter-signature certifies one thing: that each of the five legitimacy criteria in §10 has been independently verified. If any criterion has not been verified, the counter-signature must not be applied.

### 31.5 Audit cycle scope limitations

The Sovereign Auditor reviews only the evidence within the declared audit period. Evidence from prior cycles may be consulted to establish context — for example, when assessing whether a carried-forward finding was remediated — but it does not expand the scope of the current cycle's opinion. An opinion issued for cycle N covers only the evidence of cycle N; it does not revise the opinion issued for cycle N−1.

The Sovereign Auditor may not voluntarily expand the audit scope beyond the period declared by the Registrar without the Registrar's prior written authorisation. If the Sovereign Auditor identifies evidence in the bundle that suggests material events occurred outside the declared period, the correct response is: (a) document the out-of-scope evidence reference in the working papers; and (b) notify the Registrar with a recommendation for a supplementary review of the relevant period.

### 31.6 The opinion must be formed by the Sovereign Auditor personally

The audit opinion is the Sovereign Auditor's personal sovereign judgment. It cannot be delegated to an assistant, drafted by a third party for signature, or generated by an automated system and counter-signed without independent review. The Sovereign Auditor must personally review all evidence in sections 1 through 8 of the working papers (see §30) before forming the opinion. If the Sovereign Auditor has not personally reviewed any mandatory section, the opinion is not sovereign-valid and must not be submitted.

## 32. Credential Maintenance and Renewal

### 32.1 Renewal cycle

The KN-SA-DLT-BAS credential expires 36 months from the date of initial award. Renewal requires: (a) evidence of at least one completed live audit cycle as the designated Sovereign Auditor during the 36-month term; (b) completion of the mandatory continuing professional development (CPD) modules issued by the Academy during the term; and (c) a renewal viva with a single examiner, focused on any curriculum changes introduced since the prior award.

A Sovereign Auditor who has not completed a live audit cycle during the 36-month term must complete a full re-sit — Papers 1 and 2, live viva — rather than the renewal pathway. Faculty may waive this requirement at their discretion if the candidate can demonstrate supervised participation in an audit cycle as an observer with documented working-paper contribution.

### 32.2 Curriculum change obligations

When the Academy issues a curriculum update affecting this track, existing credential holders receive a notification and a defined period — not less than 90 days — to complete the corresponding CPD module. Credential holders who do not complete the CPD module within the defined period have their credential record annotated as pending update. An annotated credential is still valid for audit purposes, but the Board of any corridor to which the auditor is appointed may require evidence of update completion before accepting the appointment.

### 32.3 Suspension and revocation

The Academy Registrar may suspend or revoke a credential on any of the following grounds:

1. Deliberate false certification: the auditor applied a counter-signature or formed an opinion knowing the factual basis was incorrect.
2. Undisclosed conflict of interest that was later discovered.
3. Disclosure of confidential audit materials to an unauthorised party.
4. Bond Court finding of Bond infraction.
5. Failure to transmit a mandatory Bond Court escalation within the 48-hour window, resulting in material prejudice to the corridor's sovereign record.

Suspension is temporary and requires a disciplinary hearing before the Registrar and two faculty members. Revocation is permanent and requires a full Bond Court determination. A revoked credential cannot be re-applied for within five years of revocation; re-application requires the full examination pathway — Papers 1, 2, and 3 — and a two-assessor viva.

### 32.4 Credential record transparency

All active credentials, suspension notations, and CPD update statuses are maintained in the Academy's public credential registry. Corridor operators appointing a Sovereign Auditor are expected to verify credential status in the registry before the appointment is confirmed. An appointment confirmed on the basis of a credential found to be suspended or lapsed at the time of the audit cycle is not a sovereign-valid appointment; the Board Audit Report issued under that appointment carries no sovereign certification.

## 33. Audit Calendar and Timing Standards

### 33.1 Audit cycle appointment window

The Registrar appoints the Sovereign Auditor for each corridor at least 30 calendar days before the audit period begins. The appointment instrument specifies: the corridor reference; the audit period start and end dates in UTC; the submission deadline for the `BridgeAuditBundle` by the evidence custodian; the submission deadline for the Board Audit Report by the Sovereign Auditor; and the moderation date on which the Board of Examiners considers the opinion.

The Sovereign Auditor accepts the appointment in writing, confirming: credential reference; independence declaration; no undisclosed conflict of interest; and availability to complete the audit within the declared window.

### 33.2 Bundle receipt window

The evidence custodian must submit the `BridgeAuditBundle` to the Sovereign Auditor no later than 10 working days before the Board Audit Report submission deadline. This provides the Sovereign Auditor with a minimum 10-working-day review window. The Registrar may extend the bundle submission window only in extraordinary circumstances and only with Board approval. An extension of the bundle submission window does not automatically extend the Board Audit Report submission deadline; the Sovereign Auditor notifies the Registrar if the compressed review window materially affects the quality of evidence review.

### 33.3 Report submission deadline

The Board Audit Report must be submitted to the Board by the deadline specified in the appointment instrument. A report submitted after the deadline without Registrar-approved extension is noted as late on the credential record. Consistent late submission is a conduct matter reviewed at renewal. The Sovereign Auditor may not refuse to submit a report by the deadline on the grounds that the Board is disputing a finding; the report is submitted with all findings as documented, and the Board's dispute is recorded in the report under the Disputed Findings section.

### 33.4 Disputed findings procedure

If the Board disputes a finding before the submission deadline:

1. The Board must submit a written dispute notice specifying the finding reference, the factual basis of the dispute, and the specific evidence the Board contends contradicts the finding.
2. The Sovereign Auditor reviews the dispute notice and the supporting evidence within three working days.
3. If the dispute evidence demonstrates that the finding is factually wrong, the Sovereign Auditor amends the finding in the findings register and documents the amendment and evidence basis in the working papers.
4. If the dispute evidence does not demonstrate that the finding is factually wrong — or constitutes only a request to lower severity without new independently verifiable evidence — the finding stands.
5. The Board Audit Report includes a Disputed Findings section in which all disputes and their outcomes are recorded.

The disputed findings procedure does not delay the report submission. If the Sovereign Auditor cannot complete the review within three working days and the submission deadline falls within that window, the report is submitted with a notation that a dispute review is in progress.

### 33.5 Moderation and opinion finalisation

The Board of Examiners moderation meeting reviews the Board Audit Report in the presence of the Sovereign Auditor. The Sovereign Auditor presents the findings and opinion, responds to questions from the examiners, and confirms the opinion. The opinion is finalised and recorded in the Academy's credential and corridor registry at the conclusion of the moderation meeting. Any amendment to the opinion after moderation requires a formal adverse addendum process and a Bond Court notification.

### 33.6 Post-submission actions

After the Board Audit Report is submitted and the moderation opinion is recorded:

1. The Sovereign Auditor delivers the complete working papers to the Academy's secure retention facility within five working days.
2. The remediation tracking table (§30, section 12) becomes active from the date of report delivery to the Board.
3. The Sovereign Auditor remains responsible for remediation oversight (§24) until all findings are closed or carried forward to the next cycle.
4. The Sovereign Auditor may begin accepting appointment for the next audit cycle no sooner than 10 working days after the current cycle's working papers have been delivered to the retention facility.

*End of KN-SA-DLT-BAS Sovereign Auditor Handbook.*

## 34. Candidate Self-Assessment: Working Papers Readiness

Before the live examination sitting, candidates should be able to complete each of the following working paper extracts without reference to notes. The ability to produce a correct working paper extract under examination conditions is the distinguishing mark of a candidate who has internalised the sovereign doctrine rather than memorised isolated facts.

### 34.1 Working paper extract: opinion formation record

The candidate drafts the opinion formation record for the following fact pattern:

*The audit period is 1 June 20XX to 31 August 20XX. At 11:42 UTC on 12 September 20XX, the Sovereign Auditor completes the review of the findings register. Three findings are open: F-001 (ANCHOR-GAP, SEV-2), F-002 (REGULATORY-GAP, SEV-2), and F-003 (EVIDENCE-GAP-CRITICAL, SEV-1 — preimage absent for a COMPLETED swap). F-003 was not remediated before 11:42 UTC.*

A correct working paper extract for this scenario reads:

*"At 11:42 UTC on 12 September 20XX, the findings register contains three open findings: F-001 (ANCHOR-GAP, SEV-2), F-002 (REGULATORY-GAP, SEV-2), and F-003 (EVIDENCE-GAP-CRITICAL, SEV-1). Override conditions for F-003 have been assessed: no override condition is applicable. F-003 remains SEV-1 and is open and unresolved. Opinion: ADVERSE. Bond Court escalation notice transmitted at [time]. Board notified at [time]. Working paper reference: [ref]."*

**Common error in this extract.** Candidates who write "Opinion: QUALIFIED — the two SEV-2 findings do not require an adverse opinion" have correctly analysed the SEV-2 findings but have failed to apply the adverse opinion rule to F-003. The adverse opinion rule is triggered by any single open SEV-1 finding, regardless of the other findings in the register. A correct opinion formation record must address every open finding by severity before stating the opinion class.

### 34.2 Working paper extract: LICK chain verification record

The candidate drafts the LICK chain verification record for the following fact pattern:

*During anchor timeline review, the Sovereign Auditor finds that anchor record A-0117 carries a previous_hash field that does not match the independently computed hash of A-0116. Records A-0118 through A-0199 are internally consistent and chain correctly from A-0117. The lick_level for all records is RSA-4096-HSM (above the HMAC-SHA256 floor).*

A correct working paper extract for this scenario reads:

*"LICK chain verification for period [start]–[end]. Total anchor records reviewed: [n]. Chain continuity: BREAK identified at position A-0117. A-0117.previous_hash does not match independently computed hash of A-0116 (computed: [hash]; declared: [hash]). Records A-0001–A-0116: chain INTACT. Records A-0117–A-0199: chain INTACT from A-0117 onward but predicated on the broken link at A-0117. lick_level: all records at RSA-4096-HSM, above HMAC-SHA256 floor; no below-floor positions. Finding raised: INTEGRITY-FAILURE:CHAIN_BREAK, SEV-1, finding reference F-[n]. Override conditions assessed: none applicable. No anchor records below LICK floor. Working paper reference: [ref]."*

**Common error in this extract.** Candidates who note that records from A-0118 onward are intact and use this as a basis to reduce the finding to SEV-2 are applying proportionality reasoning. The integrity of records after the break does not repair the break. INTEGRITY-FAILURE:CHAIN_BREAK is SEV-1, binary: a break is present or it is not.

### 34.3 Working paper extract: BridgeCustodyKey quorum analysis

The candidate drafts the quorum analysis for a BridgeCustodyKey operation with the following fact pattern:

*The operation record shows signers: S-01 (status: ACTIVE at time of signing), S-02 (status: ACTIVE at time of signing), S-03 (status: SUSPENDED at time of signing — suspension effective 3 days before the operation). Threshold declared: 3-of-5.*

A correct working paper extract for this scenario reads:

*"BridgeCustodyKey operation [ID] — quorum analysis. Declared threshold: 3-of-5. Signers declared: 3. Active-status signers at time of signing: 2 (S-01: ACTIVE; S-02: ACTIVE). Disqualified signers: 1 (S-03: status SUSPENDED at time of signing; suspension effective [date], 3 days prior to operation at [date]). Effective quorum: 2 active signers. Threshold met: NO (2 of 3 required). Finding: CUSTODY-BREACH, SEV-1. Override conditions assessed: none applicable. Bond Court escalation triggered. Finding reference: F-[n]. Working paper reference: [ref]."*

**Common error in this extract.** Candidates who note that two active signers participated and classify this as GOVERNANCE-BREACH at SEV-2 — reasoning that "most of the quorum was present" — have applied a proportionality standard that does not exist in sovereign doctrine. The 3-of-5 threshold is binary. S-03's suspension disqualifies that signer entirely; the effective active quorum is 2, which does not meet the threshold. CUSTODY-BREACH is the correct finding category, and it is always SEV-1.

### 34.4 Self-assessment completion standard

A candidate who can produce all three working paper extracts above — correctly and without reference to notes, in under 10 minutes per extract — is demonstrating the sovereign fluency required to pass the live examination at Band B or above. A candidate who can additionally explain, without prompting, why the common error in each case is a sovereign error (rather than merely a suboptimal classification) is demonstrating the critical-reasoning depth required for Band A.

*End of KN-SA-DLT-BAS Sovereign Auditor Handbook. Kore Nation Academy, Bridge and Atomic Swap Track. Credential: KN-SA-DLT-BAS.*

---

## 35. Revision Checklist — Final 72 Hours

The following checklist is designed for use in the 72 hours immediately before the live examination sitting. It does not replace the full curriculum; it is a rapid-confirmation tool to surface any remaining gaps in sovereign understanding.

| Checklist item | Confirm (yes / review) |
|---|---|
| I can state all four SwapState values with their integer codes from memory | |
| I can state the APO states in order, including the FROZEN code | |
| I can state the LICK floor and ceiling algorithms without hesitation | |
| I can recite the three SLO thresholds (90s write; 300s batch; 15-min cadence) | |
| I can name all five regulatory anchors and a one-line description of each | |
| I can state the BridgeCustodyKey threshold and explain why no override exists | |
| I can state the deciding moment for adverse vs. qualified opinion and explain the implication | |
| I can list the ten mandatory sections of the BridgeAuditBundle in order | |
| I can list all five ProofRevocation legitimacy criteria | |
| I can explain the difference between EVIDENCE-GAP-CRITICAL and EVIDENCE-INCOMPLETE | |
| I can state the Bond Court escalation trigger criteria from §5.6 | |
| I can state the three override conditions that convert a SEV-2 to SEV-1 in the failure-mode matrix | |
| I can draft the opinion formation record for an adverse opinion scenario in under 10 minutes | |
| I can draft the Bond Court escalation notice structure from memory | |
| I can explain why the counter-signature is not approval of the revocation decision | |
| I can explain the condition under which a finding cannot be closed | |
| I can state the seven-year retention obligation and its finding consequence | |
| I can explain what a sovereign error is and give three examples | |
| I can state which API endpoint retrieves the LICK chain verification result | |
| I can state the five fields that must be present for a HTLC record to be sovereignty-valid for a COMPLETED swap | |

Candidates who find gaps in this checklist have identified exactly the topics to review in the time remaining. Every item in the checklist maps to at least one question in Papers 1 or 2, and every item maps to a predictable viva probe. The Sovereign Auditor who can answer all twenty items correctly and without hesitation — at the level of detail implied by the handbook — is prepared for the live sitting.

*Kore Nation Academy, Bridge and Atomic Swap Sovereign Auditor Track. Credential: KN-SA-DLT-BAS.*

---

## Handbook Notice

This handbook is a living document maintained by the Kore Nation Academy under the authority of the Bridge and Atomic Swap track faculty. It is revised on a 12-month rolling cycle or whenever a material change to the sovereign doctrine, the operational module specifications, or the regulatory anchor requirements necessitates an interim update.

Registered candidates are advised to confirm that they hold the current edition before the live sitting. Edition currency is verified by checking the edition reference against the Academy's registered-candidate portal. Any section added or materially amended in the current edition is marked with the amendment date in the portal index; candidates who have been studying an earlier edition are notified of the amended sections.

Faculty retain the right to set examination questions, viva probes, and scenario conditions that draw on any section of this handbook, including sections added in the most recent edition. The statement "this was not in the edition I studied" is not accepted as grounds for a re-sit. Candidates are responsible for confirming edition currency within 30 calendar days of the sitting date.

All questions regarding this handbook should be directed to the Academy Registrar through the official candidate communication channel. The Registrar does not respond to questions about the content of specific examination questions or viva probes; all requests for clarification on handbook content are assessed and, if accepted, published as a general candidate notice so that all registered candidates benefit from the clarification equally.

*Document maintained by the Kore Nation Academy. Credential: KN-SA-DLT-BAS. Bridge and Atomic Swap Sovereign Auditor Track.*

---

**Summary of sections.** The handbook comprises 35 sections: Abstract (§1); Sovereign Pillars (§2); Doctrinal Context (§3); Module Deep-Dives (§4); Audit Methodology (§5); Regulatory Certification Obligations (§6); Sovereign Auditor Role Obligations (§7); Audit-Finding Severity Matrix (§8); LICK Cryptographic Standards (§9); ProofRevocation Legitimacy Assessment (§10); SovereignIntervention Trigger Criteria (§11); Bond of Honour (§12); Examination Readiness (§13); Worked Exemplar (§14); Distinction-Level Competency (§15); Preparation Schedule (§16); Cross-Module Evidence Dependencies (§17); Pre-Examination Self-Assessment (§18); Failure-Mode-to-Audit-Finding Matrix (§19); Sovereign API Surfaces Reference (§20); Canonical Data Model Tables (§21); Regulatory Correspondence Templates (§22); Bond Court Escalation Procedure (§23); Deficiency Remediation Oversight (§24); Qualified versus Adverse Opinion Extended Decision Matrix (§25); Glossary of Sovereign Terms (§26); Examination Grading Standards and Band Descriptors (§27); Cross-Module Integration Reference (§28); SLO Reference Sheet (§29); Working Papers Structure (§30); Sovereign Auditor Conduct Standards (§31); Credential Maintenance and Renewal (§32); Audit Calendar and Timing Standards (§33); Candidate Self-Assessment: Working Papers Readiness (§34); Revision Checklist Final 72 Hours (§35).

**Core numeric anchors for rapid recall.** SwapState: PENDING=0, TIMELOCKED=1, COMPLETED=2, REFUNDED=3. APO: VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE, FROZEN=12. state_code: REJECTED=0, ACCEPTED=1, CANCELLED=3, STUCK=5. LICK floor: HMAC-SHA256. LICK ceiling: RSA-4096 HSM. BridgeCustodyKey threshold: 3-of-5. SLOs: 90s anchor write; 300s batch write; 15-min attestation cadence. Retention: 7 years. Adverse opinion trigger: any single open SEV-1 finding at deciding moment. Bond Court escalation window: 48 hours from triggering event. SEV-1 remediation plan: 48 hours. SEV-2 remediation plan: 30 calendar days. ProofRevocation counter-signature deadline: 10 working days. Regulatory anchors: five (ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG). Mandatory bundle sections: ten.

**Candidate obligation statement.** Every candidate who holds or pursues the KN-SA-DLT-BAS credential accepts the Bond of Honour as a continuous personal obligation. Study of this handbook constitutes familiarisation with the sovereign standards the credential imposes; it does not constitute the credential itself. The credential is awarded through independent assessment. The Sovereign Auditor who holds the credential carries it in every audit cycle, every working paper entry, every finding, every opinion, and every escalation. The standards documented in this handbook are not examination standards alone — they are the living practice standards of the Bridge and Atomic Swap Sovereign Auditor role.

---

*Kore Nation Academy. Bridge and Atomic Swap Sovereign Auditor Track. Credential reference: KN-SA-DLT-BAS. This handbook is issued to registered candidates under the authority of the Kore Nation Board of the Academy and is subject to revision. The current edition supersedes all prior editions. Candidates are responsible for verifying edition currency before the live sitting. All enquiries to the Academy Registrar.*

*— End —*
