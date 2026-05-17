# Dissolution Claim Evidence Pack

This evidence pack fixes the audit format for non-token dissolution claims that are converted into KoreStable or retired into the M0 layer.

## Scope

Use this pack for:

- TRNS claims
- hash-backed claims
- legacy instruments that are not already ERC-20 style balances

The on-chain registry receives a `bytes32 evidenceHash`. In this repo, the operational script computes that value as:

`keccak256(canonical-json({claim,evidence,attestation}))`

Canonical JSON means:

- object keys are sorted lexicographically at every depth
- arrays keep their original order
- `undefined` values are omitted
- the serialized string contains no extra whitespace

Artifact-level digests inside the pack should remain `sha256` so external files and signed documents can be checked independently of the on-chain hash.

## Files

- `dissolution_claim_evidence_pack.schema.json` defines the pack shape
- `dissolution_claim_evidence_pack.example.json` shows a runnable template and defaults to the generic dispatcher
- `dissolution_claim_evidence_pack.m0.example.json` shows a direct M0-retirement template and defaults to the generic dispatcher
- `KoreNet.Blockchain/scripts/dissolve-claim.js` dispatches to the correct on-chain path from `claim.targetAsset`
- `KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js` reads the pack, derives the hash, optionally registers reserve backing, registers the claim, and dissolves it into KoreStable
- `KoreNet.Blockchain/scripts/dissolve-claim-to-m0.js` reads the same pack format and retires the claim into the M0 ledger path without minting KoreStable
- `KoreNet.Blockchain/scripts/derive-dissolution-pack.js` regenerates the deterministic `derived` values from a draft pack

## Operational Flow

1. Fill out an evidence pack that matches the schema.
2. Set `claim.targetAsset` to `KoreStable` for mint flows or `M0Retirement` for direct retirement flows.
3. If reserve capacity is not already present, set `reserveAttestation.registerOnchain` to `true` and provide the reserve attestation fields.
4. Regenerate the deterministic derived values before submission:

```powershell
$env:DISSOLUTION_PACK="..\docs\dissolution_operations\dissolution_claim_evidence_pack.example.json"
npx hardhat run scripts/derive-dissolution-pack.js --network localhost
```

5. Run one of the operational scripts:

```powershell
$env:DISSOLUTION_PACK="..\docs\dissolution_operations\dissolution_claim_evidence_pack.example.json"
npx hardhat run scripts/dissolve-claim-to-korestable.js --network localhost
```

Or let the wrapper choose from `claim.targetAsset`:

```powershell
$env:DISSOLUTION_PACK="..\docs\dissolution_operations\dissolution_claim_evidence_pack.example.json"
npx hardhat run scripts/dissolve-claim.js --network localhost
```

The packaged example JSON files are configured for this generic path in `execution.script`.

```powershell
$env:DISSOLUTION_PACK="..\docs\dissolution_operations\dissolution_claim_evidence_pack.m0.example.json"
npx hardhat run scripts/dissolve-claim-to-m0.js --network localhost
```

6. Capture the printed JSON summary with the claim state, consume reference, tx hashes, and resulting counters for the audit trail.

## Hash Discipline

Treat the following sections as immutable once attested:

- `claim`
- `evidence`
- `attestation`

The `execution` and `derived` sections are operational metadata and must not be included in the on-chain evidence hash.

The `derive-dissolution-pack.js` helper can print the recomputed values or update the file in place with `--write`.