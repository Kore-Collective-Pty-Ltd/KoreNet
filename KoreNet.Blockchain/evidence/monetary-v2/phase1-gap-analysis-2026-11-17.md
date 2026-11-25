# KoreNet Monetary Layer V2 — Phase 1 Gap Analysis

Date: 2026-11-17
Evidence service: `src/Monetary.V2.Evidence` (read-only; no signing, no transactions)
Discovery artifact: `discovery-2026-11-16.json`

## Live evidence summary (as of last successful chain reads)

### KoreChain (chainId 7777, role=canonical)

| Component | Address | Live state |
|---|---|---|
| KUSDv2 (KoreStableV2) | `0x6Bc64a1d9C066440Bd2dC2e1e0f1A584999651e7` | deployed, totalSupply = 0, decimals 6 |
| KSOVv2 | `0x48fe93D1871C073950c9F2BB57Df74808986495d` | deployed, totalSupply = 0, decimals 6 |
| KUSD/KUSDv2 pair | `0x92A102D5740e3cCe3F2D7Eb8e29Eb77ec298BC08` | DEPLOYED-UNFUNDED (0/0 reserves, fee 30bps) |
| MonetaryLayerV2 v2 | `0x2cC708B1dc8A0c323bFd30fc8b1e4a335919deb4` | deployed, `policyState()` readable, `genesisSeedComplete=false`, reserves=0 |
| MonetaryLayerV2 v1 (legacy) | `0x28DC065f1801Bb9E05f1f767D38E638aBefd6ad3` | deployed, v2 methods revert — different ABI variant |
| LockMintBridge | `0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e` | deployed, locked balances = 0 |
| KoreTimelock / KoreDAO | `0x6D58…d9EF` / `0x51a0…50Bd` | deployed |

Chain health: **RESOLVED 2026-11-17** — `rpc.korenet.cloud` is the correct and only KoreChain JSON-RPC (ingress → `korechain-mainnet/korechain-rpc` → the 3-signer Clique Besu StatefulSet). The chain stalled at block 260 on 2026-11-11 when the Besu validators hung; pods were restarted and block production verified live (block 261+, zero-gas self-transfer confirmed, tx `0x5d6261da…f97a`). Note: genesis `clique.createemptyblocks=false` — blocks are only produced when transactions exist, so an idle chain legitimately shows a static tip. `sync-min-peers=2` was added to `/work/besu-config.toml` generation in `Infrastructure/k8s/korechain-mainnet.yaml` (applied) to prevent the Besu FULL-sync peer-count deadlock on restart.

### Ethereum (chainId 1, role=bridged)

| Component | Address | Live state |
|---|---|---|
| KUSDv2 | `0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1` | totalSupply = 10,060,750,000 (6dp) |
| KSOVv2 | `0x5b61f82e9d8495dd33957D449746780348e3F50b` | totalSupply = 60,750,000 |
| wKUSDv2 | `0x34f55e6Ab5cad63A6Bc54c7fc9009bfAB70e4810` | totalSupply = 10,000,000,000 |
| MonetaryLayerV2 | `0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3` | seeded: M0 reserves 3e22, M1 circ 6.075e13, ratio 10000bps, genesisSeedComplete=true |
| KUSDv2/KSOVv2 pair | `0xF655502509fEC2D7D15bf7a361F990A037850a28` | TRADING 50.25M / 50.25M, price ≈ 1.0, dev 0bps |
| UniV3 KUSDv2/USDT (500) | `0x4219457e99118B632D3aF5Eb6e45cEA77dF379b9` | FUNDED one-sided 50M KUSDv2 offer, USDT=0, activeLiquidity=0 — NOT active market depth |
| LockMintBridge | `0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4` | deployed |

### Amitis (chain_id `amitis-network`) — VERIFIED 2026-11-17

Amitis is a **Cosmos SDK + CosmWasm** chain (CometBFT v0.38.11, instant finality), NOT EVM. `rpc.amitis.network` rejects all `eth_*` methods; `rest.amitis.network` is the LCD (gRPC-gateway) endpoint. Live at block ~2,968,393 at time of verification.

Native denom: `uamts` (AMTS), supply 1e15 raw. IBC denoms: two `uusdc` IBC assets (1e6 each).

Discovered CosmWasm estate (all contract-info + smart-query verified):

| Contract | Address (bech32) | Live state |
|---|---|---|
| VPT "Validator Pool Token" (cw20, code 1) | `amitis14hj2tavq8fpesdwxxcu44rty3hh90vhujrvcmstl4zr3txmfvw9s5cvps3` | total_supply 21e12 (6dp) |
| SVUSD (cw20, code 19) | `amitis1cpcyl3nhp74vux7h9ux7egwm3gpy8tk3p556v90tt8le30z2qmvs3mn6jj` | supply 0 |
| SVUSD meridian-issued (cw20, code 10) | `amitis1v6qjx5smfdxnh5gr8vprswl60rstyprj3wh4gz5mg7gcl7mtl5xqzf3v2d` | supply 0 |
| SVEUR (cw20, code 19) | `amitis1qljtk4khhd5242t49yqapysv63uzue70jq0pavwjct36xs98gu4s7xx6gu` | supply 0 |
| SVGBP (cw20, code 19) | `amitis1tt4tzqz0kamjnraxwkdzw62z8yzzqheqnkrzxlh52xul5k96jrjqjah46v` | supply 0 |
| VPT/AMTS Permissioned Pool (code 3) | `amitis1qg5ega6dykkxc307y25pecuufrjkxkaggkkxh7nad0vhyhtuhw3smn7358` | **TRADING**: 10e9 VPT / 10e9 uamts, shares 10e9, fee 30bps |
| AmitisSwap v1 (code 7) | `amitis1f6jlx7d9y408tlzue7r2qcf79plp549n30yzqjajjud8vm7m4vdspgrfqp` | FUNDED: 1e12 uamts inventory, unpaused, rate 750c, 0 swaps |
| Meridian Factory v1 (code 9) | `amitis1ctnjk7an90lz5wjfvr3cf6x984a8cjnv8dpmztmlpcq4xteaa2xsj620gn` | stablecoin factory |
| SVUSD/SVEUR/SVGBP PoR Aggregators (code 18) | `amitis1lnyc…`, `amitis1ar06…`, `amitis1lstu…` | live rounds Active (SVUSD r1090 reserve 50e9; SVEUR r1028 45.45e9; SVGBP r1027 37.9e9) |
| VZ PoR Aggregator (code 8) | `amitis124tapgv8wsn5t3rv2cvywh4ckkmj6mc6fkya005qjmshnzewwm9qa7tewl` | deployed, `latest_round` returns null (no rounds yet) |
| sell_escrow | `amitis19g4l02fapg0cu2vj8mqqtjga8kzk3nzptura8y9hw98mjuv0hyuqzf3gxn` | deployed |

**Critical**: NO KUSDv2 or KSOVv2 exists on Amitis. The SVUSD/SVEUR/SVGBP stack is a separate stablecoin family (Meridian Factory + PoR oracles). Phase 1 monetary-model integration requires a governed decision: deploy KUSDv2/KSOVv2 representations on Amitis (cw20 or IBC), or formally scope Amitis as a non-monetary participant chain. Zero unexplained cross-chain supply variance holds trivially today because no V2 supply exists there.

Deployer/admin addresses observed: `amitis13mkmya9xnhddte9s7nnaht0qs7p4zl0hnwnu5d` (primary, codes 1-7,11-19), `amitis1s08yeeenejawz0r6vaa5wwz7lpkkx8m3q7djha` (codes 8-10), `amitis12s4m904a6kc8s3r345qkuushq3z59ffjygzxu9` (code 20).

## Phase 1 gate status

| Gate | Status | Evidence |
|---|---|---|
| Contract discovery (KC + ETH) | PASS (partial) | registry addresses verified via eth_getCode/eth_call |
| Contract discovery (Amitis) | PASS (identity) / OPEN (V2 assets) | chain verified as Cosmos SDK; full wasm estate enumerated; no KUSDv2/KSOVv2 deployed — representation model needs governance decision |
| Role/admin/proxy verification | OPEN | owner/minter/burner/pauser, proxy impl + upgrade authority not yet enumerated on-chain |
| Global supply invariant | **FAIL** | see below |
| Liquidity evidence service | PASS (read path) | live reserves/price/status per pool; stale-chain detection |
| Backing evidence | PASS (read path) | MonetaryLayerV2 state on both chains |
| Reconciliation | **FAIL** | `REVIEW_REQUIRED_*` — see provenance breakdown below |
| Bridge accounting correlation | **DONE (read path)** | full `eth_getLogs` history decoded on both bridges + token mint/burn reconstruction |
| Governance/threshold change control | OPEN | policy bands are dev/test config; production needs multisig+timelock |
| KBTC/wKBTC isolation | PASS | no KBTC/wKBTC references in service or config |

## Critical finding — supply provenance now fully resolved by event evidence

Full `eth_getLogs` history was decoded on 2026-11-17 (Ethereum via `rpc.mevblocker.io`, KoreChain via `rpc.korenet.cloud`). `/monetary/v2/reconciliation` now reports per-token supply provenance:

### wKUSDv2 — `REVIEW_REQUIRED_SOURCE_LOCK_UNVERIFIED` (bridge-attested)

- **Entire 10,000,000,000 supply was minted by exactly one `MintedFromLock` event**: Ethereum block 26,170,969, tx `0x8a5046204605e1b41fdc738952a90b96f35d3def46eeb82c0f4eb164843ce7f6`, lockKey `0x49af2b0c…843a2`, originChainId 7777, lockId 1, amount 1e16 raw, recipient = Ethereum multisig `0xaF3e5083…cec5`.
- This is a **legitimate lock-mint attestation** — not a direct mint.
- However the source-chain lock cannot be verified: KoreChain canonical supply = 0, configured KoreChain bridge (`0x71227f…`) locked balances = 0, and the bridge-registered `originToken` `0x4e46a1fc8f86e6ed9aed7049db4e4e9e636f74eb` returns **NO_CODE** on `rpc.korenet.cloud` (it belongs to the October "estate-deploy" address set that is not live on the current RPC view).
- Resolution requires either (a) the correct KoreChain endpoint where the originToken/lock lives, or (b) governance ruling that the origin deployment is dead and the wKUSDv2 mint is orphaned.
- **UPDATE 2026-11-17 (post-restart full log scan)**: KoreChain bridge `0x71227f…` complete history = 7 logs, all at block 19 (deployment roles + 1 Transfer). **Zero lock/mint/burn events ever.** `originToken 0x4e46…74eb` returns NO_CODE on the live chain. The wKUSDv2 origin lock does not exist on the current KoreChain state — it was attested against a prior/dead deployment. wKUSDv2's 10B is bridge-event-attested on Ethereum but **source-lock-orphaned**.

### KUSDv2 — `REVIEW_REQUIRED_UNBACKED_BRIDGED_SUPPLY` (NO bridge attestation)

- Supply 10,060,750,000 was created by **5 direct mint transactions** (Transfer from `0x0`), recipients: multisig `0xaF3e…cec5` (10B), `0xa513e6e4…c853` (500k+250k... see ledger), `0xfa10523e…c209` (50M + 10M).
- **Zero `MintedFromLock`/`BurnForUnlock` events** involve the KUSDv2 contract. The LockMintBridge's complete on-chain history is 11 logs, all in blocks 26,170,951–26,170,969 (deployment + the single wKUSDv2 mint above).
- Conclusion: KUSDv2 on Ethereum was **direct-minted via token MINTER_ROLE, not bridged**. It is not a lock-mint representation of KoreChain supply.

### KSOVv2 — `REVIEW_REQUIRED_UNBACKED_BRIDGED_SUPPLY` (NO bridge attestation)

- Supply 60,750,000 minted by **4 direct mint transactions** to the same recipient set; zero bridge events. Same conclusion as KUSDv2.

### Bridge deployment forensics (Ethereum `0x47ab5Ce1…E8c4`)

- Deployed block ~26,170,951 (binary-searched via `eth_getCode`).
- 11 total logs ever: 6× RoleGranted, 1× AssetRegistered (wKUSDv2 ← originChainId 7777, originToken `0x4e46…74eb`), 2× SignerAdded (`0xed157e…` = m1Admin, `0xf20c7a…` deployer), 1× RoleRevoked (deployer admin), 1× MintedFromLock.
- **Zero `BurnForUnlock`, zero further `AssetRegistered`** — the bridge was configured for exactly one asset (wKUSDv2) and used exactly once.
- KoreChain bridge `0x71227fB3…7c7e`: 7 raw logs, 6 decoded RoleGranted at block 19; locked balances 0; **never used for any lock/mint**.

### Interpretation

The evidence is now unambiguous: **KoreChain canonical KUSDv2/KSOVv2 supply is zero and was never seeded; the Ethereum KUSDv2/KSOVv2 supplies are direct mints by role-holders, not bridged representations; only wKUSDv2 has a bridge attestation, and its KoreChain-side lock is unverifiable because the registered originToken is not live on the reachable KoreChain RPC.** Phase 1 cannot pass until governance rules on (a) where canonical issuance lives, (b) whether the direct-minted Ethereum supply is legitimate genesis allocation, and (c) which KoreChain endpoint/state actually holds the wKUSDv2 origin lock.

This is a read-only investigation; no remediation transaction may be broadcast until the variance is explained and governance authorizes.

## Proposed gated next steps (prepare → simulate → document; DO NOT BROADCAST)

1. **Owner input required**: which MonetaryLayerV2 address is authoritative on KoreChain (v1 `0x28DC…` vs v2 `0x2cC7…`); ~~whether KoreChain block production is expected~~ **RESOLVED — chain live at block 261+**; Amitis V2 representation model (cw20 deployment vs IBC vs non-participant scope).
2. **Read-only enumeration** (no gate): owner/minter/burner/pauser roles, proxy implementation + admin slots (`eip1967` slots), UpgradeabilityProxy detection, oracle dependency addresses, bridge authority roles — extend `EvmReader` to read these and add to `/monetary/v2/contracts`.
3. ~~Bridge event correlation~~ **DONE 2026-11-17**: full log history decoded; results in "Critical finding" above. Remaining sub-task: locate the KoreChain-side lock for wKUSDv2 lockId 1 — requires the correct KoreChain endpoint/archive or the KoreNet ledger record for that lock.
4. ~~KoreChain liveness check~~ **DONE 2026-11-17**: `rpc.korenet.cloud` confirmed canonical; validators restarted; `sync-min-peers=2` added to STS manifest; block production verified. Root cause of original stall: Besu process hang on 2026-11-11 + `createemptyblocks=false` means an idle chain shows a static tip by design.
5. **Governance proposal (gated)**: seed MonetaryLayerV2 v2 genesis on KoreChain (`seedGenesis`) once canonical backing is evidenced — requires multisig + timelock + simulation + change control per §10.
6. **Phase 2 hold**: Polygon/TRON/Gnosis receive chain-specific designs only after Phase 1 gates pass. TRON requires a non-EVM design (TRC-20, different finality/gas model) — do not replicate Ethereum architecture.

## Production packaging completed

- `src/Monetary.V2.Evidence/Dockerfile` — multi-stage .NET 10 build mirroring `Liquidity.Oracle`
- Helm subchart `Infrastructure/helm/korenet-umbrella/charts/monetary-v2-evidence` — Deployment/Service/Ingress/ServiceMonitor, canonical secret-injection pattern (critical env block non-overridable), liveness `/health/live` + readiness `/health/ready` probes, `monetary-v2.korenet.cloud` ingress
- Registered in umbrella `Chart.yaml` dependencies + `values.yaml` (`monetary-v2-evidence.enabled`)
- Passes `audit-secret-pattern.sh` (no findings for this chart)
- `src/Monetary.V2.Evidence.Tests` — 7 xUnit tests covering supply-ledger separation, unbacked/mirrored/locked reconciliation classification, env resolution, uint256.max coverage sentinel; all passing; added to solution

## Explicit non-actions

- No mint, burn, bridge, pool-funding, ownership, proxy, role, oracle, or policy-threshold transaction was created, signed, simulated-for-broadcast, or broadcast.
- KBTC/wKBTC were not read, referenced, or modified.
- No contract was redeployed; all addresses are discovered live deployments.

---

## Update 2026-11-19 — Live KoreChain estate discovered; config corrected

**Trigger:** owner asked whether the "genesis vault" remediated the wKUSDv2 origin problem.

**Finding — registry addresses were dead twins.** The October estate-deploy set returns supply 0 but identical bytecode; the LIVE monetary estate on KoreChain (chainId 7777, block ~273) is:

| Asset | Live address | Supply | Registry twin (dead) |
|---|---|---|---|
| KUSDv2 "KoreStable v2" | `0x7ac4ed71f628501c596eec7fc7cc367bbe2a6df9` | ~9.9e16 tokens (genesis+active since block 1) | `0x6Bc6…51e7` supply 0 |
| KSOVv2 "KoreSovereign v2" | `0x3f32d6a4142aeb910e7c2b915080d0ca5a3b4fa6` | ~101M | `0x48fe…495d` supply 0 |
| KUSD legacy | `0x215B…b4f` | 10M | — |
| KoreRand KZAR | `0xcff1122da45c88a5442e45713d8280e5fccf16a5` | 4M (deployed block 272) | — |

- KSOVv2/KUSDv2 private pairs live at `0xa5ab4c65…` and `0xb05088a3…` (token0=KSOVv2, token1=KUSDv2).
- Largest KUSDv2 holder `0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad` (contract, ~96T raw) — candidate genesis reserve vault (unconfirmed).
- MonetaryLayerV2 `0x2cC7…deb4` still `genesisSeedComplete=false`; LockMintBridge `0x71227f…` still unused; originToken `0x4e46…74eb` still NO_CODE.

**Reconciliation after config fix (appsettings.json updated to live addresses):**
- KUSDv2: `RECORDED` (was REVIEW_REQUIRED_UNBACKED_BRIDGED_SUPPLY — canonical supply now visible; Ethereum 10.06B bridged << canonical)
- KSOVv2: `RECORDED`
- wKUSDv2: still `REVIEW_REQUIRED_SOURCE_LOCK_UNVERIFIED` — no KoreChain lock links the 10B wrapper to canonical supply; a vault holding KUSDv2 does not itself create the missing Lock attestation.

**New issue:** KoreChain STALE again — tip block 273 timestamp ~9.7h old (last tx activity block 273, KZAR transfer). Validators may have stalled again or chain is idle (`createemptyblocks=false`).

**Still gated:** wKUSDv2 remediation requires either burn/swap program or real lock+bridge attestation — governance transactions.

---

## Update 2026-11-19b — Supply magnitude explained: it IS the M1 issuance

**Question raised:** KUSDv2 supply (~9.9e16) is absurdly large — "should be M1 funds".

**Resolution — the supply is the M1 aggregate, not an error:**

The REAL MonetaryLayerV2 on KoreChain is `0x779fe5f22f273c106ca46bd5410ba1096385d35f` (registry `0x2cC7…deb4` is a dead unseeded twin — corrected in appsettings.json). Verified on-chain:

| Field | Raw (6dp) | Meaning |
|---|---|---|
| `genesisSeedComplete()` | 1 | Genesis seeded |
| `m0SovereignReserves()` | 9.9e22 → **9.9e16 units** | M0 reserves |
| `m1TotalMinted()` | 1.01e23 → **1.01e17 units** | cumulative M1 issued (12 mint ops) |
| `m1TotalBurned()` | 2e21 → **2e15 units** | cumulative M1 burned (2 burn cycles) |
| net M1 | ~9.9e16 | **≈ M0 reserves → reserveCoverageBps = 10000 (100%, 1:1)** |
| `reserveRatioBps` / `burnCreditBps` | 10000 / 5000 | 1:1 backing, 0.5 burn credit |

KUSDv2 event forensics: 21 mints totaling 1.05e17, 5 burns to 0x0/0xdead totaling 6e15 → net = totalSupply 9.90001e16. Consistent with ML accounting (difference = direct non-ML mints).

**Distribution:** ~9.6e16 (≈97%) sits in `0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad` — minted via MonetaryLayer at block 182 (tx from `0xfe0df97e…`, through controller `0x779fe5f2` is the ML itself). This is the **genesis reserve vault / M1 holding**, not circulating cash. Circulating outside the vault ≈ 3e15 units.

**Verdict:** Contract-level accounting is internally consistent and fully backed (M1 = M0 at 1:1). The quadrillion scale is a **genesis seed magnitude decision** — someone seeded M0 = 99e15 units. Whether that magnitude is *policy-correct* is a governance question (compare: Ethereum MonetaryLayerV2 M0 = 3e22 raw / M1 = 6.075e13 — wildly different scale). No contract bug; "rectification" of the magnitude would require governed burn/re-denomination, not code.

**Config corrected:** `monetaryLayer` → `0x779fe5f2…`; dead twins recorded. `/monetary/v2/policy` now reports korechain reserveCoverageBps=10000, mintableHeadroom=0.

---

## Update 2026-11-20 — MonetaryLayerV2 corrected + service DEPLOYED to production

**MonetaryLayerV2 corrected:** the registry address `0x2cC7…deb4` is a dead unseeded twin. The LIVE MonetaryLayerV2 on KoreChain is `0x779fe5f22f273c106ca46bd5410ba1096385d35f` — genesisSeedComplete=TRUE, m1Token=`0x7ac4ed71…`, 12 mint ops / 2 burn cycles, reserveRatioBps=10000 (1:1), burnCreditBps=5000. Accounting (token units): m0SovereignReserves=9.9e16, m1TotalMinted=1.01e17, m1TotalBurned=2e15 → net M1 ≈ M0 (fully backed internally). The ~99-quadrillion KUSDv2 supply IS the M1 issuance; ~94e15 sits in genesis vault `0x82a290da…` (ML-routed mint at block 182). Open policy question: genesis seed magnitude (M0=99e15) — a governance decision, not a contract defect.

**Production deployment:**
- Image: `korenetsacr.azurecr.io/korenet-monetary-v2-evidence:77.7.7` (ACR build dfb4x)
- Helm release `monetary-v2-evidence` in namespace `korenet`, rev 2
- Public endpoint: https://monetary-v2.korenet.cloud — `/health` HEALTHY (3 chains), `/monetary/v2/*` live
- Chart fix: added missing `serviceaccount.yaml` template (rev 1 failed with SA not found)
- Dockerfile rewritten to repo-root build context convention (Directory.Build.props/targets, Directory.Packages.props, global.json, NuGet.config) — matches `src/KoreNet/Dockerfile` pattern; csproj given explicit net10.0/C#14/ImplicitUsings/Nullable for context-independence
- Tests: 12/12 pass

**Outstanding:** KoreChain STALE — tip block 273 (~30h old); validators idle or stalled (createemptyblocks=false means quiet chain produces no blocks; needs kubectl check if it persists).

---

## Update 2026-11-20b — Agent dispatch forensics: shadow was plan-only; production channels used

**Finding:** `services/benjii-prime/app.py` `/api/v1/prime/orchestrate` is SHADOW-only BY DESIGN — it returns plans, never executes. All prior "dispatches" (jarvis, krypto, satoshi, benjii-prime, inspector-gadget, eternal-dragon-kingdom) produced anchored plan records only; no agent was contacted. `agents.inbox` correctly stayed empty.

**Agent infrastructure reality:** the named agents exist as (a) `.agent.md` manifests run inside Copilot/Teams sessions, and (b) deployed module services (`emperor-satoshi`, `eternal-dragon`, `gadget`, `inspectorgadget` in `default` ns) whose APIs are narrow read surfaces (satoshi: tx observability; eternal-dragon: chronicles/doctrines/custodian-signing) — no ask/chat endpoint exists.

**Production notifications delivered:**
- Teams fleet channel: PRODUCTION AGENT DISPATCH posted (HTTP 204)
- Service Bus `agent-fleet-events`: HIGH severity inventory request published
- Service Bus `royal-vault-events`: royal-vault custody query published
- Benjii Prime plan `BENJII-PLAN-20261120T182438` (5 steps, anchored block_hash 45f8ec06…)

**Blocker:** agents are not running/listening — presence shows only benjii-prime, gbcc, topology online; all 274 mesh records quarantined. Awaiting human/Teams response or agent runtime activation.

---

## Update 2026-11-21 — M1 circulating-supply view deployed + ifapi verdict pipeline repaired

**M1/circulating supply (owner instruction "shouldn't be that much KUSDv2 — it should be M1 funds"):**
- Evidence service now computes `circulatingSupply = totalSupply − Σ balanceOf(nonCirculating)` per token per chain, where nonCirculating = configured genesis/M0 reserve vault (`0x82a290da…`), MonetaryLayerV2 + dead twin, LockMintBridge, 0x…dEaD burn address (KoreChain); LockMintBridge + dead address (Ethereum).
- New fields: `TokenEvidence.CirculatingSupply(Formatted)`, `NonCirculating` breakdown; surfaced as `globalCirculatingSupply` in `/monetary/v2/supply`, per-chain `circulatingSupply`, `canonicalCirculatingSupplyUnits` in `/monetary/v2/reconciliation`, and dashboard columns.
- Live result: KUSDv2 canonical totalSupply 99,000,100,009,600,007 → **circulating 3,000,101,130,100,000** (~96e15 sits in genesis reserve vault — M0 backing, not M1). `totalSupply` retained for backing reconciliation; circulating is the spendable-money view. Image `77.7.8` (ACR dfb5h), 15/15 tests pass.

**OMEGAFINAL Stage-A verdict pipeline repaired end-to-end (owner-confirmed rollout):**
- Root cause: `/internal/omegafinal/read` router never merged; script iterated resultSets wrong (fixed in `1f7734df2e`).
- Built `korenet-infrastructure-fastapi:20261120-omegafinal-read` (ACR dfb57), canary-verified (endpoint 200, fail-closed `unknown_query`), rolled out on owner confirmation.
- Manual verdict run: **MATCH, drift 0, 1262/1262 vault rows** — daily CronJob green again; Stage A→D demote window accumulating.
