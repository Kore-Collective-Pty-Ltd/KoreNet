# SA Bank Sovereign Stack — Credential Authority Map
**Date:** 2026-11-26 · **Owner identity:** `bryan@korenet.cloud` (Entra oid `b4847d85-c1dd-47b0-8dd3-926d0b1b2038`)

## Access posture (verified live 2026-11-26)

- kubectl identity `bryan@korenet.cloud` already holds **`*` (full admin)** on every `bank-*-zajj/zajp` namespace in `aks-korenet-banks-southafricanorth` — no additional RBAC binding required.
- Azure RBAC: same identity used for `az`/KV reads against `koreconfigsa` and all bank RGs.
- KoreNet API: LICK signer `bryan-maiden` + superadmin JWT already provisioned (used for SB H2H dispatch).

## Full credential export

`C:\Users\BryanMaiden\sa-bank-sovereign-credentials-20261126.json` (local, ~75KB, **sensitive — do not commit**)

Contains, per bank:
- **k8s secrets** from each `bank-*` namespace: `{bank}-bank-api-token`, `{bank}-client-ca`, `{bank}-edge-tls`, `edge-gateway-secrets` (serviceBusConnection, iciWebhookSecret, webhook-secret), plus bank-specific extras (wireguard keys, storage keys, zerobank pairing manifest)
- **koreconfigsa KV secrets** (74 keys): per-bank `CLIENT-ID`/`CLIENT-SECRET`/`API-KEY`, H2H channel creds (SB, Capitec), transport cert PFX refs, CF Access tokens, channel IDs, SARB compliance/JWT keys, SWIFT API keys, FNB transport key, QA creds

## Bank coverage

| Bank | Namespace | k8s creds | KV creds |
|---|---|---|---|
| Standard Bank | bank-sbzazajj | api-token, client-ca, edge-tls, azure-storage, wireguard | H2H + open-banking + CF Access + account numbers |
| ABSA | bank-absazajj | api-token, client-ca, edge-tls | API key + SWIFT key + channel-id |
| FNB (FirstRand) | bank-firnzajj | api-token, client-ca, edge-tls | client-id/secret, callback, vault ref, QA creds, transport key |
| Nedbank | bank-nedszajj | api-token, client-ca, edge-tls | api-key, client-id/secret, channel-id |
| Investec | bank-iveszajj | api-token, client-ca, edge-tls | api-key, client-id/secret |
| Capitec | bank-cablzajj | api-token, client-ca, edge-tls | full H2H set + transport cert PFX + trusted-topology |
| Bidvest | bank-bidbzajj | api-token, client-ca, edge-tls | client-id/secret |
| African Bank | bank-afrczajj | edge-gateway only | client-id/secret |
| Postbank | bank-posczajj | edge-gateway only | — |
| Sasfin | bank-sasfzajj | edge-gateway only | — |
| UBank | bank-ubanzajj | edge-gateway only | — |
| SARB | bank-sarbzajp | edge-gateway only | api-key, compliance-key, jwt-secret |
| Discovery | bank-disczajj | edge-gateway only | — |
| Ithala | bank-ithlzajj | edge-gateway only | client-id/secret |
| EML | bank-emlmzajj | edge-gateway only | — |
| Grid | bank-gridzajj | edge-gateway only | — |
| Zero Bank | bank-zermzajj | edge-gateway + pairing manifest | client-id/secret |
| CBZ | bank-cbzazajj | edge-gateway only | — |
| Standard Chartered | bank-scblzajj | edge-gateway only | — |
| Stanlib | bank-slibzajj | edge-gateway only | — |

## Notes

- `edge-gateway-secrets` per namespace carries `serviceBusConnection` — the bank node's Service Bus credential (shared `korenet-servicebus` namespace).
- Bank agent nodes are **evidence conduits** — they hold no bank-side payment credentials by design; payment initiation uses the connector creds in KV + k8s api-tokens.
- Mercantile has no `bank-*` namespace on this cluster — its node runs in the `korenet` namespace on the primary cluster; no dedicated credential set found in `koreconfigsa`.
- TymeBank creds exist in KV (`TYME-BANK-CLIENT-*`) but no bank namespace on this cluster.

## Update 2026-11-26 — dormant observer stacks deployed

Full `korenet-edge` helm release (edge + bank-server + bank-agent + mTLS gateway, 2 replicas each) deployed to all 12 previously agent-node-only SA namespaces: bank-afrczajj, bank-cbzazajj (TymeBank), bank-disczajj, bank-emlmzajj, bank-gridzajj, bank-ithlzajj, bank-lisazajj (Mercantile), bank-sarbzajp, bank-sasfzajj, bank-scblzajj, bank-slibzajj, bank-ubanzajj. All pods Ready.

Provisioned per bank: 2 UAMIs + federated creds (edge observer / bank server), `edge_ledger_<slug>` DB in edge-ledger-pool + `bank_<bic>` Postgres DB, Entra SQL user + observer.observation_events append-only grants, api-token/client-ca/edge-tls secrets, `<slug>-ledger-sync` Service Bus subscriptions. Gateway is ClusterIP (pre-grant); no public surface. Post-grant (bank-side credential issuance) still required before LoadBalancer/DNS activation per RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.

## Update 2026-11-26 (2) — Postbank + Zero Bank added

bank-posczajj and bank-zermzajj received the same full dormant stack (helm release, UAMIs, edge_ledger + bank_<bic> DBs, Entra SQL users, secrets, Service Bus subs). All pods Ready. SA bank coverage is now complete: 21 SA bank namespaces with full edge tier; remaining bank-* namespaces are Uganda/US/Mexico/Eswatini scope.

## Update 2026-11-27 — full edge stack deployed to all SA bank namespaces

All 21 `bank-*` namespaces on `aks-korenet-banks-southafricanorth` now run the complete `korenet-edge` helm release (edge ×2, bank-server ×2, bank-agent ×2, mTLS gateway ×2 ClusterIP, shadowMode, no public surface — pre-grant contract).

Provisioned for the 14 newly-covered banks (african-bank, tymebank, discovery, eml-mutual, grindrod, ithala, mercantile, sarb, sasfin, standardchartered, stanlib, ubank, postbank, zerobank):
- 28 UAMIs + federated credentials (`id-edge-<slug>-observer`, `id-bank-<slug>-server`)
- 14 `edge_ledger_*` DBs on `sql-sa-bank-observers-prod` (elastic pool)
- Entra database users `edge-<slug>-observer` (SID = MI clientId) + `observer.observation_events` append-only schema — verified in all 14 DBs
- Per-bank k8s secrets (api-token, client-ca, edge-tls), `webhook-secret` key, `<slug>-ledger-sync` Service Bus subscriptions
- edge2 nodepool autoscaler max raised 12→20 to absorb scheduling

Image: `korenet-edge@mssql-20261020` (b6c6c07d) — MSSQL path, matching chart schema.
