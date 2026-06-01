# SOV-E2E-REPAIR-20260521 — Sovereign 10k USDT Corridor Repair

**correlationId:** `SOV-E2E-REPAIR-20260521`  
**Cluster:** `akskoreneet` / `default`  
**No transfer-usdt invoked** (idempotent guard)

## Component status

| # | Component | Repair action | Verification |
|---|-----------|---------------|--------------|
| 1 | Azure Redis | Synced `Redis-ConnectionString` from AKV `koreconfigsa` ? `korenet-secrets`; env `REDIS_*` secretKeyRef on `korenet-api` | `/health` redis **Healthy** |
| 2 | ULL / chain sync | Scaled `korenet-sovereignbridge` 0?1; `ethereum-mainnet/state` **200** | Bridge health **200** |
| 3 | Kraken credentials | AKV `KRAKEN-API-KEY/SECRET` ? `korenet-secrets`; env mounted | Pod env present; API **401** without JWT |
| 4 | Web3 (Infura/Eth) | AKV `INFURA-API-KEY`, `ETHEREUM-PRIVATE-KEY` ? secret + env | Pod env present |
| 5 | Deployment drift | `korenet-api` image ? `sovereign-repair-20260521-v5b` (was `banking-bff-health-20260525-v2`) | Ingress `api.korenet.cloud` ? `korenet-api` |
| 6 | blockchainmonitor | Pinned `sovereign-repair-20260521-v5`; no command override | Running 1/1 |
| 7 | KrakenService | Code unchanged; deployed via v5b image | Auth-gated balance probe |
| 8 | BlockchainOrchestrator | v5b HttpClient monitor client | Sovereign bridge reachable |
| 9 | Liquidity bridge | Redis auth fixed | POST returns **400** validation (not 500) |

## Image tags (production path)

| Deployment | Image |
|------------|-------|
| korenet-api | `korenetsacr.azurecr.io/korenet-api:sovereign-repair-20260521-v5b` |
| korenet-korenet-api | `korenetsacr.azurecr.io/korenet-api:sovereign-repair-20260521-v5b` |
| ull | `korenetsacr.azurecr.io/ull-module:7.7.7` |
| blockchainmonitor | `korenetsacr.azurecr.io/blockchainmonitor:sovereign-repair-20260521-v5` |
| korenet-sovereignbridge | `korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2` |

## Remaining blockers

1. **GitOps/Helm** — Commit `sovereign-repair-20260521-values.yaml` + chart env block so Argo does not revert `korenet-api` to `banking-bff-health`.
2. **Kraken balance** — Run authenticated probe (`/api/v1/exchange/kraken/balance` with operator JWT).
3. **Liquidity-bridge E2E** — Use valid ERC20 destination; `approvedExecution` only with runbook confirmation phrase.
4. **Legacy `sovereignbridge`** — Image `korenet/sovereignbridge:latest` not in ACR; keep scaled to 0; use `korenet-sovereignbridge`.

## Optional next step

Phases 8–10 verification only with `SOV-E2E-VERIFY-20260521` — **no** `transfer-usdt`.
