# Kore Academy — Core Platform — Architect (KN-X-CP) — Case Defence Scenarios

## 1. Abstract

These case scenarios require architect-tier defence of structural platform decisions.

## 2. Sovereign Pillars

1. Refuse unsafe structure.
2. Defend explicit authority.
3. Preserve evidentiary legibility.
4. Design for failure review.
5. Honour readiness gates.

## 3. Format

Candidates receive a design proposal, evidence packet, and oral prompts. They must issue a structured approve, reject, or redesign judgement.

The required answer structure is: proposed design summary, governing doctrine,
principal defect or acceptance condition, expected runtime consequence,
escalation path, and minimum evidence required before implementation.

The panel should require a full architectural defence: constitutional question,
design ruling, authority consequence, evidence consequence, and ratification or
rollback path. A candidate who only critiques style has not completed the
Architect task.

## 4. Cases

### 4.1 CP-X-01 — Regional Replay Split

Scenario: a design proposes regional idempotency stores with asynchronous reconciliation. The claimed benefit is latency reduction.

Model defence: reject unless singular processing semantics remain provable across partitions. Latency gains do not justify duplicate-processing ambiguity.

### 4.2 CP-X-02 — Premature AVAILABLE Promotion

Scenario: a proposal advances AVAILABLE before chain evidence completes in order to improve customer experience.

Model defence: reject. Customer experience cannot outrank evidentiary sufficiency.

### 4.3 CP-X-03 — Shared Emergency Signing Role

Scenario: operations proposes a shared high-authority signing role for speed during incidents.

Model defence: reject or redesign because actor accountability and ceremony integrity would weaken.

### 4.4 CP-X-04 — Go-Live Exception Process

Scenario: a release owner wants a one-time waiver for a failed observability section in KORS.GoLive.

Model defence: reject. Readiness sections are constitutional, not discretionary.

### 4.5 CP-X-05 — Hidden Compensation Side Effects

Scenario: a new orchestrator design hides compensation inside service-local behaviour to simplify plans.

Model defence: reject because hidden compensation weakens reviewability and post-incident certainty.

### 4.6 CP-X-06 — Fast-Track Release Authority in Vault

Scenario: a new corridor requires faster release handling and proposes inferred authority from prior patterns.

Model defence: reject. Release authority must be explicit, lawful, and evidenced.

For each case, the panel should also test whether the candidate can identify a
safer redesign rather than merely issuing a flat refusal.

## 5. Panel Challenge Prompts

Panels should press candidates on:

1. The governing doctrine actually controlling the decision.
2. The single disqualifying defect or acceptance condition.
3. The authority, evidence, or readiness harm if accepted unchanged.
4. The proving artefact needed before implementation.
5. The redesign or rollback path if the proposal fails.

## 6. Composite Defence Drill

Candidates assess a package combining topology change, signing adjustment, and go-live pressure. They must identify which defect is disqualifying and which can be redesigned.

## 7. Evidentiary Recording

Panels must record proposal, questions, candidate judgement, doctrinal basis, and final disposition.

Retention packets should also record whether the candidate identified the
disqualifying defect early, whether the candidate widened scope unnecessarily,
and whether the candidate preserved the canonical state and authority vocabulary
under pressure.

## 8. Panel Notes

Reward candidates who can refuse unsafe structure cleanly and still offer a
bounded redesign. Penalise answers that confuse resilience language with lawful
authority, or speed with readiness.

Top marks go to candidates who explain how the system remains defensible after
scale, failover, and audit reconstruction rather than simply describing how the
proposal might work on a good day.

## 9. Closing Statement

Architect case defence proves whether the candidate can stop unsafe system change before it enters the sovereign runtime.
