# Kore Academy — Identity, Signing and Access — Engineer (KN-E-IAS) — Case Defence Scenarios

## 1. Abstract

These case scenarios test the engineer's ability to defend redesign decisions in
the IAS track when operational evidence shows control weakness or ambiguity.

## 2. Sovereign Pillars

1. Engineers must justify both the control and the recovery path.
2. Incidents are opportunities for sharper boundaries, not looser ones.
3. Evidence continuity cannot be traded for implementation speed.
4. Chain anchoring and retention are architectural concerns.
5. Bond of Honour implications must be stated when operator conduct contributed.

## 3. Case Defence Format

Candidates receive a complex failure narrative, then defend diagnosis,
containment, redesign, and evidence consequences before a panel.

## 4. Cases

### C-IAS-E-01 — Revocation cache split-brain

Scenario: two corridor regions disagree about revocation freshness and one
region continues admitting requests already denied in the other.

Model defence path: contain the admitting region, freeze affected authorities if
needed, reconcile authoritative revocation state, preserve evidence, and redesign
propagation observability.

### C-IAS-E-02 — Overbroad restoration workflow

Scenario: an automated restoration path reinstates historical corridor scopes
after successful device re-attestation without checking later policy changes.

Model defence path: suspend the workflow, narrow restoration, re-evaluate all
restored scopes, and redesign the approval boundary.

### C-IAS-E-03 — Proof anchor present, dossier incomplete

Scenario: a material denial was anchored on KoreChain, but the archive dossier
lacks the behavioural telemetry that justified the denial.

Model defence path: classify the evidence gap, prevent similar incomplete packs,
and explain why immutable anchoring does not cure incomplete collection.

## 5. Composite Defence Drill

Combine split-brain revocation with overbroad restoration so the candidate must
sequence containment before redesign.

## 6. Evidentiary Recording and Retention

All defended cases must cite expected artefacts, retention impact, and whether
KoreChain anchoring is mandatory, recommended, or already complete.

## 7. Closing Statement

Engineer viva success depends on showing that redesign strengthens sovereign
control rather than masking failure.