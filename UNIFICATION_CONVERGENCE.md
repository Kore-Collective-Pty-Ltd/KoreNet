# UNIFICATION & CONVERGENCE

**Spec §31–§42, §85.**

## Unification — `KoreUnificationFabric` (`src/KoreNet.Qgm/Unification/`)

Resolves all authorised representations of a KoreID into one coherent
`KoreIdUnifiedState` (§31): identityState, passportState, genesisState,
entanglementState, awarenessState, presenceState, observationState, authorityState,
trustState, topology states, monetaryState, ledgerState, settlementState, riskState,
evidenceState, lastUnifiedAt, policyVersion.

Logical, not centralising (§32): `SourcePointers` carries counts/references/hashes —
authoritative records stay at their authoritative sources. Emits
`KRPT.UNIFICATION.STARTED` / `.COMPLETED`.

## Convergence — `KoreConvergenceEngine` (`src/KoreNet.Qgm/Convergence/`)

Evaluates all §33 domains and issues a signed `KoreConvergenceCertificate` (§41):

| Domain | Rule implemented |
|---|---|
| Identity (§34) | facets consistently resolve; revoked facets → partial; none → reobserve |
| Trust (§35) | entanglement mandates effective; `RequiresReattestation` propagates |
| Presence (§36) | same-kind ACTIVE at two nodes → CONTRADICTED (impossible presence) |
| Observation (§37) | cross-observer outcome agreement; POSTED-vs-NOT_POSTED → CONTRADICTED |
| Authority | active entanglement without mandate → DIVERGENT |
| Monetary (§38) | §26 truth-candidate rule; missing legs → partial; breaks → contradicted |
| Ledger | POSTED vs NOT_POSTED on core/common views |
| Settlement | settlement view corroborated by external rail evidence |
| Topology (§39) | every entanglement path hop must exist on its plane |
| Temporal (§40) | SETTLED/POSTED/CREDITED before genesis → CONTRADICTED |
| Evidence | assertions must carry evidence hashes; genesis must exist |

Aggregate precedence: CONTRADICTED > REQUIRES_REATTESTATION > DIVERGENT > STALE >
REQUIRES_REOBSERVATION > PARTIALLY_CONVERGED > CONVERGED. Each verdict emits its
§61 KRPT event.

## The recursive loop (§42/§86)

`KoreInfinityLoop.RunPassAsync` = OBSERVE → RESOLVE → UNIFY → COMPARE → CONVERGE →
ATTEST → RECORD → re-evaluate entangled KoreIDs (returned for the scheduler; one
bounded pass per call).

## Distinction (§85)

A KoreID may be **unified** but not **converged**; a transaction may **converge**
operationally yet lack legal **finality** (KSSCP `FinalityConsensusEngine`). The
three states are deliberately separate fields/certs.
