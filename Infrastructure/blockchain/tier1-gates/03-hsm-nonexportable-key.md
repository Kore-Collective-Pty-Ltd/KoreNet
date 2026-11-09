# Gate 3 — hsmNonExportableKey

> Requirement: Per-validator non-exportable HSM key and attested signer integration.

**Status: PARTIAL** (1 of 10 Tier-1 chains has a verified non-exportable key binding)

## Evidence produced

### korechain — VERIFIED BINDING (pre-existing)

From `universal-chain-services.omegafinal.yaml` `keyCustody`:

- Key Vault: `koreconfigsa` (Azure Key Vault, HSM-backed tier in use for signing keys)
- `privateKeyExportAllowed: false`
- SecretProviderClass: `korechain-besu-kv` — secrets mounted via CSI, never written to etcd-encrypted Secrets
- Kubernetes Secret mirror: `korechain-besu-keys` (objects: `KORECHAIN-SIGNER-KEY`, `KORECHAIN-DEPLOYER-KEY`)
- Workload identity SA: `korechain-besu` — no node-level credential
- Chart enforces fail-closed: `values.yaml` comments document deliberate removal
  of the signer-key env fallback (an earlier value hardcoded the public Hardhat
  test key — rotated out 2026-09-06; fallback would have halted block production)
- Evidence: `Infrastructure/blockchain/korechain-genesis/bootstrap-evidence.yaml`

### Other 9 Tier-1 chains — NO SIGNER KEY DESIGN

bitcoin, ethereum, bsc, polygon, tron, avalanche, arbitrum, solana, cardano +
every remaining T1 chain: no per-validator key spec exists. Tier-1 validator
Deployments render `CONSENSUS_SIGNING=disabled` and carry no key mounts —
correct today, and it means this gate cannot pass until per-chain key designs
exist.

## Per-chain key design requirements (spec — to implement per chain)

| Chain | Signer key type | Custody target |
|---|---|---|
| ethereum | BLS12-381 validator key (EIP-2335 keystore) | AKV Managed HSM via remote signer (web3signer) — key never in pod |
| bitcoin | N/A as consensus signer (Core has no PoS keys) — T1 role is full-node attestation | document exemption or replace chain in T1 |
| bsc/polygon/etc. | secp256k1 consensus key per chain rules | AKV Managed HSM `EC-HSM` key + chain-specific signer shim |
| korechain | secp256k1 Clique signer | DONE (binding verified) |

Design principle (must hold for all): **key material never leaves the HSM;
pods receive only a signer endpoint** (web3signer/AKV sign API), not bytes.

## Acceptance criteria

- [ ] Per-T1-chain signer key generated inside HSM (`exportable: false`), attestation report on file
- [ ] Signer integration attested end-to-end: pod → signer endpoint → signed block header observed, zero key material in pod spec/volumes/env
- [ ] Key-rotation runbook per chain, executed once in shadow mode
- [ ] For chains where chain-native signing is structurally N/A (bitcoin Core), documented exemption or T1 substitution approved by owner

## Re-verify (korechain)

```bash
kubectl get secretproviderclass korechain-besu-kv -n korechain-mainnet -o yaml
az keyvault key show --vault-name koreconfigsa --name KORECHAIN-SIGNER-KEY --query key.kty
```
