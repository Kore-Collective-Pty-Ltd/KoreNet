# Kore Academy — Master Architect Capstone — Candidate Handbook

## 1. What the Capstone Is

The capstone is a 24-week governed architecture engagement. You select a
sovereign design problem from the approved scenario dossier (or propose one
for Board approval), produce a design dossier, build a bounded evidence
slice, and defend the whole before the Board of Examiners.

It is deliberately structured like real sovereign architecture work: open
scope, hard evidence requirements, and a defence in which experienced
architects probe your seams until one bends — or doesn't.

## 2. Timeline and Milestones

| Week | Milestone | Gate |
|---|---|---|
| 0–2 | Scenario selection + dossier outline | Intake approval |
| 3–8 | Design dossier draft 1 | Doctrine review |
| 9–12 | Evidence-slice plan + harness setup | Shadow-mode approval |
| 13–18 | Evidence slice + dossier draft 2 | Evidence audit |
| 19–22 | Final dossier + defence brief | Board scheduling |
| 23–24 | Board defence + result | Award / remediation |

Missing a gate pauses the clock; it does not fail the candidate. Submitting
unverifiable evidence does.

## 3. Scenario Selection

Approved scenario families (one per candidate):

1. **New sovereign corridor** — stand up a compliant payment corridor for a
   new jurisdiction, including bank nodes, ISO 20022 flows, and reconciliation.
2. **Settlement resilience** — design settlement finality and recovery for a
   corridor that loses its primary rail mid-flight.
3. **Custody topology** — design a KoreVault compartment model for an
   institutional client with treaty-governed release conditions.
4. **Fleet-governed operations** — design the agent/ops architecture for a
   NOC+SOC managing settlement and compliance lanes.
5. **Ledger convergence** — design multi-ledger convergence (common, shadow,
   suspense, bank) for a high-volume product.
6. **Board-approved variant** — your own scenario, ratified at intake.

Choose the scenario whose riskiest claim you can prove in your evidence
slice. The Board rewards a hard claim verified over a broad claim narrated.

## 4. Dossier Standards

- **Citations**: every estate component you rely on is cited by
  `KORE-MODULE-ID` and canonical name. Example style: "evidence anchoring via
  KoreChain (`KORE-MOD-xxxxx`) with ULL double-anchor".
- **Truth-state honesty**: if you depend on a module whose registry states
  show `TEST_ARTIFACTS_PRESENT` but no deployment evidence, say so and design
  for it. Asserting more than the registry proves is a scoring violation.
- **Diagrams**: required for ingress path, ledger flows, and failure
  boundaries. Any format; must be legible and versioned in the dossier.
- **Gates**: reproduce the governance model accurately — which changes are
  gated, which need attested rehearsal, which are never agent-executed.

## 5. Evidence Slice Standards

- Runs entirely in shadow mode: synthetic institutions, test accounts,
  isolated namespaces, sandbox credentials.
- Produces an auditable artefact: event log, reconciled ledger export,
  verification report, or SQL-queryable state — assessable without trusting
  your narration.
- Bounded: one architectural claim, proven. Not a platform rebuild.
- Repeatable: an assessor must be able to re-run it from your runbook.

## 6. Defence Preparation

The Board probes in this order: doctrine → evidence → failure → seams.

- **Doctrine**: recite and apply the pillars — fail-closed, evidence-first,
  gated authority. Expect "where does your design violate X?" traps.
- **Evidence**: you will be asked to produce, live, the proof for a dossier
  claim. If it takes more than two minutes to retrieve, you prepared wrong.
- **Failure**: the Board injects a failure your dossier did not list and
  watches you reason.
- **Seams**: expect cross-family questions — how does your vault design
  interact with Sentinel enforcement? Where does ISO validation stop and
  ledger posting begin?

## 7. Assessment Boundaries

- You may use any tooling that cannot move value: simulators, ledgers in
  sandbox, SQL, static analysis, documentation generators.
- You may NOT: touch production systems, obtain real credentials, or propose
  designs that require ungated financial execution.
- Collaboration: none on the dossier or defence. Faculty may clarify scope.

## 8. Results and Remediation

- **Pass ≥75**: credential issued via korecert, LICK-stamped and anchored.
- **Distinction ≥90**: recorded on the credential transcript.
- **Below 75**: a remediation plan scoped to the failed component(s);
  partial credit persists for passed components for 12 months.
- **Evidence violation**: immediate fail; re-admission requires a new
  nomination.

## 9. Support

Faculty office hours weekly for scope/process questions only. The Board does
not preview dossiers. Technical blockers in the sandbox environment route to
the platform team, not the examiners.
