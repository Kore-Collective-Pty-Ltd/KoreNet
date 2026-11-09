# Gate 5 — chainAdmission

> Requirement: Chain-specific admission, stake, identity, and protocol conformance evidence.

**Status: PARTIAL** (1 of 10 Tier-1 chains has on-chain admission evidence)

## What admission means per chain

Deploying a pod named "validator" is not admission. Chain-native admission
requires chain-specific proof: stake bonded, identity registered in the
validator set, protocol conformance (correct client version/fork), and the
chain actually accepting the node's participation.

## Evidence produced

### korechain — OBSERVED (awaiting independent attestation)

- `Infrastructure/blockchain/korechain-genesis/bootstrap-evidence.yaml`:
  live `korechain-validator` StatefulSet 3/3 for 18d; real Clique genesis with
  3 genesis authorities decoded from extraData; 5 funded alloc accounts
- Signer custody verified via AKV binding (Gate 3)
- Live validator rotation documented: sole live validator
  `0xc031848fA5e72360b31eBbFD817a87C86409816A` (KoreSafe-held) — chain-state truth
  via `clique_getSigners`, not config files

### Tier-1 native client implementations — rendered, NOT admitted

| Chain | Implementation | Admission gap |
|---|---|---|
| ethereum | `ethereum-node` chart (real Geth, digest-pinned) | Execution node ≠ validator. PoS admission requires 32 ETH deposit + BLS keys (Gate 3) — not applicable to an EL/CL *node*; document scope |
| bsc | `native-chain-node` + `values-bsc.yaml` | Validator admission = BNB stake + `createValidator` gov tx — not performed (by design; signing disabled) |
| polygon | `native-chain-node` + `values-polygon.yaml` (Bor+Heimdall) | Admission = MATIC stake on Ethereum L1 + Heimdall `staking` tx — not performed |
| tron | `native-chain-node` + `values-tron.yaml` | Admission = SR candidacy + vote weight — not performed |
| avalanche | `native-chain-node` + `values-avalanche.yaml` | `staking-enabled=false` in overlay — admission = `addValidator` P-chain tx — not performed |
| arbitrum | `native-chain-node` + `values-arbitrum-nitro.yaml` | Arbitrum has no public validator admission (permissioned validator set) — document exemption or T1 scope reduction |
| quorum / besu | `ADAPTER_REQUIRED_UNVERIFIED` | No adapter, no membership — zero admission evidence by definition |

## Honest scope note

For several chains, "validator admission" is the wrong frame — a T1 *core node
quorum* (9 archive nodes) plus attestation-only validators may be the intended
posture. The gate text demands admission/stake/identity evidence **if** the
fleet claims chain-native validation. If T1 is attestation-only, the correct
action is amending the gate requirement (owner decision), not faking admission.

## Acceptance criteria (if chain-native validation is intended)

- [ ] Per-chain: on-chain tx proving admission (deposit/stake/proposal tx hash + explorer link)
- [ ] `clique_getSigners` / chain equivalent shows the registered identity
- [ ] Protocol conformance: client version ≥ chain's current required fork
- [ ] For chains with no public admission path: written exemption or replacement chain approved by owner

## Re-verify

```bash
# korechain live signer set (chain-state truth)
kubectl exec -n korechain-mainnet korechain-validator-0 -- curl -s -X POST \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","method":"clique_getSigners","params":["latest"],"id":1}' \
  http://127.0.0.1:8545
```
