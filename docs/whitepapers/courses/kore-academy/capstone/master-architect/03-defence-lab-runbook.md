# Kore Academy — Master Architect Capstone — Defence Lab Runbook

## Purpose

This runbook governs the evidence-slice stage (weeks 9–18). It defines the
sandbox boundary, the six lab stations, and the evidence pack each station
must emit. Everything here is shadow mode: synthetic institutions, isolated
namespaces, no production reach.

## Sandbox Boundary (binding)

- Namespace: `academy-capstone-<candidate-id>` — isolated, no egress to
  production hosts.
- Data: synthetic banks (`SYNTH-*` BICs), test accounts, generated ledgers.
- Signing: dev LICK key only (`KORENET_LICK_HMAC_KEY=dev`), never a vault key.
- Money movement: **none**. Any slice capable of initiating a real
  transaction is disqualified.

## Lab Stations

### Station A — Corridor Simulation

Simulate a payment corridor end-to-end on synthetic ISO 20022 flows.

1. Generate `pacs.008` and `pain.001` message sets for 3 synthetic
   institutions.
2. Route them through a simulated RailDispatcher with corridor filters.
3. Emit `pacs.002` settlement confirmations with UETR continuity.
4. **Evidence**: message set + routing trace + UETR continuity report.

### Station B — Signing & Envelope Discipline

Prove the signing boundary holds.

1. Sign outbound envelopes with the dev LICK key; verify inbound.
2. Demonstrate rejection of an unsigned/altered envelope (fail-closed).
3. Show timestamp/nonce replay protection firing.
4. **Evidence**: signed envelope set + rejection log excerpts.

### Station C — Ledger Convergence Drill

Prove multi-ledger truth.

1. Post 200 synthetic entries across common, shadow and suspense ledgers.
2. Inject 5 deliberate divergences (amount, currency, missing, duplicate,
   ordering).
3. Run reconciliation; produce a break report and resolution path.
4. **Evidence**: reconciled extract + break report + resolution ledger.

### Station D — Evidence Anchoring

Prove provenance.

1. Anchor your Station A–C artefacts to the local ULL anchor surface
   (deterministic HMAC envelope).
2. Produce the provenance chain: source → anchor → proof.
3. Re-verify an anchor in a fresh process to show determinism.
4. **Evidence**: anchor IDs + provenance chain + re-verification output.

### Station E — Failure & Observability Drill

Prove the design under stress.

1. Kill a simulated rail mid-flight; show detection and containment.
2. Emit domain events + error routing to a local event sink; show
   correlation IDs across the failure.
3. Produce a monitoring pack (counters, health envelope) for the drill.
4. **Evidence**: failure timeline + event log + health/metrics snapshot.

### Station F — Estate Verification

Prove registry-grade honesty.

1. Load `estate/korenet_module_registry.json`; cite at least 15
   `KORE-MODULE-ID`s used in your dossier.
2. For 5 of them, show the truth states you relied on and why they were
   sufficient (or what you designed around).
3. Optionally run `Scripts/build_estate_audit_sql.py` and attach the
   SQL-audit verdict.
4. **Evidence**: citation table + truth-state justification + audit output.

## Evidence Pack Assembly

Consolidate into `evidence-pack/` with an index manifest:

```
evidence-pack/
  manifest.json          # artefact list + sha256 + station mapping
  station-a/ ... station-f/
  defence-brief.md       # 4-page summary for the Board
```

The manifest is hashed and referenced in your dossier; any artefact change
after submission is detected by hash mismatch — re-issue the manifest rather
than editing silently.

## Grading Rubric (slice = 30%)

| Criterion | Weight |
|---|---|
| Claim actually proven (not narrated) | 40% |
| Fail-closed integrity of the slice | 20% |
| Evidence quality and re-runnability | 20% |
| Truth-state honesty vs registry | 10% |
| Runbook clarity for assessor re-run | 10% |

## Safety Notes

- If a station appears to need a production credential, stop — the design is
  wrong, not the sandbox. Report the boundary to your faculty contact.
- All artefacts live under the capstone namespace and are wiped 90 days
  after the defence completes.
