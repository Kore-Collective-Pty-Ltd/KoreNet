# INFORMATION GENESIS MODEL

**Spec §6, §57, §84.**

## `GenesisRecord` (`src/KoreNet.Qgm/Domain/Genesis.cs`)

Every significant datum can answer: where it originated, who created it, when, under
which authority/mandate/jurisdiction, in which system, and what its original and
current hashes are.

Fields: genesisId, koreId, sourceAuthority, sourceInstitution, sourceSystem,
createdAt, createdBy, originalHash, currentHash, transformationChain[], trustAnchorId,
mandateId, jurisdiction, classification, retentionPolicy, evidenceReferences[].

## `KoreInformationGenesisFabric` (`src/KoreNet.Qgm/Genesis/`)

- `CreateGenesisAsync` — hash-chains each new record to the KoreID's previous genesis
  tip (`SHA256(prevTip|contentHash)`), making provenance order tamper-evident. Emits
  `KRPT.GENESIS_RECORD.CREATED`. (Named GENESIS_RECORD to avoid colliding with the
  existing chain-genesis `KRPT.GENESIS.*` family.)
- `RecordTransformationAsync` — appends a `GenesisTransformation` (who/policy/when/
  resulting hash) and rolls `CurrentHash` forward. Emits
  `KRPT.GENESIS_RECORD.TRANSFORMATION_RECORDED`.
- Append-only: there is no delete or rewrite path. Fails closed on unknown genesisId.

## Observation → Genesis (§57)

`KoreObservabilityFabric.RecordObservationContextAsync` and `KoreInfinityLoop` write a
genesis record for every observation — so every final state traces
Finality → Evidence → Observation → Entanglement → KoreID → Genesis (§84).
