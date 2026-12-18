# Gate 3 — per-chain signer key designs (Tier-1)

Supplement to `03-hsm-nonexportable-key.md`. Design only — no key material
exists and none is created here. Common contract for every chain: **key is
generated inside the HSM (`exportable: false`); pods receive a signer endpoint,
never key bytes.** Custody target is Azure Key Vault Managed HSM via the
existing `koreconfigsa` SecretProviderClass/workload-identity pattern (as
verified for korechain), or a remote signer (web3signer + AKV) where the
client requires it.

| Chain | Key type | Consensus signing surface | Custody design | Notes |
|---|---|---|---|---|
| bitcoin | N/A — Core has no consensus signing | none | **Exemption needed**: T1 role is full-node attestation, not validation. `signrawtransaction`/wallet disabled. | Owner sign-off or T1 substitution |
| ethereum | BLS12-381 (EIP-2335) | attestation + proposal | web3signer + AKV Managed HSM; slashing DB per gates 4/8 | Requires Gate 5 deposit decision (32 ETH/validator) |
| binance_smart_chain | secp256k1 | block seal signing | AKV `EC-HSM` key + BSC `miner` via remote signer shim | Admission = BNB self-stake + `createValidator` tx |
| solana | ed25519 vote + identity | vote signing | AKV HSM does NOT support ed25519 natively — requires remote signer w/ HSM backing (e.g. Fortanix/Anjuna) or documented exception | Gap flagged; no silent fallback to in-pod keys |
| cardano | ed25519 + KES/VRF (evolving op keys) | block production | KES keys rotate (90d); requires cardano-specific KES rotation runbook + non-exportable cold root in HSM | Rotation automation is the hard part |
| ripple | ed25519 validator token | validation msgs | same ed25519 gap as solana | `validator_token` generated once; can stay operator-held offline |
| polkadot | sr25519/ed25519 session keys | BABE/GRANDPA | session keys generated on-chain `session.setKeys`; node-side only — remote-signer support immature | Admission = bond + `validate` tx; may warrant exemption (T1 role = full node) |
| avalanche | BLS (staking proofs) | `addValidator` signature one-time | One-time signing op can run from a secured operator box w/ HSM; node itself is non-signing thereafter | Lowest ongoing surface |
| polygon | secp256k1 (Bor) + ed25519 (Heimdall) | Bor seal + Heimdall votes | split custody: Bor key AKV EC-HSM; Heimdall has ed25519 gap (as solana) | Admission = MATIC stake on L1 + Heimdall tx |
| tron | secp256k1 | block production | AKV `EC-HSM` + java-tron `--key` shim via signer proxy | Admission = SR candidacy + votes |

## Honest gaps recorded

1. **ed25519 chains (solana, cardano, ripple, polkadot, polygon-heimdall)**:
   AKV Managed HSM has no native ed25519 signing. Options: (a) remote signer
   backed by an HSM that supports ed25519, (b) documented exemption +
   T1 redefinition to non-signing attestation. Decision required — owner.
2. **bitcoin/polkadot/arbitrum-style chains** have no or nonstandard public
   validator admission; the "T1 signing quorum" framing may be wrong for them.
   Exemption or substitution is an owner decision, not an agent's.
3. Every row above is a **design**, not a claim. No gate flips on this file.
