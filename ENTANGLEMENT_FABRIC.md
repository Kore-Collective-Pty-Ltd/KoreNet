# ENTANGLEMENT FABRIC

**Spec §7–§10, §43, §52.**

"Entanglement" is an architectural analogy for cryptographically recorded, typed,
legitimate relationships — not quantum mechanics. The existing HMAC pairing binding
(`KoreID.Module/Services/KoreIdEntanglementService.cs`) remains the cryptographic
binding primitive; `src/KoreNet.Qgm/Entanglement/KoreEntanglementFabric.cs` models
what the relationship means.

## `EntanglementRecord` (`Domain/Entanglements.cs`)

First-class: every relationship gets its own `EntanglementKoreId`
(`KID-E-<sha256[16]>`, deterministic from ordered parents + type + purpose).

Fields per §8: parentKoreIdA/B, relationshipType, purpose, trustAnchorId, mandateId,
delegationId, jurisdiction, allowedFacets, createdAt, first/lastObservedAt,
validFrom/validUntil, physicalPath / logicalPath / monetaryPath / trustPath,
genesisHash, evidenceRefs, currentState.

## Relationship types (§9)

Closed enum — a relationship never implies more authority than encoded:
`Owns, Controls, Represents, MayAttestFor, MayObserve, MaySettleFor,
MayRequestSettlementFor, MayPostFor, MayCommunicateWith, MayAccessLedger,
MayAccessNostro, MayDiscloseTo, IsBeneficiaryOf, IsSourceOf, IsSettlementFor,
IsEvidenceFor, IsDelegatedBy, IsTrustedBy, IsParticipantOf`.

## Operations

- `CreateEntanglementAsync` → `KRPT.ENTANGLEMENT.CREATED`
- `RevokeAsync` → `KRPT.ENTANGLEMENT.REVOKED` (permanent)
- `PropagateTrustChangeAsync` (§43) — a material change to one KoreID marks dependent
  ACTIVE entanglements `RequiresReattestation` and emits `KRPT.ENTANGLEMENT.CHANGED`
  + `KRPT.CONVERGENCE.REATTEST`. Historical state is preserved.
- `RecordObservationAsync` (§10) — every observation of a relationship is an
  `ObservationRecord` with its own `ObservationKoreId`; emits
  `KRPT.ENTANGLEMENT.OBSERVED` + `KRPT.OBSERVATION.COMPLETED`; updates
  first/lastObservedAt without touching history.

## Anomaly detection (§52)

`EntanglementAnomalyDetector` learns a KoreID's baseline (logical/monetary paths,
jurisdictions) and flags departures (`new-logical-path`, `new-monetary-path`,
`new-jurisdiction`) as `KRPT.ENTANGLEMENT.ANOMALY` with `PREDICTED` classification —
raising the verification bar, never asserting fraud.
