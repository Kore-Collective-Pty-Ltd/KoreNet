# Kore Academy — Master Architect Capstone — Case Scenarios

## How to Use

Each scenario is an approved capstone brief. Select one at intake (or
propose a variant for ratification). Your dossier addresses every section;
your evidence slice proves the scenario's designated riskiest claim.

---

## Scenario 1 — New Sovereign Corridor (CROSSLINE-ZA)

A new jurisdiction corridor must go live for ZAR-denominated flows between
two synthetic institutions (`SYNTH-ZA01`, `SYNTH-ZA02`) with host-to-host
statement ingestion and a MultiCash-style status rail.

- **Riskiest claim (evidence slice)**: corridor enforces fail-closed on
  malformed `pain.002` status reports — nothing posts on unverified evidence.
- Mandatory dossier depth: bank-node onboarding, host-key/certificate pin
  doctrine, statement→ledger mapping, drift detection.
- Board focus: jurisdiction isolation and data residency boundaries.

## Scenario 2 — Settlement Finality Under Rail Loss (RAILBREAK)

Primary settlement rail is lost between authorisation and confirmation on a
corridor handling 2,000 payments/day. Your design must define finality
semantics, queuing, and reconciliation without double-settlement.

- **Riskiest claim**: zero double-settlement under replay — proven by an
  idempotency + replay drill on synthetic envelopes.
- Mandatory dossier depth: finality definition per rail, UETR continuity,
  suspense ledger behaviour, operator visibility during outage.
- Board focus: where finality is *asserted* vs *proven*.

## Scenario 3 — Institutional Custody Compartment (VAULTBOUND)

Design a KoreVault compartment model for an institutional client with
three jurisdiction-bound compartments, quorum-gated extraction, and a
treaty-governed release condition that cannot be overridden unilaterally.

- **Riskiest claim**: extraction path is unreachable without the full
  quorum — proven by attempting release with each subset of signatories.
- Mandatory dossier depth: APO pipeline inside the vault envelope, custody
  attestation cycle, rehypothecation guard.
- Board focus: lawful authority ordering — who can *never* release.

## Scenario 4 — Fleet-Governed Operations (OPS-PLANE)

Design the operational control plane for a NOC+SOC running settlement,
compliance and treasury lanes: agent fleet, observability, error routing,
and the governance boundary between recommendation and execution.

- **Riskiest claim**: every agent action in the design is either read-only
  observability or passes through a gated, audited surface — proven by an
  action-taxonomy audit of the designed fleet.
- Mandatory dossier depth: AGENTS.md authority model, EventBus routing,
  Teams alerting paths, dual-approval enforcement.
- Board focus: the boundary you would refuse to cross and why.

## Scenario 5 — Ledger Convergence at Volume (FOUR-TRUTHS)

A product writes to four ledger surfaces (common, shadow, suspense, bank).
Design convergence: deterministic replay, divergence detection, break
resolution, and the doctrine that decides which ledger is truth when.

- **Riskiest claim**: divergence detection catches every injected fault
  class — proven by the Station C drill with a defined fault taxonomy.
- Mandatory dossier depth: posting order, idempotent replay, break aging,
  auditor evidence model.
- Board focus: "which ledger is truth" is a design decision, not a bug —
  defend yours.

## Scenario 6 — ISO 20022 Migration Surface (MXSHIFT)

Migrate a synthetic institution from MT-style flows to ISO 20022
(pacs/pain/camt) while in-flight payments must not be lost and downstream
reconciliation must stay continuous across the cutover.

- **Riskiest claim**: cutover window loses zero messages — proven by a
  dual-format drill with before/after reconciliation evidence.
- Mandatory dossier depth: translation surface, UETR propagation through
  translation, dual-running period design, rollback doctrine.
- Board focus: what the migration must never do mid-flight.

---

## Scenario Selection Rubric

| Question | Weight |
|---|---|
| Can you prove its riskiest claim in the sandbox? | 40% |
| Does it exercise ≥4 course families? | 25% |
| Does it have a real failure mode worth defending? | 20% |
| Do you have genuine operational context for it? | 15% |

The Board will not award for breadth alone — a narrow scenario fully proven
outranks a grand one merely described.
