# mcp-koreoracle-server

KoreNet MCP server — **read-only** KoreOracle observability for the agent fleet.

Exposes price feed, FX rate, market data, blockchain data, and data-provenance
tools as MCP tools so The Oracle, Sovereign Cloud, KoreNet Prime, Sentinel,
Admiral Togo, Lord Vader, Captain Balto, and other authorized agents can
consume oracle data through a single audited, LICK-signed surface.

## Sovereign-stack (Omega Ultra) contract

- **LICK-HMAC signed** outbound requests — every call to KoreOracle carries
  `X-Kore-LICK-Signature` / `Timestamp` / `Nonce` headers signed with
  `KORE_LICK_HMAC_KEY` (sourced from `kore-lick-hmac` secret in
  `korenet-copilot`).
- **PNR preflight gate** — refuses to serve when `PNR.state != Armed` or
  `killSwitchArmed = true`. Set `PNR_PREFLIGHT_DISABLED=true` only in non-prod
  overlays; production fails closed.
- **MAD-robust outlier rejection** + **staleness cap** on price feeds —
  any feed older than `KORE_ORACLE_MAX_STALENESS_S` (default 60s) or with
  fewer than `KORE_ORACLE_MIN_SAMPLES` (default 3) kept samples raises rather
  than returning a tainted value.
- **No fallbacks, no stubs, no simulated data.** Matches the Kore
  ecosystem "fail-closed on any validation failure" policy.

## Tools

| Tool | Backend | Notes |
|---|---|---|
| `koreoracle_getPriceFeed` | `/api/v1/price-feed/batch?pair={pair}` | MAD-filter + TWAP |
| `koreoracle_getMultiplePriceFeeds` | `/api/v1/price-feed/batch` | per-pair MAD filter |
| `koreoracle_getHistoricalPrice` | `/api/v1/price-feed/{pair}/historical` | ISO-8601 timestamp |
| `koreoracle_getExchangeRate` | `/api/v1/fx/rate` | ISO-4217 currency pair |
| `koreoracle_getCrossRate` | `/api/v1/fx/cross` | 1×N cross-rate matrix |
| `koreoracle_getMarketData` | `/api/v1/market/{symbol}` | per-symbol depth |
| `koreoracle_getMarketSummary` | `/api/v1/market/summary` | multi-symbol summary |
| `koreoracle_getBlockchainData` | `/api/v1/chain/{net}/{type}` | block / tx / balance |
| `koreoracle_getGasPrice` | `/api/v1/chain/{net}/gas` | ULL cost forecasting |
| `koreoracle_verifyDataIntegrity` | `/api/v1/integrity/verify` | LICK signature verify |
| `koreoracle_getDataProvenance` | `/api/v1/provenance/{id}` | source → ULL → ledger |
| `koreoracle_getHealth` | `/api/v1/health` | upstream health snapshot |

All tools are **READ-ONLY**. The server never writes oracle, ledger, or
settlement state.

## Configuration

Required env (fail-closed if any are missing):

| Var | Description |
|---|---|
| `KORE_ORACLE_ENDPOINT` | KoreOracle HTTP base URL (e.g. `https://koreoracle.korenet.cloud`) |
| `KORE_LICK_HMAC_KEY` | LICK HMAC key (from `kore-lick-hmac` Secret) |
| `KORENET_API_BASE_URL` | KoreNet API base URL (for Entra token audience) |
| `PNR_PREFLIGHT_URL` | PNR Go-Live status URL (or set `PNR_PREFLIGHT_DISABLED=true`) |

Optional:

| Var | Default |
|---|---|
| `KORE_ORACLE_MAD_Z` | `3.5` |
| `KORE_ORACLE_MAX_STALENESS_S` | `60` |
| `KORE_ORACLE_MIN_SAMPLES` | `3` |
| `KORENET_API_SCOPE` | `${KORENET_API_BASE_URL}/.default` |
| `HEALTH_PORT` | `8080` |
| `MCP_HTTP_ENABLED` | `false` (set `true` to expose StreamableHTTP at `/mcp`) |

## Local dev

```sh
npm install
npm run typecheck
npm run lint
npm run test
npm run build
```

## Production

Deployed to `korenet-copilot` namespace via `deploy/k8s/mcp-koreoracle/` and
exposed at `mcp-koreoracle.korenet.cloud` via the shared wildcard ingress.
Image: `korenetsacr.azurecr.io/mcp/koreoracle:7.7.7`.

Workload Identity: `mcp-koreoracle-sa` (Azure UAMI federated credential
required — see `deploy/k8s/serviceaccounts.yaml`).
