# Kore Academy — Master QSG Architect Capstone — Global Case Scenarios

## How to Use

One scenario per candidate, ratified at intake with a scope treaty. Each
defines a global design problem and the riskiest claim your evidence slice
must prove.

---

## Scenario 1 — Tri-Sovereign Settlement Federation (TRISOV)

Design a settlement federation for three synthetic sovereigns
(`SYNTH-SOV-A/B/C`): shared mesh fabric, isolated data planes, cross-
sovereign finality for inter-sovereign payments, and per-tenant audit
sovereignty.

- **Riskiest claim**: inter-sovereign settlement finalises with zero
  cross-tenant data exposure — proven by a federated flow drill with the
  treaty matrix enforced and measured.
- Mandatory depth: node hierarchy (edge/bank/super/validator), bridge
  doctrine, evidence portability vs residency.
- Board focus: what is shared, what is treaty-gated, what can never be.

## Scenario 2 — Estate-Wide Quantum Migration (HARVEST)

A harvest-now-decrypt-later adversary is assumed. Design the crypto-
agility doctrine for the whole estate: hybrid signatures, key ceremony,
migration ordering across 10,000+ modules, and the "never mid-flight"
rules.

- **Riskiest claim**: envelope verification holds under hybrid signing
  during migration — proven by Station J drill including retired-key
  rejection.
- Mandatory depth: crypto inventory, primitive agility surface, key
  ceremony across jurisdictions, LICK evolution path.
- Board focus: migration ordering — what moves first and what must not.

## Scenario 3 — Global Continuity Doctrine (DARKMESH)

Design for simultaneous regional loss + mesh partition: the estate
degrades in a defined order, routes via out-of-band relay, and recovers
in a defined order — with no silent divergence between sovereigns.

- **Riskiest claim**: detection ordering and recovery ordering hold under
  a real partition drill — proven at Station I.
- Mandatory depth: oob relay doctrine, degraded-mode catalogue, replay/
  catch-up doctrine, divergence detection post-rejoin.
- Board focus: what you deliberately degrade first, and who decides.

## Scenario 4 — Sovereign Secession (SEVERANCE)

Design the doctrine for a sovereign tenant exiting the federation:
evidence portability, key destruction, routing teardown, residual-trust
elimination — while the remaining federation keeps running.

- **Riskiest claim**: post-exit, the departed sovereign's credentials and
  routes fail closed everywhere — proven by an exit drill with attempted
  post-exit calls.
- Mandatory depth: treaty termination, evidence ownership, revocations
  propagation, audit continuity for historical flows.
- Board focus: residual trust — the trust that survives the exit by
  accident.

## Scenario 5 — Estate Convergence Assurance (TRUTHPLANE)

Design the continuous-audit fabric for a 10,000+ module estate:
discovery → classification → convergence → monitoring, with the
unclassified set provably at zero and drift detected before it ships.

- **Riskiest claim**: a deliberately misclassified or unregistered unit
  is caught by the toolchain — proven by Station H with a live injection.
- Mandatory depth: registry doctrine, truth-state policy, SQL audit
  surface, alert routing on drift, PRODUCTION_VERIFIED discipline.
- Board focus: audit sovereignty — who audits the auditors.

## Scenario 6 — Board-Ratified Variant (OPEN)

Propose your own global problem at intake with a written scope treaty:
the claim, the boundary, the proof. Ratification requires the claim to be
global (multi-tenant/mesh/federation), provable in shadow mode, and not
duplicative of Scenarios 1–5.

---

## Scope Treaty Template (intake)

```yaml
scenario: <id or OPEN-variant name>
global_claim: <the one claim the slice will prove>
sovereigns: <count + isolation model>
slice_boundary: <what is in scope to build>
out_of_scope: <explicit exclusions>
limits_foreseen: <top 3 expected limits>
evidence_form: <what the Board will verify>
```

The treaty is part of the dossier; scope drift requires re-ratification.
