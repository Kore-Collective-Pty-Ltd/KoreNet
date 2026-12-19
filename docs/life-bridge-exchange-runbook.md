# L.I.F.E. Bridge — Vale Exchange Lane Runbook

## Overview

The **VALE_EXCHANGE** lane routes internal KoreNet liquidity (e.g. KUSDV2) through
**ExchangeLiquidity.Module** and **Kraken** to deliver usable **ETH** on Ethereum.

Route: Quote ? Source Lock ? Kraken Order ? ETH Withdrawal ? Finality ? L.I.F.E. Settlement ? KoreChain Anchor

## Prerequisites

| Variable | Purpose |
|---|---|
| `LIFE_BRIDGE_VALE_EXCHANGE=true` | Enable exchange lane |
| `EXCHANGE_LIQUIDITY_URL` | ExchangeLiquidity.Module HTTP base (port 8080) |
| `ExchangeLiquidity:Kraken:ApiKey/ApiSecret` | Kraken credentials (Key Vault in prod) |
| `ExchangeLiquidity:Kraken:WithdrawalKey` | Pre-configured Kraken withdrawal address key |
| `LIFE_BRIDGE_ORACLE_SIGNERS` | Internal M-of-N attestor keys |
| `PNR_PREFLIGHT_URL` | GO-LIVE gate (or `PNR_PREFLIGHT_DISABLED=true` in dev) |
| `ALCHEMY_API_KEY` or `ETHEREUM_NODE_URL` | Destination finality watcher |

## Ingress

```http
POST /api/v1/LifeBridge/transfer
Authorization: Bearer <jwt>
x-lick-ts: ...
x-lick-sig: ...
```

```json
{
  "direction": "KORECHAIN_TO_ETHEREUM",
  "asset": "KUSDV2",
  "amount": "100",
  "fromAddress": "0x...",
  "toAddress": "0x...",
  "corridor": "KORECHAIN-ETHEREUM",
  "lane": "VALE_EXCHANGE",
  "targetAsset": "ETH",
  "destinationNetwork": "ethereum",
  "metadata": { "source_tx_hash": "0x...", "lockId": 1 }
}
```

## Recovery

After restart, list resumable transfers and resume:

```http
POST /api/v1/LifeBridge/transfer/{transferId}/resume
```

Deterministic resume rules:
- **Order submitted, not filled** ? poll order status, continue
- **Withdrawal submitted, not confirmed** ? poll withdrawal, continue
- **Ambiguous state** ? halt for operator review (fail-closed)

## Failure matrix

| Condition | Code | Action |
|---|---|---|
| Kraken rate unavailable | `EXCHANGE_ROUTE_FAILED` | Retry or halt corridor |
| Insufficient ETH on Kraken | `EXCHANGE_INSUFFICIENT_LIQUIDITY` | Top up exchange vault |
| Order rejected | `EXCHANGE_ORDER_REJECTED` | Compensate ledger, release escrow |
| Withdrawal rejected | `EXCHANGE_WITHDRAWAL_FAILED` | Rollback path, operator review |
| Withdrawal timeout | `EXCHANGE_WITHDRAWAL_TIMEOUT` | Resume via `/resume` |
| Finality not reached | `FINALITY_NOT_REACHED` | Wait/reorg check, halt if ambiguous |
| Drift > threshold | `RECONCILE_DRIFT` | Halt, open dispute |

## Observability

Prometheus metrics (when `prometheus_client` installed):
- `bridge_exchange_requests_total{venue="kraken"}`
- `bridge_exchange_completed_total`
- `bridge_exchange_failed_total{code=...}`
- `exchange_order_fill_seconds`
- `exchange_withdrawal_wait_seconds`

## Tests

```bash
pytest tests/bridges/test_life_bridge.py tests/bridges/test_life_bridge_exchange.py -v
```
