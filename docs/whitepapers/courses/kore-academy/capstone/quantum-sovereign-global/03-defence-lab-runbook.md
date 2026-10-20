# Kore Academy — Master QSG Architect Capstone — Defence Lab Runbook

## Purpose

Governs the evidence-slice stage (weeks 11–24) of the Level-7 capstone.
The slice must prove a *global* claim — federation, isolation,
convergence, continuity or crypto-agility — inside a synthetic
multi-sovereign sandbox.

## Sandbox Boundary (binding)

- Namespaces: `academy-qsg-<candidate-id>-{a,b,c}` — three synthetic
  sovereign tenants with controlled interconnect, no production egress.
- Sovereigns: `SYNTH-SOV-A/B/C` with their own ledgers, keys (dev),
  corridors and evidence stores.
- Mesh: simulated fabric — local brokers, partitioned namespaces, a
  controllable "partition valve" (kill script) for continuity drills.
- Money movement: **none**; all value simulation is ledger-arithmetic on
  synthetic positions.

## Lab Stations

### Station G — Federated Isolation Drill

Prove tenant isolation under federation.

1. Stand up three synthetic sovereigns with a shared simulated mesh
   broker and isolated data planes.
2. Attempt cross-tenant evidence reads from SOV-A to SOV-B — must fail
   closed at the boundary you designed.
3. Produce the treaty surface: the exact shared surface and the denied
   set.
4. **Evidence**: isolation test log + treaty matrix (allowed/denied).

### Station H — Convergence Audit Toolchain

Prove the estate stays classified.

1. Load the module registry; classify every unit into runtime-
   orchestrated / runtime-integrated / indexed-only.
2. Run the SQL audit surface (`Scripts/build_estate_audit_sql.py` or
   equivalent) and reconcile: runtime + indexed + unclassified = total.
3. Introduce a deliberately misclassified unit into a copy; show your
   toolchain catching it.
4. **Evidence**: classification report + reconciliation verdict + the
   caught injection.

### Station I — Partition & Continuity Drill

Prove global continuity doctrine.

1. Simulate mesh partition between SOV-A and the fabric (kill valve).
2. Show detection ordering: which monitor fires, in what sequence.
3. Demonstrate out-of-band relay activation and recovery ordering —
   which services return first and why.
4. **Evidence**: partition timeline + detection order + recovery log.

### Station J — Crypto-Agility Demonstration

Prove quantum-readiness doctrine.

1. Issue and rotate dev signing keys across two synthetic sovereigns.
2. Demonstrate a hybrid-signature envelope (classical + secondary
   signature verified together).
3. Show the estate refusing an envelope signed with a retired key.
4. **Evidence**: rotation log + hybrid envelope + rejection record.

### Station K — Federated Reconciliation

Prove cross-sovereign ledger truth.

1. Post synthetic inter-sovereign flows (SOV-A ↔ SOV-B) through the
   simulated fabric.
2. Reconcile across both ledgers with a break taxonomy.
3. Show a break resolved by treaty rule, not by ad-hoc edit.
4. **Evidence**: federated recon report + treaty-rule resolution log.

### Station L — Governance Federation

Prove the authority model scales.

1. Model the gate hierarchy: which actions are locally gated, which
   globally, which never agent-executed.
2. Simulate a kill-switch event; show halt ordering across tenants.
3. Demonstrate an action rejected for lacking attested rehearsal.
4. **Evidence**: gate matrix + kill-switch drill log + rejection record.

## Evidence Pack Assembly

```
evidence-pack/
  manifest.json          # artefacts + sha256 + station mapping
  station-g/ ... station-l/
  limits.md              # what the slice did NOT prove — required
  defence-brief.md       # 6-page sovereign summary
```

`limits.md` is mandatory at L7: the Board scores honesty about unproven
claims as highly as the proofs themselves.

## Grading Rubric (slice = 30%)

| Criterion | Weight |
|---|---|
| Global claim actually proven | 35% |
| Isolation and boundary integrity | 20% |
| Evidence quality and re-runnability | 20% |
| Limits honesty | 15% |
| Runbook clarity | 10% |

## Safety Notes

- If a station seems to need real mesh or vault access, the design is
  wrong — escalate to faculty, never improvise access.
- Synthetic sovereigns are disposable; all artefacts are wiped 90 days
  post-defence.
