# Explorer Compatibility Plan

## Goal

Expose a public block-explorer API that is 100% compatible with the
**Etherscan API v2** surface so existing tooling (wallets, analytics, DeFi
aggregators) works without modification.

## Architecture

```
Client → Explorer.ApiGateway (YARP / ASP.NET 10)
              │
              ├─ /api?module=account  → Internal Indexer DB (Postgres)
              ├─ /api?module=proxy    → EVM Node (Infura / self-hosted)
              └─ /api?module=stats    → Liquidity.Oracle aggregates
```

## Supported Endpoints (Phase 1)

| Module | Action | Status |
|---|---|---|
| `account` | `txlist` | Stub → Indexer |
| `account` | `tokenbalance` | Stub → Node |
| `proxy` | `eth_blockNumber` | Stub → Node |
| `proxy` | `eth_getTransactionByHash` | Planned |
| `contract` | `getabi` | Planned |
| `stats` | `ethsupply` | Planned |

## Hardening

- **API Key validation**: checked in middleware, constant-time comparison
- **Rate limiting**: `AddRateLimiter` with sliding-window 100 req/s per key
- **Input sanitisation**: all query params validated (max length, character set)
- **No address enumeration**: pagination enforced (max 10 000 records)
- **HTTPS only**: HSTS header enforced in production

## Blockscout Compatibility

The same gateway will expose a `/blockscout/` prefix with Blockscout REST API
v2 responses to support the Blockscout frontend.

## Roadmap

1. ~~Deploy YARP skeleton~~ — Explorer.ApiGateway service created
2. Wire `/api?module=account&action=txlist` to Postgres indexer
3. Wire `/api?module=proxy` to EVM node RPC
4. Add Blockscout `/api/v2/` routes
5. Etherscan verification flow for smart contracts
