# Private KoreStable Pairs

This document describes the private KoreStable liquidity-pair deployment and smoke-verification flow in `KoreNet.Blockchain`.

## Overview

The private-pair flow provisions whitelist-gated constant-product pools between `KUSDv2` and the supported base assets:

- `M0`
- `M1`
- `M2`
- `M3`
- `M4`
- `USDC`
- `USDT`
- `TRC20`
- `BTC`
- `KOREBTC`
- `XRP`

Each pair is deployed through `PrivateKoreLiquidityFactory` and seeded through `deploy-private-korestable-pairs.js`. The initial pricing is a soft peg around KoreStable defined by configurable reserve ratios, not by hard-peg logic in the AMM contract.

## Scripts

```bash
npm run ready:private-pairs -- --network <network>
npm run preflight:private-pairs -- --network <network> --mode both
npm run status:private-pairs -- --network <network>
npm run status:private-pairs -- --network <network> --summary
npm run status:private-pairs -- --network <network> --summary --fail-on-missing
npm run deploy:private-pairs
npm run smoke:private-pairs -- --network <network>
```

An example operator environment file is available at `.env.private-pairs.example`.

If `.env.private-pairs` exists in `KoreNet.Blockchain`, Hardhat and the private-pair preflight script load it automatically and let it override values from `.env`. To use a different file path, set `KORENET_PRIVATE_PAIRS_ENV_FILE` before running the commands.

For Windows shells that block `npx.ps1`, use `.cmd` entrypoints when running Hardhat directly:

```powershell
npx.cmd hardhat run scripts/deploy-private-korestable-pairs.js --network hardhat
npx.cmd hardhat run scripts/smoke-private-korestable-pairs.js --network hardhat
```

## Hardhat Local Flow

Local hardhat runs are self-contained:

- missing external asset addresses are replaced with local `MockERC20` deployments
- stale local `KoreStableV2` addresses are ignored and a fresh local `KUSDv2` is deployed when needed
- liquidity can be seeded automatically
- smoke verification can auto-grant trader access and auto-fund the trader account

Typical local run:

```powershell
npm.cmd run deploy:private-pairs -- --network hardhat
npm.cmd run smoke:private-pairs -- --network hardhat
```

Generated artifacts:

- `deployments/private-korestable-pairs-<network>.json`
- `deployments/private-korestable-pairs-smoke-<network>.json`

## Live-Network Prerequisites

For non-hardhat networks, provide real token addresses and signer credentials.

Run the preflight check before live deploy or smoke verification:

```powershell
npm.cmd run ready:private-pairs -- --network sepolia
npm.cmd run preflight:private-pairs -- --network sepolia --mode both
npm.cmd run status:private-pairs -- --network sepolia
npm.cmd run status:private-pairs -- --network sepolia --summary
npm.cmd run status:private-pairs -- --network sepolia --summary --fail-on-missing
```

Recommended setup:

```powershell
Copy-Item .env.private-pairs.example .env.private-pairs
```

Required base-token address variables:

- `PRIVATE_M0_ADDRESS`
- `PRIVATE_M1_ADDRESS`
- `PRIVATE_M2_ADDRESS`
- `PRIVATE_M3_ADDRESS`
- `PRIVATE_M4_ADDRESS`
- `PRIVATE_USDC_ADDRESS`
- `PRIVATE_USDT_ADDRESS`
- `PRIVATE_TRC20_ADDRESS`
- `PRIVATE_BTC_ADDRESS`
- `PRIVATE_KOREBTC_ADDRESS`
- `PRIVATE_XRP_ADDRESS`

Optional KoreStable override:

- `PRIVATE_KORESTABLE_ADDRESS`

Live-network smoke signer variables:

- `PRIVATE_PAIR_SMOKE_OPERATOR_KEY`
- `PRIVATE_PAIR_SMOKE_TRADER_KEY`

Behavior toggles:

- `PRIVATE_PAIR_SEED_LIQUIDITY`
- `PRIVATE_PAIR_SMOKE_FORCE_DEPLOY`
- `PRIVATE_PAIR_SMOKE_AUTO_GRANT_TRADER`
- `PRIVATE_PAIR_SMOKE_AUTO_FUND_TRADER`

## Peg Ratio Configuration

Each pair supports an explicit peg plan expressed in whole-token units.

Format:

- `PRIVATE_<CODE>_PEG_BASE_UNITS`
- `PRIVATE_<CODE>_PEG_KORESTABLE_UNITS`

Examples:

```powershell
$env:PRIVATE_USDC_PEG_BASE_UNITS = '1'
$env:PRIVATE_USDC_PEG_KORESTABLE_UNITS = '1'

$env:PRIVATE_BTC_PEG_BASE_UNITS = '1'
$env:PRIVATE_BTC_PEG_KORESTABLE_UNITS = '10000'
```

Default peg plans:

- `M0`, `M1`, `M2`, `M3`, `M4`, `USDC`, `USDT`, `TRC20`, `XRP`: `1 : 1`
- `BTC`, `KOREBTC`: `1 : 10000`

The deploy artifact records:

- `pegPolicy`
- `pegBaseUnits`
- `pegKoreStableUnits`
- `pegSource`
- `expectedPegKoreStablePerBaseUnit`
- `expectedPegBaseUnitsPerKoreStable`
- `liquidityRatioSource`

## Seed Liquidity Overrides

If a pair needs a different pool size without changing the peg itself, override the seed amounts directly.

Format:

- `PRIVATE_<CODE>_SEED_BASE_UNITS`
- `PRIVATE_<CODE>_SEED_KORESTABLE_UNITS`

These override the seeded reserve quantities while the artifact still reports the intended peg and the actual reserve ratio used to initialize liquidity.

## Smoke Deviation Controls

The smoke script executes one sample trade per seeded pair and checks the realized output against the seeded spot expectation.

Global threshold:

- `PRIVATE_PAIR_SMOKE_MAX_DEVIATION_BPS`

Per-pair override format:

- `PRIVATE_<CODE>_SMOKE_MAX_DEVIATION_BPS`

Example:

```powershell
$env:PRIVATE_PAIR_SMOKE_MAX_DEVIATION_BPS = '50'
$env:PRIVATE_BTC_SMOKE_MAX_DEVIATION_BPS = '25'
```

The smoke artifact records:

- `operator`
- `trader`
- `defaultMaxDeviationBps`
- `autoGrantTrader`
- `autoFundTrader`
- `pairCount`
- per-result `pairMaxDeviationBps`
- per-result `expectedSpotAmountOut`
- per-result `deviationBps`

## Recommended Live Run Sequence

```powershell
Copy-Item .env.private-pairs.example .env.private-pairs
# fill in .env.private-pairs with real addresses and keys
npm.cmd run deploy:private-pairs -- --network <network>
npm.cmd run smoke:private-pairs -- --network <network>
```

Set `PRIVATE_PAIR_SMOKE_AUTO_GRANT_TRADER=true` only when the configured operator is expected to manage pair trader permissions. Set `PRIVATE_PAIR_SMOKE_AUTO_FUND_TRADER=true` only when the input token on that network exposes a mint path appropriate for smoke validation.

## Validation Expectations

Successful deployment should produce:

- one pair per supported asset in `pairs`
- one seeded record per initialized pool in `seededPairs`
- explicit peg metadata for each seeded pair

Successful smoke validation should produce:

- `pairCount` matching the number of seeded pairs
- quoted output equal to executed output
- `deviationBps` less than or equal to the configured threshold for every pair