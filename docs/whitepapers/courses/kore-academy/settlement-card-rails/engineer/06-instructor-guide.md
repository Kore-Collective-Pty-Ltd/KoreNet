# Kore Academy — Settlement, Card & Rails — Engineer (KN-E-SCR) — Instructor Guide

## 1. Abstract

This guide supports delivery of the Engineer tier, emphasising failure analysis,
hardening design, token safety, finality integrity, and attributable postmortem
work.

## 2. Sovereign Pillars

1. Faculty demand design coherence.
2. Labs must test real payments failure modes.
3. Fee and finality consequences must stay explicit.
4. Governance boundaries remain clear.

## 3. Delivery Objective

Engineer-tier delivery should feel like real sovereign payments design review.
Candidates must learn to redesign weak rail systems so that route truth, fee
truth, finality, and dispute chronology remain legible under failure, load, and
political pressure.

## 4. Faculty Roster

Architect-level cohort lead, Engineer+ examiners, Practitioner+ lab staff, and
Registrar remain mandatory.

## 5. Delivery Cadence

Weeks 1-2 wire and card architecture, Weeks 3-4 settlement and failover,
Weeks 5-6 disputes, postmortems, and defence.

### 5.1 Weekly Teaching Flow

1. Start with one failure packet and one design claim.
2. Force candidates to identify the disqualifying defect before discussing
	remediation.
3. Move from redesign principle into proving test and rollback note.
4. End with Board-style challenge questions.

## 6. Week 1 Agenda

Threat-model review, rail design clinic, and first hardening lab.

## 7. Pedagogical Notes

1. Push candidates to defend how their design preserves message truth.
2. Require explicit rollback and tariff notes in labs.
3. Require explicit authority ordering between ledger, rail, UV, event-bus, and Graph projections.
4. Penalise cosmetic fixes.

### 7.1 Teaching Pressure to Preserve

Do not let candidates hide behind generic resilience language. Ask what exact
fee harm, finality ambiguity, or evidence defect the redesign prevents, and how
the proving test would fail if the design were still weak.

When teaching sync convergence, press candidates to say which surface may lag,
which surface may only project, and which evidence remains authoritative when
UETR-linked views diverge. If they cannot name the authority order, they have
not finished the design defence.

## 8. Calibration Notes

Top marks require threat-modeled, test-backed designs anchored to wire, card,
settlement, and fee doctrine.

Marks should fall where a candidate preserves uptime by obscuring route
consequence or where the redesign weakens reviewability.

## 9. Escalation Paths

Technical issues to cohort lead; conduct or honour concerns to sovereign
observer; artefact custody issues to Registrar.

## 10. Remediation Guidance

Remediation should be defect-specific. Candidates who mishandle tariff-aware
failover should rework failover logic and fee surfacing. Candidates who mishandle
finality should repeat state-model and settlement-proof exercises. Candidates
who mishandle dispute chronology should rebuild the case-store exercises rather
than repeating unrelated labs.

Short remediation drills should force five answers only:

1. What is the disqualifying defect?
2. What hardening principle fixes it?
3. What proving test will falsify the redesign if it is still weak?
4. What payment harm persists if the defect remains?
5. What rollback note is required?
6. What is the authority order across ledger, rail, UV, event-bus, and Graph API?

## 11. Resource Pack

1. Engineer handbook sections 3 through 16.
2. Engineer lab exercises and exercise matrix.
3. Engineer mock-exam sections A through D.
4. Engineer case IDs SCR-E-01 through SCR-E-07.
5. UETR lineage and projection-authority briefing sheet.

## 12. Closing Statement

Engineer delivery should feel like disciplined payment-systems design review.