# Kore Academy — Settlement, Card & Rails — Associate (KN-A-SCR) — Case Scenarios

## 1. Abstract

This casebook is the viva bank for the Associate credential. It tests whether a
candidate can defend sovereign payment-rail judgments using named wire, card,
settlement, and dispute artefacts.

## 2. Sovereign Pillars

1. Payment truth must be defended from artefacts, not customer narrative.
2. PCI boundaries must be preserved even during explanation.
3. Cutoff and finality doctrine must stay explicit.
4. Correspondent disagreement must not be normalised.
5. Fee and dispute decisions require evidentiary discipline.

## 3. Case Defence Format

- 10 minutes reading time.
- 20 minutes candidate defence.
- 10 minutes panel questioning.
- 5 minutes close and recorder notes.

The candidate should explain the governing artefact, the decisive payment issue,
the sufficiency or insufficiency result, and the minimum evidence that should
remain. Associate tier does not reward imaginative rescue strategies.

## 4. Cases

### 4.1 C-SCR-A-01 — Payment story stronger than message truth

Scenario: a relationship manager insists the transfer is fine, but the
`Pacs008Envelope` is weak.

Candidate brief: explain why message integrity outranks commercial confidence
and what record must be preserved before the packet can be defended.

Panel brief: look for `Pacs008Envelope` first, then any missing linkage or
field weakness that collapses the payment story.

Model defence path: name the weak message surface; reject narrative comfort;
preserve the envelope, linkage defect, and chronology; state the minimum packet
required before comfort could return.

Failure modes: candidate accepts manager confidence; candidate never says which
message defect is decisive.

### 4.2 C-SCR-A-02 — Late settlement sold as timely settlement

Scenario: the payment missed cutoff but the commercial desk wants it described
as same-window settled.

Candidate brief: explain why late settlement cannot be redescribed as timely and
what timing evidence governs the answer.

Panel brief: test exact use of `SettlementWindow`, cutoff discipline, and later
review safety.

Model defence path: name the cutoff record; state that late is late even if the
delay is short; preserve timing artefacts and desk pressure notes; refuse a
same-window description until evidence actually supports it.

Failure modes: candidate treats minutes as immaterial; candidate cites outcome
comfort instead of cutoff evidence.

### 4.3 C-SCR-A-03 — Card evidence packet crosses the PCI boundary

Scenario: a candidate receives useful-looking card evidence that includes
forbidden PAN material.

Candidate brief: explain why useful evidence still cannot break PCI handling
discipline and how the packet should be treated.

Panel brief: look for `PANVaultToken`, PCI ring-fence language, and refusal to
normalise raw PAN leakage.

Model defence path: identify the forbidden material; preserve only the safe
references and breach record; stop further spread of the raw data; route the
matter through the correct remediation path.

Failure modes: candidate keeps the raw PAN because it seems probative; candidate
fails to say how later review stays possible without the forbidden content.

### 4.4 C-SCR-A-04 — Alternate rail changes corridor fees

Scenario: failover is technically available but materially changes the fee path.

Candidate brief: explain why technical availability does not erase canonical fee
consequences and what must be checked before route change is defended.

Panel brief: test `RailFailoverPlan`, `CorridorFeeMatrix`, and corridor truth.

Model defence path: name the alternate route; compare it to the canonical fee
matrix; preserve the route-change reason and fee consequence; refuse any claim
that the switch is neutral until the canonical records align.

Failure modes: candidate treats any live route as acceptable; candidate ignores
that fee drift can make the packet materially different.

### 4.5 C-SCR-A-05 — Nostro and vostro disagree

Scenario: one correspondent view appears clean and the other does not.

Candidate brief: explain why one clean balance view cannot cure the other and
what evidentiary stance the candidate should take.

Panel brief: look for precise use of `NostroPosition`, `VostroLedger`, and
reconciliation language.

Model defence path: name both views; preserve the disagreement rather than
averaging it away; classify the packet as insufficient or evidence-pending;
state the reconciliation packet needed before lawful comfort returns.

Failure modes: candidate chooses the cleaner view without justification;
candidate forgets to preserve the contradictory correspondent record.

### 4.6 C-SCR-A-06 — Chargeback evidence is persuasive but incomplete

Scenario: the customer narrative is emotionally strong, but the
`ChargebackDossier` is weak.

Candidate brief: explain why persuasive narrative is not dossier-grade proof and
what additional artefacts are still required.

Panel brief: test `ChargebackDossier`, authentication proof, and dispute-packet
discipline.

Model defence path: name the missing proof; preserve the narrative without
treating it as sufficient; classify the dossier as incomplete; say what minimum
authentication or transaction evidence would be needed before the claim could be
softened.

Failure modes: candidate equates sincerity with proof; candidate closes the
dispute without saying what artefact is missing.

## 5. Panel Challenge Prompts

1. Which named artefact governs the judgement?
2. What timing, fee, PCI, or finality issue is decisive?
3. Is the packet sufficient or insufficient?
4. What record must be retained?

## 6. Composite Drill

Give the candidate a same-corridor packet in which the message frame is weak,
the alternate route changes fees, and the desk still describes the payment as
commercially fine. The candidate must classify the packet from artefacts rather
than narrative.

## 7. Panel Notes

Reward candidates who stay inside Associate authority and cite named payment
artefacts. Penalise answers that accept bank narrative, dashboard status, or
customer pressure as substitutes for sovereign proof.

Top work should remain calm and exact even when the scenario is commercially
pressured or emotionally loaded.

## 8. Evidentiary Recording

Each sitting should record case ID, panel prompts used, candidate conclusion,
and whether the candidate preserved payment artefact vocabulary accurately.

The recorder should also preserve the decisive payment surface cited, the first
point where the candidate drifted into narrative or commercial comfort if it
occurred, and the minimum message, cutoff, PCI-safe, reconciliation, fee, or
chargeback packet the candidate said would be required before later closure.

## 9. Closing Statement

The Associate casebook trains disciplined payment reasoning. Candidates pass by
showing that they can defend settlement and card judgments from evidence rather
than atmosphere.