# Runbook: KoreSafe 10K KUSD ? Ethereum USDC + T+0 ETH/WBTC Swap

**Runbook ID:** `RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612`  
**Required confirmation phrase:** `CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612`  
**Severity:** CRITICAL  
**Settlement:** T+0 immediate

## Purpose

Bridge **10,000 KUSD** from the KoreSafe production wallet on KoreChain to **Ethereum USDC**, then execute a **same-day (T+0)** swap into either **ETH** or **WBTC** on Ethereum mainnet through the full sovereign stack:

- Omega Ultra Apex Sovereign
- Omega777 (NAV, risk-gate, smart routing)
- Godmode orchestration
- Eternal / Life / Supreme Satoshi / Genesis protocol envelopes
- KoreBridge cross-chain orchestration
- CryptoHost venue routing
- LICK-sealed audit artifacts

## Source wallet

| Field | Value |
| --- | --- |
| Label | KoreSafe Production Alpha |
| Address | `0x5b73C48d5829F8454B4f7087535480B55EA1Fc25` |
| KUSD contract (KoreChain) | `0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1` |

## Corridor

```
KoreSafe (KoreChain KUSD)
  ? KoreBridge + Omega777 bridge
  ? Ethereum USDC (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48)
  ? T+0 atomic swap
  ? Ethereum ETH (native) OR WBTC (0x2260FAC5E554Bb2aC495c1F0FFf89A542efDc03C)
```

## Required parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `swap_target` | string | Yes | `ETH` or `WBTC` |
| `dry_run` | boolean | No | Seal payloads without submitting bridge/swap calls |

## Preconditions

1. PNR GO-LIVE **Armed** and kill-switch **not** armed (`PNR_PREFLIGHT_URL`).
2. KoreSafe wallet holds ? 10,000 KUSD on KoreChain.
3. KoreBridge (`korebridge.korenet.cloud`) and Omega777 integration endpoints healthy.
4. Ethereum RPC available for balance checks (`ETH_RPC_URL`) when not in dry-run.
5. LICK HMAC key available via Workload Identity or operator injection.

## Execution (approved executor only)

Do **not** run ad-hoc scripts against production. Use `runbooks_execute`:

```json
{
  "runbookId": "RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612",
  "parameters": {
    "swap_target": "ETH"
  },
  "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612",
  "correlationId": "<uuid>",
  "severity": "CRITICAL"
}
```

For WBTC:

```json
"parameters": { "swap_target": "WBTC" }
```

## Artifact output

On completion the script writes:

`runbook_artifacts/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612_<correlationId-prefix>.json`

Contains LICK signature, bridge phase response, swap phase response, and sovereign protocol metadata.

## Postflight verification

1. Confirm KoreBridge cross-chain `transactionHash` on Ethereum explorer.
2. Confirm USDC balance increase on KoreSafe Ethereum address (if applicable).
3. Confirm ETH or WBTC receipt after atomic swap.
4. Verify audit events on `korenet-infrastructure-errors` Service Bus topic.
5. Archive artifact to Scribe evidence pack.

## Disable switch

Set `RUNBOOK_DISABLE_KORESAFE_KUSD10K_ETH_USDC_SWAP_T0_20260612=true` on the runbook executor deployment to block registration execution without removing the catalog entry.

## Script path

`runbooks/RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612.py`
