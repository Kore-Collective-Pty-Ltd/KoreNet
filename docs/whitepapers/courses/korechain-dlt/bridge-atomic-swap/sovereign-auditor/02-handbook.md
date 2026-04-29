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
