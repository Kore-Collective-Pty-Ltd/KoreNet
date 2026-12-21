# Kore Academy — Settlement, Card & Rails — Associate (KN-A-SCR) — Student Handbook

## 1. Abstract

This handbook is the sovereign textbook for the Settlement, Card & Rails
Associate credential. It explains how the Kore Nation governs wire, card,
settlement, failover, and dispute craft across `KoreSettlement`, `KoreCard`,
`RailSync`, `KoreBridge`, and the sovereign rails plane.

The Associate tier teaches candidates to distinguish customer-facing payment
stories from settlement-grade evidence. It ties every concept to named payment
artefacts so candidates learn to read payment truth through message framing,
cutoff windows, token boundaries, correspondent positions, and dispute dossiers.

## 2. Sovereign Pillars

1. Payment truth must be framed before it can be trusted.
2. Correspondent and settlement evidence outrank informal bank assurances.
3. PCI ring-fencing is a constitutional safety boundary.
4. Finality must be evidenced, not implied.
5. Failover must preserve legality, tariff clarity, and auditability.
6. Chargebacks are evidentiary contests, not customer-service anecdotes.
7. Corridor fees must remain canonical and reviewable.

## 3. Historical & Doctrinal Context

### 3.1 Why the track exists

The Kore Nation operates across wire, card, and sovereign-bridge corridors that
do not share one natural vocabulary. ISO 20022, legacy SWIFT, PCI card systems,
RTGS surfaces, and emerging CBDC rails each carry their own evidence rules,
timing assumptions, and failure patterns. The track exists to give candidates a
single sovereign doctrine for reading those surfaces without losing legal,
financial, or regulatory precision.

### 3.2 Sovereign posture

The sovereign posture is message-first, cutoff-aware, and evidence-bound.
`RailSync` frames and translates wire-grade payment truth. `KoreCard` preserves
card authorisation and token discipline inside PCI boundaries. `KoreSettlement`
tracks windows, positions, and finality. `KoreBridge` and the sovereign rails
plane connect external rails without surrendering evidence or control.

### 3.3 Failure modes guarded against

1. Wires whose narrative looks plausible but whose message framing is weak.
2. Card operations that leak raw PAN or blur token and PAN reality.
3. Settlement claims made after cutoff but presented as on-time.
4. Failover decisions that hide tariff or route consequences.
5. Nostro and vostro books that drift but are reported as aligned.
6. Chargeback packs that sound persuasive but lack forensic sufficiency.

## 4. Module Deep-Dive

### 4.1 KoreSettlement

`KoreSettlement` governs settlement windows, correspondent positions, and finality
status. Its charter is to make settlement truth cutoff-aware, attributable, and
legible to sovereign reviewers.

### 4.2 KoreCard

`KoreCard` governs authorisations, token references, PCI-zone boundaries, and
chargeback evidence packaging. Its charter is to preserve card truth without
letting raw PAN reality escape sovereign containment.

### 4.3 RailSync

`RailSync` emits and translates `Pacs008Envelope`, `Mt103Framing`, and
`CoverPaymentChain` materials. Its charter is to ensure wire-grade framing stays
faithful across modern and legacy rail surfaces.

### 4.4 KoreBridge

`KoreBridge` binds alternate rail surfaces and sovereign failover discipline. It
ensures movement between corridor types remains deterministic and auditable.

### 4.5 Kore Nation sovereign rails plane

The sovereign rails plane governs corridor policy, route selection, fee truth,
and regional on-ramp posture for RTGS, CBDC, and stablecoin-connected flows.

## 5. Cross-Module Flows

1. Wire payment framed in `RailSync`, settled through `KoreSettlement`, and
   certified with `SettlementFinality`.
2. Card authorisation created inside `KoreCard`, represented externally through
   `PANVaultToken`, and defended through `ChargebackDossier`.
3. Primary rail degraded, `RailFailoverPlan` selected, and tariff effects
   recorded in `CorridorFeeMatrix`.

## 6. Regulatory & Standards Anchors

1. ISO 20022 matters because settlement messages need canonical structure.
2. SWIFT MT103 / MT202COV matters because legacy rails still shape cross-border truth.
3. PCI-DSS 4.0 matters because PAN existence must remain tightly bounded.
4. EMV 3-D Secure 2.2 matters because card authentication context affects dispute posture.
5. PSR APP fraud direction matters because payment disputes increasingly hinge on proof of process and warning discipline.

## 7. Associate Review Method

Candidates should inspect each payment packet in the same order:

1. Name the governing artefact.
2. Identify the timing or cutoff posture.
3. Confirm the fee, route, or PCI boundary consequence.
4. Decide whether the claim is sufficient or insufficient.
5. State the minimum evidence that must remain.

This method keeps payment reasoning tied to artefacts instead of commercial
narrative.

## 8. Concept Catalogue

- `Pacs008Envelope`: ISO 20022 PACS.008 framing emitted by RailSync.
- `Mt103Framing`: legacy SWIFT MT103 translation surface with field-76 doctrine.
- `CoverPaymentChain`: MT202COV cover-payment chain for correspondent settlements.
- `CardAuthorisation`: PCI-compliant authorisation envelope with LICK-signed PAN token.
- `PANVaultToken`: tokenised PAN reference kept outside the PCI zone.
- `SettlementWindow`: central-bank cutoff-aligned sovereign settlement window.
- `RailFailoverPlan`: deterministic alternate-rail selection plan.
- `DriftContract`: SLO-backed reconciliation contract bounding ledger drift.
- `NostroPosition`: corridor-specific correspondent account projection.
- `VostroLedger`: counterparty-facing corresponding ledger.
- `Rtgs2Mesh`: domestic RTGS adapter into KoreMesh-compatible events.
- `CbdcBridge`: sovereign CBDC bridge with policy throttles.
- `SettlementFinality`: regulator-recognised finality certificate envelope.
- `ChargebackDossier`: PCI-compliant dispute case dossier.
- `CorridorFeeMatrix`: canonical fee matrix by corridor, rail, and asset class.

## 9. Worked Exemplars

1. A PACS.008 is complete in appearance but lacks sufficient settlement linkage.
2. A card authorisation looks valid, but the evidence packet improperly includes raw PAN material.
3. A settlement claim arrives after cutoff and must be treated as next-window activity.
4. A failover route is operationally available but changes corridor fees and finality expectations.
5. A chargeback claim sounds persuasive but omits authentication and routing evidence.

### 9.1 Exemplar method

For each exemplar, candidates should answer:

1. Which named artefact controls the judgement?
2. What timing, tariff, or boundary issue is decisive?
3. Is the claim sufficient or insufficient?
4. What evidence must be retained?

## 10. Working Vocabulary

Candidates should use terms such as `message framing`, `cutoff window`,
`token boundary`, `correspondent position`, `settlement finality`, and
`chargeback dossier` exactly. Weak answers usually replace these with generic
language about payments being delayed, risky, or probably correct.

## 11. Common Pitfalls & Corrective Doctrine

1. Treating a bank narrative as stronger than the underlying message artefact.
2. Treating token references as permission to ignore PCI boundaries.
3. Ignoring cutoff discipline because a transfer is commercially urgent.
4. Failing over to a new rail without recording tariff and finality consequences.
5. Reading nostro and vostro views in isolation.
6. Calling a chargeback “obvious” without dossier-grade proof.
7. Assuming fee matrices are advisory rather than canonical.
8. Confusing route availability with lawful settlement finality.

The corrective doctrine is consistent: trust the artefact over the narrative,
respect the PCI boundary, state cutoff posture exactly, and preserve route, fee,
and finality evidence as named records.

## 12. Reporting Standard

Associate answers should be short, calm, and artefact-led. A strong answer names
the decisive payment record, the correct posture, and the minimum evidence kept.

Minimum report structure:

1. Governing artefact.
2. Decisive timing, route, or boundary issue.
3. Sufficient or insufficient result.
4. Minimum retained evidence.

## 13. Exam Preparation Map

The written paper tests named payment artefacts, cutoff logic, card-boundary
discipline, and fee and dispute doctrine. The lab tests wire framing, token-safe
evidence handling, settlement-window review, correspondent reconciliation, and
chargeback packaging. The viva tests whether the candidate can explain why a
payment story is or is not sovereignly sufficient.

Preparation should emphasise exact classification rather than operational heroics.
At Associate tier the candidate is rewarded for reading payment truth properly,
not for inventing rescue strategies.

## 14. Reading List

1. `docs/whitepapers/koreacademy.md`
2. `docs/whitepapers/build/courses/curriculum.py`
3. ISO 20022 PACS.008 / PACS.002 / camt.056 materials
4. SWIFT MT103 / MT202COV doctrine
5. PCI-DSS 4.0
6. EMV 3-D Secure 2.2
7. PSR APP fraud materials

## 15. Closing Statement

The Associate handbook teaches candidates to read payment reality through the
artefacts that actually govern movement, timing, fees, finality, and disputes.
It is the foundation manual for anyone entering supervised sovereign work in
wire, card, and settlement corridors.