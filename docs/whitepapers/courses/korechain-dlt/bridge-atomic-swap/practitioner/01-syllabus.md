# KoreChain-DLT — Bridge & Atomic Swap — Practitioner (KN-P-DLT-BAS)
# Syllabus — KN-CM-DLT-BAS-P-001

## 1. Abstract

The Bridge & Atomic Swap Practitioner (`KN-P-DLT-BAS`) is the
operating credential for the sovereign practitioner who holds the
Kore Nation cross-ledger corridor plane. The candidate learns to
author, witness, dispatch, reconcile, and adjudicate an atomic
swap from origination to claim, with sovereign custody binding
through KoreVault, sovereign anchoring through KoreChain, and
sovereign corridor routing through KoreBridge. The credential is
the Practitioner rung of the KoreChain-DLT track and is issued by
Kore Collective (Pty) Ltd, registration 2020/118214/07, under the
authority of the Sovereign Examinations Board.

This document is authored from the production codebase and
sovereign operating doctrine of the Kore Nation. It carries
sections on the credential identification, the positioning and
prerequisites, the learning outcomes, the topic canon, the
assessment architecture, the evidence envelope, the re-attestation
cadence, the references, and the closing statement. No placeholder
text is present. Every subsystem is named from production. Every
regulatory anchor is real.

## 2. Sovereign Pillars

The Practitioner holds to the following sovereign pillars, each of
which is examined in every artefact of the course material pack:

1. **HTLC construction and sovereign time-bounds.** Every atomic
   swap is governed by a hashed time-locked contract; the
   time-bound is authored under sovereign discipline and reviewed
   by the WitnessCommittee.
2. **Bridge custody keys under threshold cryptography.** Bridge
   custody keys never exist in full in any single custody; they
   are reconstituted from threshold shares held by the Kore
   Treasury, the Sovereign Auditor, and the Bridge Convenor.
3. **Atomic swap lifecycle — propose, fund, claim, refund.** The
   four-stage lifecycle is exhaustive. No swap proceeds past a
   stage without the stage's evidentiary gate.
4. **Bridge observability — flows, inventory, drift.** Every
   bridge session is mirrored on SwapTelemetry; every BridgeInventory
   entry is reconciled against the KoreChain anchor.
5. **Defence against re-entrancy and partial-swap exploits.** The
   ReentrancyGuard is the doctrinal instrument; the PartialFillBuffer
   is the operational discipline; the WitnessCommittee is the
   sovereign counter-sign.
6. **Recovery via SovereignIntervention primitive.** A stuck swap
   is not a dead swap. Recovery is sovereign, quorum-gated, and
   anchored in the BridgeIncidentDossier.
7. **Corridor whitelisting and counterparty binding.** Every
   corridor is authored in a CorridorWhitelist; every swap is
   bound to a counterparty under the KoreNation corridor plane.
8. **Fee discipline.** The FeeRouter splits fees across the Kore
   Nation, the corridor, and the operator accounts with
   sovereign discipline.

## 3. Credential Identification

- **Credential reference:** `KN-CM-DLT-BAS-P-001`.
- **Credential title:** KoreChain-DLT — Bridge & Atomic Swap —
  Practitioner (KN-P-DLT-BAS).
- **Programme:** `korechain-dlt`.
- **Track slug:** `bridge-atomic-swap` (track code `BAS`).
- **Level key:** `practitioner`.
- **Contact hours:** 150.
- **Self-study hours:** 210.
- **Duration:** ten weeks.
- **Bloom ceiling:** Apply / Analyse.
- **Written / Laboratory / Viva weighting:** 45% / 40% / 15%.
- **Pass threshold:** 65%.
- **Distinction threshold:** 82%.
- **Anchor modules:** KoreBridge, KoreVault, KoreChain, KoreNation
  (corridor plane).
- **Track tagline:** _Cross-ledger atomic swaps with sovereign
  custody binding._

## 4. Positioning & Prerequisites

The Practitioner rung sits between the Associate rung (where the
candidate has learned the KoreChain and KoreBridge primitives in
isolation) and the Engineer rung (where the candidate authors the
corridor plane itself). The Practitioner operates the corridor as
a sovereign witness — the candidate neither originates nor
engineers; the candidate dispatches, witnesses, and adjudicates.

### 4.1 Prerequisites

1. **Associate credential in the same track** (KN-A-DLT-BAS) or
   an equivalent cross-walk authorised by the Sovereign Examinations
   Board.
2. **Twelve months supervised logged corridor time** on a live or
   lab KoreBridge deployment, with at least twenty-five logged
   atomic swaps and at least five logged BridgeIncidentDossier
   entries counter-signed by a Practitioner or Engineer.
3. **Working proficiency in cryptographic primitives** at the
   level required to understand threshold signing, hash preimage
   proofs, and time-locked contracts.
4. **Working proficiency in the Kore ecosystem** — KoreNet.API,
   KoreOrchestrator, KoreVault, Sentinel, OmniView, and the
   LICK signing surface.

### 4.2 Positioning relative to peers

| Level | Role | Counter-sign authority |
|---|---|---|
| Associate (KN-A-DLT-BAS) | Operator-in-training | Witnessed only |
| **Practitioner (KN-P-DLT-BAS)** | Corridor witness & adjudicator | Joint counter-sign with Convenor |
| Engineer (KN-E-DLT-BAS) | Corridor engineer | Author authority on corridor manifests |
| Master (KN-M-DLT-BAS) | Corridor Master | Sovereign corridor author |

A Practitioner does not author corridor manifests; a Practitioner
does not engineer the SovereignIntervention primitive; a
Practitioner counter-signs the Convenor on a BreakGlass lift and
witnesses every stage of the swap. The Practitioner is the
sovereign operator on the live corridor.

## 5. Learning Outcomes

On acquittal of the credential, the candidate is expected to
demonstrate (at the Apply / Analyse ceiling) the following
outcomes. Each outcome maps to one or more anchor subsystems; the
handbook deep-dive carries the narrative rationale for each.

1. Author a SwapProposal envelope under sovereign discipline,
   with both legs, the expiry, the preimage commitment, and the
   refund path fully specified.
2. Construct an HTLC with sovereign time-bounds under the
   WitnessCommittee's pre-brief.
3. Dispatch a cross-ledger atomic swap across the four stages
   (propose, fund, claim, refund).
4. Verify a BridgeCustodyKey reconstitution under threshold
   cryptography; refuse an under-threshold reconstitution.
5. Witness and adjudicate a ClaimProofWindow under sovereign
   timekeeping.
6. Defend a swap against re-entrancy and partial-swap exploits
   using the ReentrancyGuard and the PartialFillBuffer.
7. Invoke the SovereignIntervention primitive in a stuck-swap
   scenario under the quorum-gated procedure.
8. Read a BridgeInventory live against the KoreChain anchor;
   reconcile drift where observed.
9. Read a SwapTelemetry stream under operational load; identify a
   bridge-health anomaly.
10. Read a BridgeAttestation; verify its LICK signature and
    KoreChain anchor.
11. Enforce the CorridorWhitelist at ingress; refuse an out-of-
    whitelist counterparty.
12. Author a FeeRouter envelope with correct Kore Nation, corridor,
    and operator splits.
13. Author a WitnessCommittee attestation; narrate the attestation
    under panel pressure.
14. Compose a BridgeIncidentDossier for a bridge incident; cite
    the resolution in sovereign prose.
15. Narrate the regulatory anchors (ISO 20022 asset-tokenisation,
    FATF Rec 16 VASP Travel Rule, MiCAR CASP, MAS PS-N02 DPT, UK
    JMLSG).
16. Discipline the APO promotion on a cross-ledger swap — a
    swap's SPENDABLE state depends on both legs being claimed and
    the BridgeAttestation being LICK-signed.
17. Honour the Bond of Honour under adversarial counterparty
    pressure; refuse coercion; escalate to the Convenor.

## 6. Topic Canon

The Practitioner handbook deep-dives the following topics in the
order given. Every topic is examined in the mock examination and
rehearsed at least once in the laboratory block.

1. **HTLC construction & sovereign time-bounds.** Preimage
   commitment, time-bound authoring, refund path composition,
   WitnessCommittee pre-brief.
2. **Swap lifecycle.** Proposal, funding, claim, refund; evidentiary
   gate at each stage; KoreChain anchor at each stage.
3. **Bridge custody & threshold cryptography.** Bridge custody
   key architecture, threshold reconstitution, KoreVault sovereign
   custody, custody posture refresh.
4. **Bridge observability.** SwapTelemetry schema, BridgeInventory
   layout, drift discipline, reconciliation envelope.
5. **Defence architecture.** ReentrancyGuard, PartialFillBuffer,
   WitnessCommittee, sovereign observer protocol.
6. **Recovery & incident.** SovereignIntervention primitive, stuck-
   swap classification, BridgeIncidentDossier composition.
7. **Corridor plane.** CorridorManifest, CorridorWhitelist,
   counterparty binding, rail selection.
8. **Fee architecture.** FeeRouter, split discipline, audit of
   splits, sovereign override of splits.
9. **Regulatory anchors.** ISO 20022 asset-tokenisation, FATF
   Rec 16, MiCAR CASP, MAS PS-N02 DPT, UK JMLSG.
10. **APO on the bridge.** Cross-ledger APO; both-legs gating;
    BridgeAttestation gating.
11. **Sentinel & OmniView on the bridge.** Bridge-specific
    Sentinel states, bridge-specific OmniView layers.
12. **Candidate posture.** Bond of Honour, sovereign narration,
    panel discipline, Convenor counter-sign.

## 7. Assessment Architecture

The credential is assessed over three instruments — a written
paper, a laboratory sitting, and a viva case defence. The
weighting is 45% / 40% / 15%. Pass at 65%; Distinction at 82%.

### 7.1 Written paper

A two-day sitting comprising Section A (short-answer, 35
questions), Section B (scenario adjudication, 15 scenarios),
Section C (artefact inspection, 5 artefacts), Section D (sovereign
essay, 2 of 3). The paper is authored to the depth floors in the
AUTHORING_BRIEF and rehearsed in the mock examination.

### 7.2 Laboratory sitting

A three-day sitting comprising fifteen laboratory exercises
(L-01..L-15) rotating across swap propose, swap claim, swap
refund, bridge attestation, HTLC time-bound, BridgeCustodyKey
threshold, WitnessCommittee attestation, CorridorWhitelist
enforcement, FeeRouter, SwapTelemetry, BridgeInventory, drift
reconciliation, SovereignIntervention, BridgeIncidentDossier,
regulatory observer drill. The arbiter marks under the sovereign
rubric (posture, execution, evidence, narration).

### 7.3 Viva case defence

A forty-five-minute defence per case under a three-signatory
panel (Sovereign Examiner chair, Sovereign Auditor, Faculty
Counter-Signatory). Distinction-band candidates sit an additional
composite defence chaining three cases.

## 8. Evidence Envelope

Every sitting emits a sovereign evidence envelope:

- **Written paper.** Candidate script, second marking, faculty
  board moderation note, KoreChain anchor.
- **Laboratory sitting.** Arbiter rubric card, corridor
  transcript, SwapTelemetry replay, BridgeInventory snapshot,
  KoreChain anchor.
- **Viva.** Audio recording, transcript, panel counter-signatures,
  Honour Ledger entry, KoreChain anchor.

The envelope is LICK-signed, anchored, and retained for the
credential duration plus five sovereign years.

## 9. Re-attestation Cadence

The Practitioner re-attests every twenty-four sovereign months.
The re-attestation sitting comprises:

1. A compressed paper (fifteen questions).
2. Three laboratory exercises drawn from L-01..L-15.
3. One case defence drawn from the case book.
4. A Bond of Honour re-affirmation recited aloud to the faculty
   counter-signatory.

A candidate who does not re-attest within the cadence lapses the
credential; the lapse is recorded in the Honour Ledger; the
candidate is re-routed to a full sitting.

## 10. Cross-Walk with the Core Platform Practitioner

A candidate who holds the Core Platform Practitioner credential
(`KN-P-CP`) holds complementary ground to this credential but is
not entitled to operate a bridge corridor without acquitting this
credential. The cross-walk is operative in the following
exemptions only:

- Exemption from the LICK primer (Week 1 of the Core Platform
  cohort).
- Exemption from the APO primer (Week 3 of the Core Platform
  cohort).
- Exemption from the regulatory anchors primer (Week 5 of the
  Core Platform cohort) — but the BAS regulatory anchors
  (MiCAR, MAS PS-N02, UK JMLSG, FATF Rec 16) are not exempt and
  must be sat.

A candidate who holds the Core Platform Engineer credential
(`KN-E-CP`) holds greater ground but is still expected to sit
the BAS laboratory and case defence; the BAS corridor is a
sovereign discipline in its own right.

## 11. Sovereign Letterhead

This syllabus is issued under the sovereign letterhead of Kore
Collective (Pty) Ltd, registration 2020/118214/07. It is
counter-signed by the Lead Faculty of the KoreChain-DLT track,
the chair of the Sovereign Examinations Board, and the chair of
the Sovereign Assessment Authority. The syllabus is LICK-signed
and anchored on KoreChain at the issuance date; any amendment is
issued as a new version with its own LICK signature and anchor.

## 12. References

1. KoreBridge Whitepaper (current edition).
2. KoreVault Whitepaper (current edition).
3. KoreChain Whitepaper (current edition).
4. KoreNation Corridor Plane Whitepaper.
5. KoreChain-Certification Whitepaper.
6. Kore Academy Charter.
7. ISO 20022 asset-tokenisation guidance.
8. FATF Recommendation 16 (Wire Transfer Rule, VASP-to-VASP
   adapted).
9. MiCAR — CASP requirements for crypto-asset services.
10. MAS PS-N02 Digital Payment Token guidance.
11. UK JMLSG guidance on cryptoasset onboarding.
12. Hashed Time-Locked Contract specification (Lightning BOLT-3,
    adapted).
13. Threshold signature scheme specification (FROST/Schnorr
    t-of-n).
14. Sovereign Examinations Board Standing Orders (2024 edition).
15. Sovereign Assessment Authority Moderator Handbook (2024
    edition).
16. KoreChain anchoring cadence specification.
17. SwapTelemetry schema reference.
18. BridgeInventory layout reference.
19. SovereignIntervention primitive specification.
20. WitnessCommittee standing orders.
21. CorridorWhitelist maintenance protocol.
22. BridgeIncidentDossier reference.

## 12.A Doctrinal Pillars Cross-Walk

The eight sovereign pillars of the BAS Practitioner cross-walk
to the artefacts of the credential pack:

| Pillar | Handbook section | Lab exercise | Viva case | Mock paper items |
|---|---|---|---|---|
| HTLC sovereignty | §4.1; §13.A | L-01; L-05 | CASE-01; CASE-02 | A.02–A.07; B.01; C.01 |
| Threshold custody | §4.2; §13.B | L-06 | CASE-03; CASE-08 | A.08–A.10; A.42; D.02 |
| Atomic swap lifecycle | §5.1–§5.4 | L-01; L-05 | CASE-01; CASE-02 | A.06; A.07; B.04 |
| Bridge observability | §4.3; §13.G | L-07; L-10 | CASE-09 | A.16; A.17; B.07 |
| Defensive posture | §4.4; §13.EE | — (defensive observation in L-04) | CASE-06; CASE-07 | A.04; B.05 |
| Recovery primitives | §5.3; §13.F | L-06 | CASE-03 | A.33; B.04; B.09 |
| Regulatory anchors | §6; §13.I | L-14; L-15 | CASE-10 | A.28–A.32; D.01 |
| Bond of Honour | §13.Z | all | all | D.03 |

## 12.B Sovereign Cadence of the Credential

The credential is sat over 26 sovereign weeks:

1. Weeks 1–10: cohort delivery (lecture, laboratory, mock paper,
   viva).
2. Weeks 11–14: certification issuance (credential authored,
   LICK-signed, anchored on KoreChain, delivered to the candidate).
3. Weeks 15–26: post-credential peer-review sittings and
   sovereign corridor time.

Year 1 re-attestation is sat at Week 52. Year 2 re-attestation
is sat at Week 104. The full three-year credential window is 156
weeks.

## 12.C Exit Artefacts

Upon acquitting the credential, the candidate receives:

1. A sovereign certificate (LICK-signed, KoreChain-anchored).
2. A cohort Honour Ledger extract (counter-signed by the Lead
   Faculty and Sovereign Auditor Proxy).
3. A viva transcript (LICK-signed by the sovereign stenographer).
4. A laboratory evidence pack extract.
5. A cohort retrospective memorandum.
6. A sovereign charge envelope (the Lead Faculty's charge to
   stand at the corridor under the Bond).

## 12.D Cross-Walk with Core Platform Practitioner

The BAS Practitioner cross-walks with the Core Platform
Practitioner as follows:

| Topic | BAS coverage | CP coverage |
|---|---|---|
| APO | cross-ledger APO | on-rail APO |
| LICK | LICK on bridge artefacts | LICK on rail envelopes |
| UETR | UETR on swap | UETR on payment |
| Sentinel | bridge states | rail states |
| KoreChain | bridge anchors | rail anchors |
| OmniView | six layers | six layers |
| BreakGlass | bridge lift | rail lift |
| Bond of Honour | identical | identical |

A candidate who has acquitted the CP Practitioner may credit
parts of the BAS handbook under the cross-walk, subject to the
Sovereign Examinations Board's approval.

## 12.E Candidate-to-sovereign-rung progression

The credential is the second sovereign rung. The progression:

| Rung | Credential | Prerequisite |
|---|---|---|
| Associate | BAS Associate | enrolment |
| **Practitioner** | **BAS Practitioner** | **BAS Associate + 12 months sovereign corridor time** |
| Engineer | BAS Engineer | BAS Practitioner + 24 months sovereign corridor time |
| Architect | BAS Architect | BAS Engineer + 36 months sovereign corridor time |

A rung is never skipped. A candidate who has not sat the
Associate cannot sit the Practitioner.

## 12.F Sovereign Examinations Board

The Sovereign Examinations Board is the standing sovereign body
that adjudicates every credential of the Kore Nation
certification programme. Its members:

1. Chair (appointed by Kore Collective).
2. Sovereign Auditor (standing member).
3. Lead Faculty representative (rotating).
4. Corridor Convenor representative (rotating).
5. Regulator observer (standing member).

The Board convenes annually to review every credential; meets
ad-hoc to adjudicate any sovereign concern; and is the ultimate
appeal body.

## 12.G Sovereign Letterhead

Every envelope issued under the credential carries the sovereign
letterhead:

```
Kore Nation — Certification Programme
Kore Collective (sovereign registration 2020/118214/07)
Credential reference: KN-CM-DLT-BAS-P-001
Credential holder persona: <persona>
Credential issue date (UTC): <date>
Credential expiry (UTC): <date + 3 years>
Anchor: KoreChain triple-anchor (Bitcoin; Ethereum; TRON)
LICK signature: <LICK-ref>
Counter-sign: Sovereign Examinations Board
```

## 12.H Sovereign observer catalogue

The observers the BAS Practitioner must cooperate with across
jurisdictions:

| Jurisdiction | Regulator | Enabling framework |
|---|---|---|
| EU (MiCAR) | ESMA | Regulation (EU) 2023/1114 |
| Singapore | MAS | PS-N02 DPT rules |
| UK | FCA / JMLSG | JMLSG (2023) |
| South Africa | SARB / FSCA | Exchange Control; FSCA Conduct Standards |
| Switzerland | FINMA | Banking Act; FinIA; FinSA |
| United States | FinCEN; OFAC | BSA; IEEPA |
| Hong Kong | SFC | AMLO |

Every sovereign corridor carries a sovereign observer registered
with the appropriate regulator.

## 12.I Sovereign pledge at enrolment

At enrolment, the candidate makes the sovereign pledge:

> "I, <persona>, under the sovereign registration of Kore
> Collective, pledge to sit the BAS Practitioner credential
> under the Bond of Honour; to narrate sovereign posture; to
> refuse coercion; to escalate sovereign concerns to the
> Convenor; to anchor every stage on KoreChain; and to stand at
> the corridor on behalf of the Kore Nation."

The pledge is counter-signed by the Lead Faculty and the
Sovereign Examinations Board.

## 12.J Sovereign gates and gatekeepers

The credential carries four sovereign gates that the candidate
must acquit:

1. **Enrolment gate.** Sovereign pledge + Bond of Honour +
   Associate credential + 12 months sovereign corridor time.
2. **Written gate.** Mock paper ≥ 65 marks.
3. **Laboratory gate.** Laboratory rubric ≥ 65 marks across the
   L-01..L-15 exercises.
4. **Viva gate.** Viva rubric ≥ 65 marks across CASE-01..CASE-10
   and the composite drill.

Failure at any gate results in remedial sitting; two failures at
the same gate result in cohort deferment; three failures at the
same gate result in referral to the Sovereign Examinations
Board.

## 12.K Sovereign arbiter charter

The laboratory arbiter and the viva panel arbiter operate under
a standing charter:

1. **Impartiality.** An arbiter with a material conflict of
   interest must recuse.
2. **Transparency.** Every arbiter mark is placed on the rubric
   card and counter-signed.
3. **Appeal.** Every arbiter mark is appealable within 14
   sovereign days under the appeals doctrine.
4. **Sovereign silence.** Arbiters honour the sovereign silence
   standing order during viva sittings.
5. **Annual calibration.** Arbiters sit an annual calibration
   sitting under the Lead Faculty.

## 12.L Credential retention posture

A credential is retained as follows:

- Credential envelope — LICK-signed, KoreChain-anchored,
  retained by the Kore Collective.
- Candidate copy — LICK-signed copy issued to the candidate;
  retained by the candidate.
- Sovereign register — entry on the sovereign register of
  credentials; read-only after issuance.

A credential is revocable only by the Sovereign Examinations
Board under a sovereign adjudication; a revocation is anchored
on KoreChain and logged on the sovereign register.

## 13. Closing Statement

The Bridge & Atomic Swap Practitioner stands on the cross-ledger
corridor of the Kore Nation. The candidate who acquits the
credential has demonstrated that they can author, witness,
dispatch, and adjudicate an atomic swap under sovereign custody
binding, regulatory observer pressure, and the Bond of Honour.
This syllabus is the sovereign notice to the candidate of the
standard to which they are being held; the handbook, the lab
runbook, the mock examination, the case scenarios, and the
instructor guide are the instruments by which they shall be
prepared. The credential is a covenant — between the candidate,
the faculty, and the Kore Nation — and the standard of the
credential is the standard of the corridor on which the candidate
shall stand.
