# Kore Academy — Master Architect Capstone — Mock Defence Board

## Purpose

A full-length rehearsal of the Board of Examiners defence. Candidates should
complete at least two mock boards before the live defence. The mock uses the
same timing, the same questioning pattern, and the same scoring rubric —
only the stakes differ.

## Format (120 minutes)

| Segment | Duration | Content |
|---|---|---|
| Presentation | 30 min | Candidate presents dossier + evidence slice |
| Doctrine round | 20 min | Pillars, gating, fail-closed reasoning |
| Evidence round | 25 min | Live retrieval of dossier proofs |
| Failure round | 25 min | Injected failure scenarios |
| Seam round | 15 min | Cross-family integration probes |
| Deliberation brief | 5 min | Candidate closes; Board scores |

## Specimen Questions — Doctrine Round

1. Your corridor design introduces a retry tier. Show precisely where it
   could double-submit and why your idempotency boundary holds.
2. Which gates in your design require attested rehearsal, and which are
   never agent-executed? Defend the placement.
3. A stakeholder proposes relaxing LICK verification for "trusted internal
   callers". Respond as the Master Architect.
4. Where does your design store secrets, and why is that the only lawful
   answer under the estate's posture?
5. Under what circumstances may your design accept a partial signature
   chain? (None — defend the fail-closed reasoning.)

## Specimen Questions — Evidence Round

1. Your dossier claims corridor X reconciles within Y minutes. Produce the
   run output. Now.
2. Cite the `KORE-MODULE-ID` behind your settlement confirmation path and
   read its truth states to the Board.
3. Show the anchor and provenance chain for your Station D artefact.
4. Your evidence slice ran on dev keys. Explain why that does not weaken
   the claim it proves — and where it does.
5. Which dossier claims are *not* directly evidenced? (If you answer
   "none" incorrectly, the round ends badly.)

## Specimen Failure Injections — Failure Round

1. Primary rail drops after `pacs.008` acceptance, before confirmation.
   Walk the board through detection → containment → recovery, naming your
   components.
2. Your shadow ledger shows 400 posts; the common ledger shows 399 and one
   divergence. Diagnose live on your own evidence pack.
3. The EventBus goes silent for 9 minutes. Which of your monitors fires
   first, and what does the runbook say?
4. A vault compartment reports a balance drift under your custody design.
   Who sees it first and why?
5. A fleet agent proposes amending the gating section of AGENTS.md as part
   of "automation". Your response?

## Specimen Seam Questions — Seam Round

1. Where does Sentinel enforcement sit relative to your settlement
   orchestration — before, inside, or after — and why?
2. Trace one payment from ingress entitlement to ledger truth, naming the
   family boundary at each hop.
3. Your design uses KoreBridge atomicity. What happens to the fiat leg when
   the chain leg finalises late?
4. Which Academy credential would you require of the operators running
   your design, and which module in the course catalogue covers it?

## Scoring (mirrors live rubric)

| Criterion | Points |
|---|---|
| Presentation clarity and structure | 10 |
| Doctrine accuracy under pressure | 25 |
| Evidence retrieval speed and integrity | 25 |
| Failure reasoning quality | 25 |
| Cross-family seam coherence | 15 |
| **Total** | **100** |

Pass ≥75. Distinction ≥90. Below 60 on evidence or failure: automatic
remediation to the evidence-slice stage regardless of total.

## Common Failure Modes (from the Board)

- Narrating instead of retrieving. The Board asks for proof, not adjectives.
- Treating the gating model as a formality. It is the exam.
- Dossier claims outrunning the registry. Cite what exists; design for the
  rest explicitly.
- Elegant diagrams with no failure analysis. Every architecture is scored
  on its worst hour.
