# Monetary Layer V2 — Proposed Transaction Bundle (PREPARED, NOT BROADCAST)

Date: 2026-11-17 · Status: **DOCUMENTED — awaiting governance/multisig authorization**
Governance decision recorded: **Option C — full reset and re-issue** (owner-directed).
wKUSDv2 direction: burn/redeem into usable canonical coin rather than stranded burn.

## Verified on-chain constraints (Ethereum mainnet)

| Fact | Evidence |
|---|---|
| KUSDv2 `0x199A…bba1` supply 10,060,750,000 | totalSupply, 6dp |
| KSOVv2 `0x5b61…F50b` supply 60,750,000 | totalSupply, 6dp |
| wKUSDv2 `0x34f5…4810` supply 10,000,000,000 | "Wrapped KUSDv2 (KoreChain)", WrappedAsset, originChainId 7777 |
| CONTROLLER_ROLE on KUSDv2 & KSOVv2 | held by MonetaryLayerV2 `0xb28c…01D3` only (of probed set) |
| MonetaryLayerV2.m1Token | = KUSDv2 only — **no KSOVv2/wKUSDv2 management surface** |
| ML internal accounting | m1TotalMinted = 60,750,000 (4 mint ops); m1TotalBurned = 0; genesisSeedComplete = true; m0SovereignReserves ≈ 3e22 |
| The 10B KUSDv2 mint to multisig | NOT in ML accounting → minted by another CONTROLLER_ROLE holder or pre-layer path — **role-holder enumeration incomplete** |
| wKUSDv2 mint path | LockMintBridge `0x47ab5C…` MintedFromLock, originChainId 7777 lockId 1 — **source lock orphaned** (originToken `0x4e46…74eb` NO_CODE; KoreChain bridge never used) |
| Token burn API | `burn(from, amount, reason)` — CONTROLLER_ROLE only (ML). No public burn. |
| Layer burn API | `MonetaryLayerV2.burnCycle(from, amount, reason)` — OPERATOR_ROLE; capped at `m1TotalMinted - m1TotalBurned` (~60.75M) and KUSDv2 only |
| KSOVv2 burn path | CONTROLLER_ROLE = ML, but ML has no KSOVv2 call surface → **no contract path exists to burn KSOVv2** without a role/contract change |
| wKUSDv2 burn path | LockMintBridge `burnForUnlock` (signer-attested); unlock leg targets dead KoreChain originToken |

## Implication

The existing contracts **cannot** burn the unbacked supply through normal paths:
- `burnCycle` covers only ~60.75M KUSDv2 (ML's own mint accounting).
- KSOVv2 has no reachable burn function.
- wKUSDv2's bridge burn releases a dead origin asset.

A reset therefore requires **governance-authorized role grants / controller actions** (multisig + timelock), not just operator calls. This is by design — fail-closed.

## Proposed sequence (ALL steps gated — prepare/simulate/document only)

### Phase A — Ethereum stabilization (governance authorizations required)

1. **Enumerate remaining role holders** — complete `RoleGranted` log scan on KUSDv2/KSOVv2/wKUSDv2 to identify every CONTROLLER_ROLE/MINTER holder (partial: ML confirmed; others TBD).
2. **Multisig governance bundle** (single timelocked batch, co-signed):
   a. `KoreTimelock`/`Multisig` proposes: grant OPERATOR_ROLE on MonetaryLayerV2 to the ops executor, grant CONTROLLER_ROLE path for KSOVv2 burn (requires either a new controller contract or ML upgrade — **design decision needed**).
   b. `burnCycle` for the ~60.75M KUSDv2 within ML accounting.
   c. Direct `token.burn(from, amount, reason)` for remaining KUSDv2 via CONTROLLER_ROLE — only possible if an authorized controller EOA/contract exists or is granted (governance action).
   d. wKUSDv2: holders redeem wKUSDv2 → replacement KUSDv2 at 1:1 via treasury swap (multisig transfers canonical KUSDv2 inventory to wKUSDv2 holders, collects wKUSDv2), then `burnForUnlock` retires the wrapped supply. Unlock leg is orphaned by design — canonical re-issue replaces it.
   e. KSOVv2: same pattern — treasury swap KSOVv2 → canonical KSOVv2 post-reset, then controller burn (needs burn path — see 2a).
3. **Simulation**: every calldata argument + expected before/after state recorded here before broadcast. `eth_call` simulations against latest block for each step.
4. **No broadcast** until multisig threshold + timelock + change-control sign-off per AGENTS.md §10.

### Phase B — KoreChain canonical seeding (after Phase A approvals)

5. Resolve authoritative MonetaryLayerV2 (`0x28DC…` v1 vs `0x2cC7…` v2, genesisSeedComplete=false) — owner decision required.
6. `seedGenesis(m0Amount)` on the authoritative layer — POLICY_ADMIN_ROLE, once only.
7. Re-issue canonical KUSDv2/KSOVv2 supplies via `mintM1` within reserve-ratio ceiling.
8. Re-register wKUSDv2 asset on KoreChain LockMintBridge against the LIVE originToken (new deployment or existing `0x6Bc6…` KUSDv2) — new `AssetRegistered`, new signers, threshold set.

### Phase C — Re-bridge (gated)

9. Ethereum holders redeem legacy supply → canonical KUSDv2 on KoreChain (or approved wrapped representation) at governance-defined ratio.
10. LockMintBridge lock/mint cycles with full event correlation; ledger entries per §3 schema.

## wKUSDv2 → usable coin: recommended mechanics

- wKUSDv2 is a `WrappedAsset` (bridge-wrapped KUSDv2, 6dp, freely transferable ERC20).
- **Recommended**: governance 1:1 swap wKUSDv2 → KUSDv2 via treasury/multisig (wKUSDv2 collected to a burn address or `burnForUnlock`), then KUSDv2 retired through the reset. Holders end with canonical KUSDv2 post-reissue — "burned for a usable coin" in substance.
- Alternative: list wKUSDv2/USDT on UniV3 and let the market clear it — **not recommended**: it dumps unbacked supply into a real market.
- Direct `burnForUnlock` alone leaves the unlock leg pointing at a dead KoreChain contract — acceptable only as part of the full reset, never standalone.

## Open items before any broadcast

- [ ] Complete CONTROLLER_ROLE / MINTER holder enumeration on all three tokens (RoleGranted scan inconclusive — deployed impl may differ from `contracts_v2` source; verify bytecode/ABI).
- [ ] Identify burn path for KSOVv2 (no ML surface) — new controller or upgrade required.
- [ ] Authoritative MonetaryLayerV2 on KoreChain (v1 vs v2).
- [ ] Multisig signer list + timelock duration for the governance bundle.
- [ ] wKUSDv2 holder distribution (needed for swap sizing).
- [ ] `eth_call` simulation of every proposed tx; record calldata + expected state deltas here.
