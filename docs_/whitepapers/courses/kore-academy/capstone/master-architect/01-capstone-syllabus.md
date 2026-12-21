# Kore Academy — Master Architect Capstone (KCERT-MASTER-ARCHITECT) — Syllabus

## 1. Abstract

The KoreNet Master Architect capstone is the terminal assessment of the Kore
Academy ladder. It is not a course of instruction: it is a governed design
engagement in which the candidate must conceive, document, partially
implement, and defend a sovereign architecture spanning the full estate —
core platform, identity and signing, custody and treasury, ledger/chain/bridge,
compliance and enforcement, observability and operations, and settlement card
rails.

The credential is earned by defence, not attendance. The candidate produces a
design dossier, a working evidence slice, and sits a Board of Examiners
defence. Every claim in the dossier must be traceable to the estate — to a
`KORE-MODULE-ID` in the Universal Module Registry, a truth state, or a
verified artifact — because a Master Architect who cannot be audited is not a
Master Architect.

## 2. Sovereign Pillars

1. Architecture is constitutional: it either preserves fail-closed doctrine or
   it is rejected.
2. Every design claim carries registry-grade evidence or is struck from the
   record.
3. Money movement, settlement and ledger state changes remain gated — a
   capstone never gains authority the doctrine does not grant.
4. Cross-family coherence is the test: seams between families are where
   sovereign designs fail.
5. The estate is the syllabus: the candidate is examined against the live
   module registry, not a static textbook.

## 3. Credential Identification

| Field | Value |
|---|---|
| Certification | `KCERT-MASTER-ARCHITECT` |
| Programme | Kore Academy — Capstone |
| Level | 6 — Master Architect |
| Course | `KAC-CAPSTONE-MASTERARCHITECT` |
| Defence examination | `KAC-CAPSTONE-MASTERARCHITECT-MOCK` |
| Engagement length | 24 weeks |
| Dossier weight | 30% |
| Evidence-slice weight | 30% |
| Board defence weight | 40% |
| Pass threshold | 75% |
| Distinction threshold | 90% |

## 4. Admission Requirements

- Architect credential (`KN-X-*`) on any Kore Academy track.
- 48 months aggregate sovereign operating experience.
- One authored and ratified sovereign design document on the record.
- Board of Examiners nomination with a seconding officer.
- Kore Nation Bond of Honour current.

## 5. Capstone Structure

### 5.1 Design Dossier (30%)

A single coherent architecture proposal for an approved sovereign scenario.
Mandatory sections:

1. Problem statement and operating context (corridor, jurisdiction, volume).
2. Reference architecture — component selection with `KORE-MODULE-ID`
   citations for every estate component claimed.
3. Control-boundary model — where fail-closed stops live, which gates hold
   money movement, which identities may arm them.
4. Data and ledger design — ledger types in play, reconciliation surfaces,
   evidence retention.
5. Failure and divergence analysis — at least six engineered failure modes
   with detection, containment and recovery paths.
6. Compliance and sovereignty posture — jurisdiction isolation, data
   residency, audit evidence model.
7. Operations design — observability, SLOs, runbook coverage, on-call
   doctrine.
8. Evolution plan — how the design absorbs new modules and corridors without
   architectural regression.

### 5.2 Evidence Slice (30%)

A bounded working implementation proving the riskiest architectural claim —
executed in shadow mode on synthetic data only. Acceptable forms: a corridor
simulation, a reconciliation harness, a signing/envelope toolchain, an
observability pack, or a governance workflow. The slice must emit auditable
evidence (event log, anchoring, or SQL-verifiable state).

### 5.3 Board Defence (40%)

A 120-minute oral defence before the Board of Examiners: 30 minutes of
presentation followed by 90 minutes of cross-examination covering doctrine,
evidence integrity, failure reasoning, and cross-family seams.

## 6. Topic Domains (all must be touched)

- KoreNet.API ingress and entitlement policy
- LICK signing discipline and key custody
- KoreVault custody and APO spendability pipeline
- Ledger topology: common, shadow, suspense, convergence doctrine
- KoreChain anchoring, validators and external proofs
- KoreBridge atomic settlement
- ISO 20022 message lifecycle (pacs/pain/camt)
- Sentinel enforcement and compliance doctrine
- EventBus domain events and error routing
- Fleet-agent governance per AGENTS.md (orchestration authority, gating)
- KoreAcademy/korecert credential issuance model

## 7. Integrity Rules

- No production paths, keys, corridors or counterparties — synthetic
  institutions and sandbox namespaces only.
- No financial-execution capability; the evidence slice must be incapable of
  moving value.
- All citations verified against `estate/korenet_module_registry.json`;
  unverifiable claims are scored as absent.
- Plagiarised or AI-ungoverned dossiers fail closed at intake review.

## 8. Closing Statement

The KoreNet Master Architect credential certifies that its holder can be
trusted with the constitution of the estate: to design what new modules join,
and to say — with evidence — why they may not.
