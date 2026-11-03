# KoreNet OMEGA777: SuperNode & General Benjii Federation, Discovery and Gap Report

**Directive:** KORENET OMEGA777: Universal SuperNode, Global Banking and AI Federation (Workstreams A and L, Part XXI matrices)
**Discovered:** 2026-11-03 10:25 UTC. **Repo:** `Kore-Collective-Pty-Ltd/KoreNet` main @ `54e9566995`
**Method:** read-only. Repository inspection, plus DNS and HTTPS GET probes from the Devin VM against 56 `*.korenet.cloud` hosts, with a nonsense-hostname control. I ran `Scripts/inspect_benjii_external_federation.py` without `--kubernetes`.
**Not observed (initial run):** AKS workloads, Service Bus subscriptions, Key Vault and Entra state, because the first Azure device-code sign-in expired. AKS was read later the same day; see section 9. Every other "runtime" cell below comes from public HTTPS only. Nothing was changed, and no messages or payments were sent.

> Status vocabulary: **LIVE_HTTP** (host answers on its own ingress), **UNCLAIMED** (the host returns the same `400` as a random nonsense name, which means no ingress rule exists), **DEGRADED** (5xx or no response), **REPO_ONLY** (code or config exists, no runtime evidence), **NOT_FOUND** (no artifact), **EXTERNALLY_BLOCKED** (needs a bank, operator or vendor action). By the directive's own Part XX rules, nothing in this report is **CERTIFIED**.

## 1. Headline findings

1. **No bank-resident SuperNode exists.** All 13 South African bank nodes in `config/banking/sa-bank-supernode-wiring.v1.yaml` are KoreNet-hosted, bank-facing nodes. One bank channel actually returns bank-originated data: FNB statement read, and only for account 63002389385. Investec's data endpoints return 401 because the API entitlement lapsed on the bank's side. Citi times out at the edge (504). Standard Bank is blocked on a Cloudflare Access service token. Absa needs a PSU consent grant. Six banks have no connector (`MISSING`).
2. **The 52 bank profiles in `config/banks/` are KoreNet-side configuration, not connectivity.** 49 of them set `integration.apiEndpoint: https://api.korenet.cloud`, which is KoreNet's own API, not the bank's. The wiring map has two wrong BICs. Bank Zero is listed as `ZERBZAJJ` and TymeBank as `TYMEZAJJ`. The BIC database (`CardManagementPortal.Module/wwwroot/data/bic-database.json`) and the bank profiles both say `ZERMZAJJ` and `CBZAZAJJ`.
3. **The original external General Benjii is NOT VERIFIED (level 0 of 8).** The inspector reports `federation_status: NOT_VERIFIED`, with no operator, identity, authenticated session or memory authorisation. No repo artifact names an external Kore.ai tenant, agent ID or endpoint. `services/kore_ai_integration` defaults to `https://ai.korenet.cloud/v1`, which is internal.
4. **Two of the directive's three named endpoints don't exist.** `benji-prime.korenet.cloud` (one "i") and `benjiimirror.korenet.cloud` are UNCLAIMED: they return the identical `400` that a random hostname gets. The real control plane is `benjii-prime.korenet.cloud` / `benjiiprime.korenet.cloud`, which is LIVE_HTTP (`/health` reports healthy, authority `KID-AGT-PRIME-20261024-…`). It has no OpenAPI or agent card. `gadget.korenet.cloud` is LIVE_HTTP (Inspector Gadget, Swagger 200).
5. **There is no single node registry; at least seven partial ones exist:** the `estate/` module registry (`Scripts/build_universal_estate.py`), the `KoreNetNodeRegistry` EF service (`KoreNet.Connectivity.Core`), the continental-bridge `node_registry_state`, the bridge registry (`Rtn.Module/Bridges`, `OMEGAFINAL_BRIDGE_REGISTRY.json`), `config/fleet/service-inventory.option3.yaml`, `sovereign-ecosystem-registry.yaml` and `portal-ecosystem-registry.yaml`. None records hosting model, operator, capability contract or certification evidence per node. Workstream B (PR 2) closes this gap.
6. **Conflict with directive rule XX.4 / §2.2.** `config/settlement/settlement-authority.v1.yaml` declares the internal sovereign record authoritative over bank records. The wiring map marks vault balances as `SOVEREIGN_ASSERTED — bank verification not required` (for example, Investec at 10B ZAR). Under the directive, those are internally produced figures and cannot count as bank-authoritative settlement evidence. The certification matrix (PR 3) will classify them `INTERNAL_ASSERTION`. I have not edited the owner-declared file.
7. **ChatGPT / OpenAI integration is NOT_FOUND.** I found no GPT Actions, remote MCP endpoint for ChatGPT, OAuth app or OpenAI workspace. The existing OpenAI usage is server-side fallbacks only (e.g. `MSTeamsNotification.Module/Services/GptResponsesFallbackService.cs`).
8. **Copilot / Teams is REPO_ONLY.** The repo has 60 manifest folders in `MSTeamsNotification.Module/TeamsAgentManifests`. 14 of the 70 `.github/agents` have no Teams manifest: the CSOB SK, EFG LU and SGBD BH bank/edge/rail agents, plus automation-architect, builder-agent, deployer-agent, smart-contract-auditor and worker-swarm. Foundry assistants were last recorded as unprovisioned, and the Teams catalog state was not observed.

## 2. Architecture gap matrix (Part II participation contract)

| Component | Repo artifact | Public runtime probe | Status |
|---|---|---|---|
| KoreMesh | `.github/agents/koremesh.agent.md`, `config/fleet/quantum-sovereign-mesh-topology.option3.yaml` | none (internal) | REPO_ONLY |
| KoreFabric | `Common.Fabric/`, `Fabric.Data/`, mcp-fabric-proxy | `mcp-fabric-proxy.korenet.cloud` UNCLAIMED | REPO_ONLY (public host) |
| QGM | `QGM_GRAPH_MODEL.md`, `QGM_INFINITY_GAP_ANALYSIS.md` (says the "entire QGM Infinity layer is the gap") | none | REPO_ONLY / design |
| KoreID | `services/koreid-platform`, `KoreNet.Connectivity.Core` | `koreid.korenet.cloud/health` 200 | LIVE_HTTP |
| KSSCP / Trust Fabric | KSSCP trust anchor (per QGM gap analysis) | none | REPO_ONLY |
| OmniVision / OmniView | `services/omniview`, `services/sentinel-omniview` | `omniview.korenet.cloud/health` 200 | LIVE_HTTP |
| Sentinel | `services/sentinel-krpt-api`, `Sentinel*/` | not probed (internal) | REPO_ONLY here (earlier discovery saw it running in the `sentinel` namespace) |
| Universal Settlement / PCF | `services/payment-confirmation-fabric`, `config/omegafinal/payment-confirmation-fabric.v1.yaml` | internal ClusterIP | REPO_ONLY here |
| Ledger Truth / Finality Mesh | `pipelines/deploy-finality-truth-mesh.yml`, PCF migrations | none | REPO_ONLY |
| ULL | `default/ull` (prior session) | internal | REPO_ONLY here |
| KoreOracle | Helm `korenet/koreoracle` | `koreoracle.korenet.cloud/health` 200 | LIVE_HTTP |
| Ullajd Oracle | **no artifact** | none | NOT_FOUND |
| KoreChain | `services/korechain-settlement` | `rpc.korenet.cloud` 201; `korechain-api.korenet.cloud` no response | LIVE_HTTP (RPC) / DEGRADED (API host) |
| KoreVaults | `services/vault-dashboard` | `vaults.korenet.cloud/health` 200 | LIVE_HTTP |
| Payment Hub | only `S1PaymentHubAdapter.cs` (adapter) | none | NOT_FOUND as a service |
| Ledger Mesh Sync | names in runbook scripts only | none | NOT_FOUND as a service |
| Rail Termination Nodes | `Rtn.Module/` | none | REPO_ONLY |
| Bank Agent Nodes | `services/bank-agent-node`, `bank-node`, `fnb-agent-node`, `edge-gateway` | `bank-api.korenet.cloud` 403 | REPO_ONLY / gated |
| MQSGA audit | 17 files (docs/config) | none | REPO_ONLY |
| General Benjii Federation Gateway | **no artifact** | none | NOT_FOUND |
| Benjii Prime | `services/benjii-prime`, Helm chart | `benjii-prime.korenet.cloud/health` 200 | LIVE_HTTP |
| OmegaPrime continuity kernel | `services/omegaprime` (Wave 001 doc: deployed, independence test passed 2026-10-10) | ClusterIP only | REPO_ONLY here |
| MCP hosts (devin, fabric-proxy, foundry-toolkit, redis, sql) | `deploy/k8s/mcp-*` | all five UNCLAIMED publicly | not exposed publicly (may be internal-only by design) |

Other probe results: `korerouter`, `korevalues` and `stablecoin` return **502**. `gas` and `korechain-api` don't answer. `flashloan` and `one` return **500** on `/healthz`. `kbtc` is UNCLAIMED. The full probe table is in Appendix A.

## 3. Institutional (bank) deployment matrix, South Africa wiring map

| Node | BIC | Hosting | Channel state (from wiring map) | Bank evidence | Blocker / owner |
|---|---|---|---|---|---|
| fnb | FIRNZAJJ | KoreNet-hosted bank-facing | Statement read verified for 1 account; other 7 accounts 400; payments AG01 | **Yes**, bank-originated statements (1 account) | FNB must bind the remaining accounts to the API contract (FNB relationship manager) |
| investec | IVESZAJJ | KoreNet-hosted | OAuth 200, all data endpoints 401 | No (lapsed since 2026-10-10) | Investec must re-enable the API subscription |
| standard_bank | SBZAZAJJ | KoreNet-hosted | Token endpoint behind Cloudflare Access (403) | No | SB access admin must issue a CF-Access service token |
| citibank | CITIUS33 | KoreNet-hosted | Credentials refused at edge, 504 | No | Citi onboarding / egress allow-list |
| absa | ABSAZAJJ | KoreNet-hosted | Connector partial; needs PSU consent (SSO) | No | Absa Access consent grant |
| capitec / capitec_business | CABLZAJJ | KoreNet-hosted | Connector registered, pull not implemented | No | Capitec API agreement + engineering |
| nedbank, african_bank, bidvest, ithala, tyme_bank, bank_zero | (various) | KoreNet-hosted | Connector **MISSING**; KV placeholders PENDING | No | Bank agreements + bank-issued credentials |

**Rest of the world:** 52 bank profiles (in 21 countries, all listed in Appendix B) contain no evidence of an institution-side agreement, credentials or endpoint, so every one is EXTERNALLY_BLOCKED. Waves 1–3 of Part X cannot start without bank-side institutional authorisation (rule XX.13).

## 4. General Benjii federation matrix (runbook levels 1–8)

| Endpoint | L1 DNS/TLS/HTTP | L2 ingress→pod | L3 OpenAPI/Agent Card | L4 external operator identity | L5 authn/scopes | L6 correlated round trip | L7 memory scopes | L8 production acceptance |
|---|---|---|---|---|---|---|---|---|
| `benjii-prime.korenet.cloud` (internal Benjii Prime) | PASS (200) | not observed | FAIL (`/openapi.json`, agent card 404) | N/A (internal) | not observed | N/A | N/A | not certified |
| `benji-prime.korenet.cloud` (as named in directive) | FAIL, UNCLAIMED (400 = control) | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| `benjiimirror.korenet.cloud` | FAIL, UNCLAIMED (400 = control) | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| `gadget.korenet.cloud` (Inspector Gadget) | PASS (302→Swagger 200) | not observed | PASS (Swagger; does not prove trust) | N/A (internal) | not observed | N/A | N/A | not certified |
| **Original external General Benjii (Kore.ai)** | **no endpoint known** | n/a | n/a | **FAIL**: no operator-provided tenant / agent ID | FAIL | FAIL | FAIL | FAIL |

**Verdict:** no direct or indirect connection to an external General Benjii exists in evidence. I need the original operator's Kore.ai tenant/project, agent ID, production endpoint, auth scopes and memory rights (runbook step 2). Until then, rule XX.2 forbids treating any internal instance as the original.

## 5. ChatGPT and Copilot integration matrix

| Surface | Artifact | Auth | Permissions | Status | Dependency |
|---|---|---|---|---|---|
| ChatGPT app / GPT Actions | none | none | none | NOT_FOUND | OpenAI workspace + app registration, remote MCP or Actions OpenAPI, OAuth (owner decision) |
| OpenAI server-side fallback | `GptResponsesFallbackService.cs` | API key (KV) | answer-only | REPO_ONLY | n/a |
| Teams agent apps (60 manifests) | `MSTeamsNotification.Module/TeamsAgentManifests` | Entra bot registrations | per-manifest | REPO_ONLY (catalog not observed) | Graph read of the tenant app catalog |
| Copilot declarative agents | `declarative-agent-manifest.json` per agent | Entra | read-only plugins | REPO_ONLY | M365 Copilot licence + catalog publish |
| Foundry assistants | `Scripts/provision_foundry_assistants.py` | Entra/KV | n/a | Last recorded unprovisioned | Foundry project |
| 14 agents without manifests | `.github/agents/*` | n/a | n/a | GAP | generator run |

## 6. Accountable blockers

| # | Blocker | Owner | Exact requirement |
|---|---|---|---|
| B1 | External General Benjii identity | Bryan (owner) → original Kore.ai operator | Tenant/project, agent ID, endpoint, OAuth audience/scopes, memory/knowledge grant |
| B2 | ChatGPT integration | Bryan | Decide whether to integrate at all; OpenAI workspace + app; scopes limited to read-only tools (rule XX.12) |
| B3 | FNB account binding | FNB | Add the 7 pending accounts to the issued API contract |
| B4 | Investec entitlement | Investec | Re-enable API subscription on the issued credentials |
| B5 | Standard Bank CF-Access token | Standard Bank access admin | Issue CF-Access-Client-Id/Secret service token |
| B6 | Absa consent | Absa | PSU consent grant via Absa Access SSO |
| B7 | Six banks with no connector | Each bank | API agreement + bank-issued credentials |
| B8 | Live Service Bus / Key Vault / Entra discovery | Bryan | AKS was read (section 9); Service Bus, Key Vault and Entra state are still not observed |
| B9 | Settlement-authority vs rule XX.4 | Bryan (owner decision) | Decide whether `SOVEREIGN_ASSERTED` balances stay classified as internal assertions (the recommended option, per the directive) |
| B10 | Wrong BICs in wiring map | Engineering | Correct Bank Zero to `ZERMZAJJ` and TymeBank to `CBZAZAJJ` in `sa-bank-supernode-wiring.v1.yaml` (the registry PR records the correct values and flags the drift) |

## 7. What happens next (option 4)

* **PR 2, canonical SuperNode registry (Workstream B):** one `config/supernodes/supernode-registry.v1.yaml` covering every node above. It records category (Part III A–L), hosting model (KoreNet-hosted vs bank-resident), operator, a read/write capability contract per integration and honest status. A validator plus CI checks cross-consistency with the bank wiring map and rejects self-asserted certification.
* **PR 3, certification matrix generator (Part XXI):** scores every registry entry on the 22 dimensions from evidence only, and emits the institutional, General Benjii and ChatGPT/Copilot matrices plus the blocker list.

## Appendix A: public host probes (`/`, `/health`, `/healthz`)

Control: `zz-nonexistent-22921.korenet.cloud` → 400. Every name resolves to the shared nginx LB `172.191.98.135` (wildcard DNS).

| Host | / | /health | /healthz | Class |
|---|---|---|---|---|
| academy.korenet.cloud | 200 | 200 | 200 | LIVE_HTTP |
| admin.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| atomic-settlement.korenet.cloud | 200 | 200 | 404 | LIVE_HTTP |
| atomicswap.korenet.cloud | 200 | 200 | 404 | LIVE_HTTP |
| auth.korenet.cloud | 404 | 404 | 404 | GATED/OTHER |
| bank-api.korenet.cloud | 403 | 403 | 403 | GATED/OTHER |
| bank.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| banking-api.korenet.cloud | 403 | 200 | 403 | LIVE_HTTP |
| banking.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| banks.korenet.cloud | 403 | 404 | 403 | GATED/OTHER |
| benji-prime.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| benjii-prime.korenet.cloud | 200 | 200 | 200 | LIVE_HTTP |
| benjiimirror.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| bonds.korenet.cloud | 403 | 404 | 403 | GATED/OTHER |
| card-issuance.korenet.cloud | 403 | 404 | 403 | GATED/OTHER |
| cards.korenet.cloud | 200 | 200 | 200 | LIVE_HTTP |
| crm.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| crypto.korenet.cloud | 200 | 200 | 200 | LIVE_HTTP |
| cryptohost.korenet.cloud | 200 | 200 | 200 | LIVE_HTTP |
| dex.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| escrow.korenet.cloud | 403 | 200 | 403 | LIVE_HTTP |
| exchange.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| explorer.korenet.cloud | 200 | 404 | 404 | LIVE_HTTP |
| flashloan.korenet.cloud | 200 | 200 | 500 | LIVE_HTTP |
| gadget.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| gas.korenet.cloud | 000 | 000 | 000 | DEGRADED |
| kbtc.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| kesf.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| korebank.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| korebridge.korenet.cloud | 000 | 200 | 000 | LIVE_HTTP |
| korechain-api.korenet.cloud | 000 | 000 | 000 | DEGRADED |
| koreid.korenet.cloud | 403 | 200 | 403 | LIVE_HTTP |
| korenext.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| korenow.korenet.cloud | 404 | 200 | 404 | LIVE_HTTP |
| koreoracle.korenet.cloud | 403 | 200 | 200 | LIVE_HTTP |
| korerouter.korenet.cloud | 502 | 404 | 502 | DEGRADED |
| koretradex.korenet.cloud | 404 | 404 | 404 | GATED/OTHER |
| korevalues.korenet.cloud | 502 | 404 | 502 | DEGRADED |
| mcp-devin.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| mcp-fabric-proxy.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| mcp-foundry-toolkit.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| mcp-redis.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| mcp-sql.korenet.cloud | 400 | 400 | 400 | UNCLAIMED |
| mcp-vectormesh.korenet.cloud | 404 | 200 | 200 | LIVE_HTTP |
| morrisonbank.korenet.cloud | 302 | 200 | 404 | LIVE_HTTP |
| ncd.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| omega777.korenet.cloud | 404 | 200 | 404 | LIVE_HTTP |
| omniview.korenet.cloud | 404 | 200 | 404 | LIVE_HTTP |
| one.korenet.cloud | 200 | 200 | 500 | LIVE_HTTP |
| payments.korenet.cloud | 403 | 404 | 403 | GATED/OTHER |
| rpc.korenet.cloud | 201 | 404 | 404 | LIVE_HTTP |
| smartcontracts.korenet.cloud | 200 | 200 | 404 | LIVE_HTTP |
| stablecoin.korenet.cloud | 502 | 404 | 502 | DEGRADED |
| suite.korenet.cloud | 200 | 200 | 404 | LIVE_HTTP |
| superadmin.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| trading.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |
| vaults.korenet.cloud | 302 | 200 | 200 | LIVE_HTTP |

## Appendix B: bank profiles by country (`config/banks/`). All are EXTERNALLY_BLOCKED, with no institution-side evidence

| Country | Profiles |
|---|---|
| ?? | ? (None) |
| AE | Emirates Islamic Bank PJSC (MEBLAEAD); Emirates NBD Bank PJSC (EBILAEAD) |
| AU | Australia and New Zealand Banking Group (ANZBAU3M); Commonwealth Bank of Australia (CTBAAU2S) |
| BH | Singapore Gulf Bank B.S.C. (SGBDBHB2XXX) |
| CA | Royal Bank of Canada (ROYCCAT2); Toronto-Dominion Bank (TDOMCATT) |
| CH | Credit Suisse Group AG (CRESCHZZ); UBS Group AG (UBSWCHZH); Zuercher Kantonalbank (ZKBKCHZZ) |
| CN | Bank of China Limited (BKCHCNBJ); Industrial and Commercial Bank of China (ICBKCNBJ) |
| DE | Deutsche Bank AG (DEUTDEFF); HSBC Trinkaus & Burkhardt GmbH (TUBDDEDD) |
| ES | Caja de Ahorros de Valencia, Castellon y Alicante (BANCAJA) (CVALESVVXXX); Banco Santander S.A. (BSCHESMM) |
| ET | Commercial Bank of Ethiopia (CBETETAA) |
| FR | BNP Paribas SA (BNPAFRPP); Societe Generale S.A. (SOGEFRPP) |
| GB | Barclays Bank PLC (BARCGB22); HSBC Bank plc (HBUKGB4B); Lloyds Bank PLC (LOYDGB2L); Revolut Ltd (REVOGB21); Standard Chartered PLC (SCBLGB2L); Wise Payments Limited (TRWIGB22) |
| IT | UniCredit S.p.A. (UNCRITMM) |
| JP | Mizuho Financial Group, Inc. (MHCBJPJT); Mitsubishi UFJ Financial Group (BOTKJPJT) |
| KW | National Bank of Kuwait S.A.K.P. (NBOKKWKW) |
| NL | ABN AMRO Bank N.V. (ABNANL2A); ING Bank N.V. (INGBNL2A); Cooperatieve Rabobank U.A. (RABONL2U) |
| QA | Qatar National Bank (Q.P.S.C.) (QNBAQAQA) |
| SG | DBS Bank Ltd (DBSSSGSG) |
| SZ | Central Bank of Eswatini (SWAZSZMB); SBS Bank Eswatini (formerly Swaziland Building Society) (SBSWSZMB); Eswatini Development and Savings Bank (Swazi Bank) (SDSBSZMB) |
| US | Bank of America, N.A. (BOFAUS3N); Citibank, N.A. (CITIUS33); Goldman Sachs Group, Inc. (GOLDUS33); JPMorgan Chase Bank, N.A. (CHASUS33); Kraken Digital Asset Exchange (KRKNUS33); Morgan Stanley Bank, N.A. (MSNYUS33); Wells Fargo Bank, N.A. (WFBIUS6S) |
| ZA | Absa Bank Limited (ABSAZAJJ); Bank Zero Mutual Bank (ZERMZAJJ); Capitec Bank Limited (CABLZAJJ); First National Bank Limited (FIRNZAJJ); Investec Bank Limited (IVESZAJJ); Nedbank Limited (NEDSZAJJ); Standard Bank of South Africa Limited (SBZAZAJJ); TymeBank Limited (CBZAZAJJ) |

## 9. Live AKS observation (added 2026-11-03, read-only)

Read as bryan@korenet.cloud with `az aks command invoke -g korenetprod -n akskoreneet` (`kubectl get` and `kubectl logs` only). The cluster has 51 namespaces, 2,195 deployments/statefulsets and 807 ingresses covering 716 hosts.

| Host / workload | Ingress rule | Deployment ready | Finding |
|---|---|---|---|
| `benjii-prime.korenet.cloud`, `benjiiprime.korenet.cloud` | `default/benjii-prime` | 1/1 | Real internal Benjii Prime (also `benjii-prime-staging/benjii-prime`) |
| `benji-prime.korenet.cloud` (directive name) | none | n/a | Confirms UNCLAIMED |
| `benjiimirror.korenet.cloud` | none | n/a | Confirms UNCLAIMED |
| `chatgpt.`, `openai.`, `copilot.korenet.cloud` | none | n/a | No ChatGPT/OpenAI ingress; confirms NOT_FOUND |
| `gadget.korenet.cloud` | `default/inspectorgadget` | 10/10 | Internal |
| `koreid.korenet.cloud` | `korenet/koreid` (+2) | `default/koreid` 1/1 | Internal |
| `omniview.korenet.cloud` | `default/omniview` | 10/10 | Internal |
| `koreoracle.korenet.cloud` | `korenet/koreoracle` (+2) | `koresafe-wallets/koreoracle` 1/1 | Internal |
| `vaults.korenet.cloud` | `default/korenet-vaults` | — | Internal |
| `rpc.korenet.cloud` | `korechain-mainnet/korechain-rpc` | `default/korechain-rpc` 1/1 | Internal |
| `mcp-vectormesh.korenet.cloud` | `korenet-copilot/mcp-vectormesh` | — | Internal |
| PCF | — | `default/payment-confirmation-fabric` 2/2 | Internal |
| Sentinel | — | `default/sentinel` 1/1; `korenet/sentinel-dashboard` 0 replicas | Internal |

**General Benjii federation path.** `KOREAI_ENDPOINT` is set in 73 deployments, and `KOREAI_ENABLED=true` is set in 314. Every `KOREAI_ENDPOINT` points to `http://koreai-integration.korenet.svc:80`, an in-cluster service; three `koreai-integration` deployments run images `koreai-integration:7.7.7` / `77.7.7`. Their endpoint variables all name `*.korenet.svc` services (LICK, UV, Sentinel, KoreMesh, ULL, KoreChain, GBCC and others). **No external Kore.ai tenant, bot, agent or URL is configured.** The repo default `KORE_AI_API_URL` in `services/kore_ai_integration/kore_ai_service.py` is `https://ai.korenet.cloud/v1`, which is also KoreNet-owned. The finding is unchanged: the original external General Benjii is NOT VERIFIED, and the "Kore AI" path in the cluster is internal.

**Runtime defect found.** In `default/koreai-integration`, the logs show `MessageBus: Azure Service Bus is not configured ... Refusing to start in offline mode`, so the GAPA SLA monitor retries every 60s. The `korenet` namespace copy connects to Service Bus normally. This is out of scope here and is recorded for follow-up.
