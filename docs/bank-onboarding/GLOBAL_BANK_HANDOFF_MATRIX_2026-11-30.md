# Global Bank Handoff & Allowlisting Matrix — Consolidated

**Generated:** 2026-11-30 by Devin — **updated same day after implementation pass**
**Status:** `DRAFT` — evidence inventory only. Nothing in this document is a payment instruction, proof of funds, bank acknowledgement, account-opening approval, production credential, common-account designation, subledger authorization, or authority to move value. Bank-originated evidence remains the only acceptance proof (see `KRN-DBANK-TECH-SUBLEDGER-20260826-001` §16 acceptance boundary).

**2026-11-30 implementation delta (owner-instructed, "all in-scope banks granted", full-attach approved):**
- **8 additional SA banks promoted to dedicated egress**: `rg-korenet-edge-{african-bank,tymebank,discovery,eml-mutual,grindrod,ithala,mercantile,postbank}-production` created in southafricanorth with `pip-gw-edge-*` Standard/Static PIPs; `korenet-edge-gateway` flipped `ClusterIP→LoadBalancer` via `helm upgrade --reuse-values --set gateway.serviceType=LoadBalancer` + Azure PIP annotations; Network Contributor granted to cluster identity `56412df3-…` on all 14 new RGs (matching the absa pattern). **All 8 LB bindings completed and verified 2026-11-30** after RBAC propagation (postbank required a reconcile annotation to force re-sync).
- **6 remaining SA banks unblocked via quota increase**: `IPv4StandardSkuPublicIpAddresses` in southafricanorth raised 30→60 (quota request `915f4bf9-7d23-405e-b6a0-b2f796699fa7`, approved same-day). PIPs created and gateways bound for `sarb` `4.168.225.16`, `sasfin` `4.168.233.172`, `standardchartered` `102.37.103.163`, `stanlib` `4.168.233.178`, `ubank` `102.37.121.205`, `zerobank` `20.87.208.241`. Helm releases needed `--server-side=true --force-conflicts` (kubectl-set field-manager conflicts on bank-agent). **All 21 SA banks now have bound dedicated edge IPs.**
- **BBVA Service Bus + registry gaps closed**: created `bbva-ledger-sync` subscription on `rail-events` (korenet-servicebus) with `bank-scope-transitional` SqlFilter `bankId IN ('BBVA') OR bankId IS NULL`; authored `bbva-pairing-manifest` secret (korenet ns, BAP-BBVAESMM-KORE-CENTRAL-ES-001 delegation, jurisdiction ES) and inserted the 3 `railsync.bank_agent_node` rows (`edge.bbva`/`bankface.bbva`/`korenet.bank-rail.bbva`.production.westeurope, enabled=true, production_enabled=false) in `KoreNetProd` — matching the ABN-AMRO/BOJ/SMBC convention exactly. `config/banks/boj.yaml` added.
- **BBVA S.A. onboarded (shadow)**: `bank-bbvaesmm` namespace created on `aks-korenet-banks-westeurope` with full institution metadata; `edge-gateway-secrets` hydrated; `bbva-agent-node` (`bank-agent-node:1.2.0-bankidfilter`) deployed 1/1 Running. Remaining governed steps authored as `RB-ONBOARD-BBVAESMM-001` (PENDING_IMPLEMENTATION — needs executor script + owner approval envelope). Bank profiles added: `config/banks/bbva.yaml`, `config/banks/smbc.yaml`.
- **Japan**: all four banks (BOJ, MUFG, Mizuho, SMBC) carry agent-nodes. A **JP-adapted edge program was authored 2026-11-30** (bank configs, `RB-JP-BANK-EDGE-OBSERVERS-ROLLOUT-001`, executor script, chart-schema relaxation permitting non-ZA compliance) — rollout remains blocked on JP prerequisites (edge-node labels, WI, secrets, SQL observer infra); see §2.
- **FNB "duplicate" resolved**: `korenet`-ns `fnb-agent-node` is the bespoke FNB integration service (`fnb-agent-node@sha256:…`, layer=integrations), NOT a duplicate of `bank-firnzajj`'s generic `bank-agent-node:1.1.7`. Intentional per `bank_agent_node_rollout.py` NAME_OVERRIDES.

**Evidence basis:**
- Live `kubectl` reads against all ten `aks-korenet-banks-*` regional clusters (2026-11-30).
- Live `az` reads of `rg-korenet-edge-*` resource groups and public IP resources (2026-11-30).
- Public DNS resolution via 8.8.8.8 for `*.edge.korenet.cloud` (2026-11-30).
- Repo: `docs/mqsga/regional-fleet-inventory.json`, `docs/mqsga/global-banking-discovery-gap-assessment-2026-11-02.md`, `docs/mqsga/ecosystem-register.json`, `bank_edge_docs_all/` catalogue.
- Public vendor documentation for Bank of Japan, SMBC, and BBVA (URLs in §5).

---

## 1. South Africa — all banks (`aks-korenet-banks-southafricanorth`, `rg-korenet-banks-southafricanorth`)

31 `bank-*` namespaces live. **21 are South African banks**; all 21 now carry the full `korenet-edge` chart (edge + bank-agent + bank-server + gateway, 4 deployments each at 2/2) plus a dedicated `bank-agent-node`. The 10 remaining namespaces host non-SA institutions (Uganda/Eswatini/US) and have agent-nodes only, no edge.

| # | Bank | Namespace | Agent node(s) | korenet-edge | Dedicated edge public IP |
|---|------|-----------|---------------|--------------|--------------------------|
| 1 | Absa Bank | `bank-absazajj` | absa-agent-node | 4/4 @2/2 | `102.133.227.11` (rg-korenet-edge-absa-production) |
| 2 | African Bank | `bank-afrczajj` | african-bank-agent-node | 4/4 @2/2 | `102.133.226.213` (rg-korenet-edge-african-bank-production) — **new 2026-11-30** |
| 3 | Bidvest Bank | `bank-bidbzajj` | bidvest-agent-node | 4/4 @2/2 | `4.168.234.48` (rg-korenet-edge-bidvest-production) — **new since 2026-08-26 pack** |
| 4 | Capitec Bank | `bank-cablzajj` | capitec-agent-node | 4/4 @2/2 | `4.168.234.235` (rg-korenet-edge-capitec-production) — **new since 2026-08-26 pack** |
| 5 | TymeBank | `bank-cbzazajj` | tymebank-agent-node | 4/4 @2/2 | `102.37.125.104` (rg-korenet-edge-tymebank-production) — **new 2026-11-30** |
| 6 | Discovery Bank | `bank-disczajj` | discovery-agent-node | 4/4 @2/2 | `20.164.212.126` (rg-korenet-edge-discovery-production) — **new 2026-11-30** |
| 7 | EML Mutual Bank | `bank-emlmzajj` | eml-mutual-agent-node | 4/4 @2/2 | `20.87.217.36` (rg-korenet-edge-eml-mutual-production) — **new 2026-11-30** |
| 8 | First National Bank (FirstRand) | `bank-firnzajj` | fnb-agent-node **+ rmb-agent-node** | 4/4 @2/2 | `20.87.27.19` (rg-korenet-edge-fnb-production). *The 2026-08-26 pack listed a second FNB IP `40.123.249.25` — live Azure shows that IP belongs to **Investec**, not FNB; the pack table should be corrected.* |
| 9 | Grindrod Bank | `bank-gridzajj` | grindrod-agent-node | 4/4 @2/2 | `102.37.8.244` (rg-korenet-edge-grindrod-production) — **new 2026-11-30** |
| 10 | Ithala SOC | `bank-ithlzajj` | ithala-agent-node | 4/4 @2/2 | `102.37.9.147` (rg-korenet-edge-ithala-production) — **new 2026-11-30** |
| 11 | Investec Bank | `bank-iveszajj` | investec-agent-node | 4/4 @2/2 | `40.123.249.25` (rg-korenet-edge-investec-production) |
| 12 | Mercantile Bank | `bank-lisazajj` | mercantile-agent-node | 4/4 @2/2 | `4.221.80.155` (rg-korenet-edge-mercantile-production) — **new 2026-11-30** |
| 13 | Nedbank | `bank-nedszajj` | nedbank-agent-node | 4/4 @2/2 | `102.133.161.247` (rg-korenet-edge-nedbank-production) |
| 14 | Postbank | `bank-poskzajj` | postbank-agent-node | 4/4 @2/2 | `4.221.135.137` (rg-korenet-edge-postbank-production) — **new 2026-11-30**; namespace+edge new (2d) |
| 15 | South African Reserve Bank | `bank-sarbzajp` | sarb-agent-node | 4/4 @2/2 | `4.168.225.16` (rg-korenet-edge-sarb-production) — **new 2026-11-30** (central bank — see §4 caveat) |
| 16 | Sasfin Bank | `bank-sasfzajj` | sasfin-agent-node | 4/4 @2/2 | `4.168.233.172` (rg-korenet-edge-sasfin-production) — **new 2026-11-30** |
| 17 | Standard Bank | `bank-sbzazajj` | standardbank-agent-node | 4/4 @2/2 | `20.164.209.200` (pip-gw-edge-standard-bank) **+ `4.221.90.15` (pip-edge-standardbank-vm — new)** (rg-korenet-edge-standard-bank-production) |
| 18 | Standard Chartered SA | `bank-scblzajj` | standardchartered-agent-node | 4/4 @2/2 | `102.37.103.163` (rg-korenet-edge-standardchartered-production) — **new 2026-11-30** |
| 19 | Stanlib | `bank-slibzajj` | stanlib-agent-node | 4/4 @2/2 | `4.168.233.178` (rg-korenet-edge-stanlib-production) — **new 2026-11-30** (asset manager, not a bank — onboarding semantics differ) |
| 20 | UBank | `bank-ubanzajj` | ubank-agent-node | 4/4 @2/2 | `102.37.121.205` (rg-korenet-edge-ubank-production) — **new 2026-11-30** |
| 21 | Bank Zero | `bank-zermzajj` | zerobank-agent-node | 4/4 @2/2 | `20.87.208.241` (rg-korenet-edge-zerobank-production) — **new 2026-11-30**; namespace+edge new (3d) |

Additional `korenet` namespace workload: a second `fnb-agent-node` also runs in the shared `korenet` namespace on this cluster — duplicate-agent posture to reconcile.

### Non-SA namespaces hosted on the SA cluster (agent-node only, no edge)

| Namespace | Institution |
|---|---|
| `bank-barcugkx` | Absa Bank Uganda |
| `bank-citiugka` | Citibank Uganda |
| `bank-dfcuugka` | DFCU Uganda |
| `bank-eqblugka` | Equity Bank Uganda |
| `bank-sbicugkx` | Stanbic Uganda |
| `bank-ugbaugka` | Bank of Uganda |
| `bank-cschus6s` | Charles Schwab (NY) |
| `bank-sbicszmx` | Standard Bank Eswatini |
| `bank-sbswszmb` | SBS Bank Eswatini |
| `bank-swazszmb` | Central Bank of Eswatini |

**Dedicated-IP coverage:** **21 of 21 SA banks** now have a bound dedicated `rg-korenet-edge-*` public IP (verified 2026-11-30, after the southafricanorth `IPv4StandardSkuPublicIpAddresses` quota was raised 30→60 — request `915f4bf9-7d23-405e-b6a0-b2f796699fa7`). Dedicated-source-IP allowlisting per the 2026-08-26 manual §3.1 is now available for every SA bank.

---

## 2. Japan — `aks-korenet-banks-japanwest`, `rg-korenet-banks-japaneast`

| Bank | Namespace | Agent node | Edge chart | Dedicated IP RG |
|---|---|---|---|---|
| **Bank of Japan** | `bank-bojpjpjt` (created 2026-11-26) | boj-agent-node 1/1 | none | none |
| MUFG (BOTKJPJT) | `bank-botkjpjt` | mufg-agent-node 1/1 | none | none |
| Mizuho (MHCBJPJT) | `bank-mhcbjpjt` | mizuho-agent-node 1/1 | none | none |
| **Sumitomo Mitsui (SMBCJPJT)** | `bank-smbcjpjt` | smbc-agent-node 1/1 | none | none |

All four agent-nodes are 1/1 Ready. **No `korenet-edge` chart is deployed in any japanwest bank namespace** and no dedicated edge RG/IP exists for Japan. KoreNet-side presence = agent-node only; no bank-side acceptance is evidenced.

**JP edge program — artifacts authored 2026-11-30 (not yet deployed):**
- `Infrastructure/edge-nodes/configs/{boj,mufg,mizuho,smbc}.yaml` — JP values (JP residency, JPY settlement, `sarbEnabled/popiaEnabled: false`, FSA-JP licence reference); all 4 render cleanly against the chart.
- `config/runbooks/RB-JP-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml` + `Scripts/rb_jp_bank_edge_observers_rollout_001.py` — mirrors the SA rollout contract (preGrant/postGrant, `publicSurfacePostGrantOnly`), with the live japanwest OIDC issuer `70b6ca0f-…`.
- **Chart schema relaxed**: `values.schema.json` `edgeNode.compliance.sarbEnabled`/`popiaEnabled` changed `const: true` → `type: boolean` — previously the chart could not legally render for any non-ZA bank. SA deployments unaffected (their configs still set both `true`).
- **Edge nodepool — RESOLVED 2026-11-30**: japanwest regional vCPU quota was 0; filed + approved via Quota API (`cores` 20→50, `standardDSv6Family` 10→20 — DSv3 is deprecated so D2s_v6 was used, matching SA `edge2`). Created nodepool `edge` (3× Standard_D2s_v6, labels `environment=pilot, region=japanwest, role=edge-node`) — nodeSelector prerequisite satisfied.
- **Workload identities — RESOLVED 2026-12-01**: 8 managed identities + federated creds in rg-korenet-banks-japanwest (`id-edge-{boj,mufg,mizuho,smbc}-observer` + `id-bank-{boj,mufg,mizuho,smbc}-server`, subjects bound to `korenet-edge`/`korenet-edge-bank-server` SAs).
- **Observer SQL — RESOLVED 2026-12-01**: `sql-jp-bank-observers-prod` (japanwest, public access disabled, Entra admin `uami-mcp-eventbus-korenet-prod`, admin pw in KV) + `edge-ledger-pool` (Standard 50) + `edge_ledger_{boj,mufg,mizuho,smbc}` Online + PE/DNS/peering wired to the AKS VNet. Remaining: per-bank Entra SQL users (in-cluster bootstrap step).
- **Entra SQL users — RESOLVED 2026-12-01**: in-cluster bootstrap job (WI token via UAMI `uami-mcp-eventbus-korenet-prod` — now attached as the JP server's primary identity + added to Entra Directory Readers; FIC `fic-jp-sql-bootstrap` added for the japanwest OIDC issuer) created `id-edge-{boj,mufg,mizuho,smbc}-observer` as EXTERNAL_USER with db_datareader+db_datawriter in all 4 DBs.
- **JP rollout executor — DRY_RUN COMPLETED 2026-12-01** for all four banks with real bindings (image digests verified against current ACR heads).
- **Remaining blockers**: per-bank TLS/client-CA/api-token secrets only (bank-issued — never fabricated). Everything else required for `helm install` pre-grant (ClusterIP, dormant) is in place.
- **Credential-material request letters — PRODUCED 2026-12-01**: `Scripts/gen_edge_credential_material_requests.py` generated Kore Collective letterhead PDFs for all 8 PENDING_BANK_CERTS banks (boj/mufg/mizuho/smbc/bbva/cschus6s/revonl22/sdsbszmb) into their `bank_edge_docs_all/.../letters/` folders — requesting mTLS client-CA chain, TLS server-cert expectations, API token issuance and the approved secure exchange channel. Advisory drafts; owner review before dispatch.

---

## 2a.0 Bank-side pairing grants — SIGNED, evidence on file 2026-12-01

**Bank of Japan, Deutsche Bank, SMBC and the ECB have all signed** their USETTL pairing agreements. Evidence of record:

| Bank | Pairing | Evidence of record | Estate presence |
|---|---|---|---|
| SMBC (SMBCJPJT) | `BAP-SMBCJPJT-KORE-TREASURY-JP-001` | `USETTL_MANIFEST_SMBC.pdf` — member sheet, ADMITTED 2026-11-24T14:03:10Z with `signed-manifest` evidence, filed in doc-pack `confirmations/` | `bank-smbcjpjt` japanwest |
| Bank of Japan (BOJPJPJT) | `BAP-BOJPJPJT-KORE-CENTRAL-JP-001` | scanned executed agreement `03_SIGNED_PAIRING_AGREEMENT.pdf` — signature page verified: Kore Collective signatory + **Toshitada Oku** for Bank of Japan; filed in doc-pack `confirmations/` | `bank-bojpjpjt` japanwest |
| Deutsche Bank (DEUTDEFF/DEDB) | signed per owner-provided agreement | artifact shared by owner | `bank-deutdeff` + `bank-deutdedb` westeurope |
| ECB (ECBFDEFF) | signed per owner-provided agreement | artifact shared by owner | `bank-ecbfdeff` westeurope — live namespace, central-bank relationship scope |

BoJ relationship contact recorded: Kimiaki Shinozaki, Head of Balance of Payments Division, International Department (`kimiaki.shinozaki@boj.or.jp`).

**Grants do NOT clear the remaining channel prerequisites** — per the SMBC member sheet itself, outstanding items are: channel credentials (H2H/API + CF-Access token), live channel enrolment (`PENDING_BANK_CHANNEL`), settlement/nostro coordinates, conformance contact. Edge gateways remain `PENDING_BANK_CERTS` until cert material arrives. The USD 7,700,000 release obligation noted in the SMBC member sheet is an owner-level commitment — no agent action.

## 2a. SA workload residency enforcement — 2026-12-01

Owner directive: all SA workloads must run in SA regions; `*-ledger-sync-worker` is the standing exception (Service Bus `korenet-servicebus` lives in korenetprod/eastus).

- **47 stale SA-specific deployments deleted from `akskoreneet` (eastus) `korenet` ns**: all `{sa-bank}-agent-node`, `fnb-*` extras (fnb-bank-node, fnb-edge, fnb-qa-harness, fnb-report-poller), `standardbank-h2h-credentials-page`, and all `edge-{bank}-southafricanorth` observers — 46 were already dormant 0/0; `standardchartered-agent-node` was live 1/1 (older image 1.1.6, duplicate consumer of `standardchartered-ledger-sync`) and was scaled to 0 then deleted. Full manifest backup exported before deletion.
- **Kept on eastus**: all `*-ledger-sync-worker` (exception) and non-SA subsidiaries (absa-uganda, edge-absa-uganda-eastafrica, fnb-botswana, fnb-namibia, charles-schwab-ny).
- **SA side verified healthy**: 34 agent-node deployments on `aks-korenet-banks-southafricanorth`, all ready — no SAN workloads were touched.

## 2b. RB-ONBOARD-* runbook family — implemented 2026-11-30

All five sibling onboarding runbooks now have authored executors (`Scripts/rb_onboard_*_001.py`), dry-run evidence, and status ACTIVE:

| Runbook | Bank | Namespace (live) | Executor outcome |
|---|---|---|---|
| RB-ONBOARD-BBVAESMM-001 | BBVA S.A. | `bank-bbvaesmm` (westeurope) | executed earlier this session |
| RB-ONBOARD-CSCHUS33-001 | Charles Schwab & Co. (live BIC `CSCHUS6S`) | `bank-cschus6s` (southafricanorth) | **EXECUTED** — substrate already present; 3 SAN shadow registry rows added (pre-existing eastus rows remain `productionEnabled=true`) |
| RB-ONBOARD-REVOGB21-001 | Revolut Ltd (live BIC `REVONL22`) | `bank-revonl22` (westeurope) | **EXECUTED** — substrate already present; 3 westeurope shadow registry rows added |
| RB-ONBOARD-SDSBSZMB-001 | Swazi Bank | `bank-sdsbszmb` (southafricanorth) | **EXECUTED** — namespace + `swazi-bank-agent-node` 1/1 + `edge-gateway-secrets` created ad-hoc, then executor created `sdsbszmb-ledger-sync` sub+rule, `swazi-bank-pairing-manifest`, 3 registry rows |
| RB-ONBOARD-SBICSZMX-001 | Standard Bank Eswatini | `bank-sbicszmx` (southafricanorth) | **EXECUTED** — substrate already present; 3 SAN shadow registry rows confirmed |

Yaml targets were reconciled to live names (stale `cschus33`/`revogb21` slugs vs live `cschus6s`/`charles-schwab-ny`, `revonl22`/`revolut`). All registry rows are `enabled=true, productionEnabled=false` (shadow). Edge gateways remain `PENDING_BANK_CERTS` everywhere — bank-issued TLS/client-CA material is required and is never fabricated.

## 3. BBVA — DEPLOYED (shadow) on westeurope

- `bank-bbvaesmm` namespace exists on `aks-korenet-banks-westeurope` (created 2026-11-30) with `bbva-agent-node` 1/1 Running, `edge-gateway-secrets` hydrated, `bbva-ledger-sync` Service Bus subscription + scoped rule, `bbva-pairing-manifest` secret, and 3 `railsync.bank_agent_node` registry rows — **full parity with peer westeurope bank namespaces including registry**.
- `config/banks/bbva.yaml` authored; `RB-ONBOARD-BBVAESMM-001` authored (PENDING_IMPLEMENTATION — executor script not yet written, same as all sibling `RB-ONBOARD-*` runbooks; the substrate steps it describes are now largely DONE ad-hoc).
- `bank_edge_docs_all/` now contains a pack for **BBVA, S.A. (Spain, `BBVAESMM`)** under `EUROPE/Spain (ES)` (generated 2026-11-30), alongside the subsidiary packs (Argentina `BFRPARBA`, Peru `BCONPEPL`/`BNPEPEP1`, China `BBVACNSH`).
- Classification: `IMPLEMENTED` for KoreNet-side shadow substrate (namespace, agent-node, secrets, Service Bus, pairing manifest, registry rows); `PENDING` only for bank-side credentials/channel election (API_Market vs PSD2 XS2A) and optional dedicated edge IP (`rg-korenet-edge-bbva-production` in westeurope).

---

## 4. Central-bank caveat (BoJ, SARB, Bank of Eswatini, Bank of Uganda)

Central banks do not operate commercial correspondent accounts or issue OAuth/mTLS client credentials the way commercial banks do. `bank-bojpjpjt` and `bank-sarbzajp` namespaces prove KoreNet-side scaffolding only. Any "onboarding" with a central bank is a different instrument class (e.g., BoJ is reachable for statistics via its public API; settlement access runs through BOJ-NET participants, not direct account relationships). Do not present these namespaces as commercial bank integrations.

---

## 5. External onboarding facts — Bank of Japan, SMBC, BBVA

### Bank of Japan (BOJ)

- **No commercial banking API.** The only public programmatic interface is the **BOJ Time-Series Data Search API** (`https://www.stat-search.boj.or.jp/api/v1/…`, launched 2026-02-18): `/getDataCode`, `/getDataLayer`, `/getMetadata`; JSON/CSV; no auth required; usage terms require credit notice and prohibit excessive access.
- Sources: `boj.or.jp/en/statistics/outline/notice_2026/not260218a.htm`, `stat-search.boj.or.jp/info/api_manual_en.pdf`.
- Settlement/market infrastructure is **BOJ-NET** (FTS + JGB Services), accessible only to participating financial institutions — not a self-serve integration.
- Implication: a `boj-agent-node` can only ever be a data/intelligence consumer unless BoJ enters a specific agreement. There is no OAuth/SFTP/mTLS credential set to request in the standard §6.1 sense.

### Sumitomo Mitsui Banking Corporation (SMBC, `SMBCJPJT`)

- **SMBC Connect API** (corporate treasury channel): authentication API, payment initiation API, payment acceptance inquiry API, account balance/statement API (announced "coming soon"); APAC rollout from April 2026; sandbox available; ISO 20022-style messaging, ERP/TMS integration.
  - Source: `smbc.co.jp/global/smbc-connect/api/`
- **SMBC Developer Portal (SMBC Digital, EMEA)**: Berlin Group NextGenPSD2 XS2A implementation — AISP (account info, balances, transactions) + PISP (payment initiation, authorisation, funds confirmation), dynamic client registration + consent. Note: published endpoints cover SMBC Bank International plc (London), SMBC Bank EU AG (Frankfurt/Paris), SMBC Düsseldorf, SMBC Brussels — i.e., the **EMEA entities**, not SMBC Tokyo (`SMBCJPJT`) directly. Tokyo corporate connectivity is via SMBC Connect / SMAR&TS / Host-to-Host / SWIFT for Corporates.
  - Source: `developer.smbcdigital.com`, `/docs/technical-reference`
- SMBC is "first bank headquartered in Asia to attain SWIFT Bank Readiness Certification across APAC" and a CGI member (SMBC Asia transaction banking page).
- Implication: for `bank-smbcjpjt`, the correct credential request is the **SMBC Connect corporate API pack** (H2H/SWIFT/API), not the EMEA XS2A developer portal — that portal serves different legal entities.

### BBVA (`BBVAESMM`, Spain)

- **BBVA API_Market** (`bbvaapimarket.com`): corporate APIs — Business Payments (real-time SEPA/instant credit transfers), Reconciliation (intraday movements for auto-reconciliation), FX, Customers, Click&Pay, Merchants management, SEPA Request to Pay, Validations (Valitic account-ownership check).
- **PSD2 XS2A channel** (Spain): sandbox `https://apis-i.redsys.es:20443/psd2/xs2a/api-entrada-xs2a/services/BBVA/v1.1`, production `https://psd2.redsys.es/api-entrada-xs2a/services/BBVA/v1.1`; OAuth at `hubpsd2.redsys.es`; Berlin Group PSD2 framework, SCA with 180-day extension.
- BBVA Mexico/Peru have separate API programs (SPEI/CoDi/QR, planilla, recaudos) — entity-specific; do not conflate with BBVA S.A. Spain.
- Implication: BBVA contracting entity decided as **BBVA S.A. (Spain, `BBVAESMM`)** and channel elected as **API_Market corporate APIs** (owner decision 2026-11-30; PSD2 XS2A remains fallback). Remaining: namespace/edge/registry substrate (DONE — see §3) and bank-issued credentials.

---

## 6. DNS observation — `*.edge.korenet.cloud` is wildcarded

All tested names — including banks with **no deployment at all** (`boj`, `smbc`, `bbva`, `tymebank`, `zerobank`, etc.) — resolve identically via public DNS:

```
<bank>.edge.korenet.cloud → CNAME *.cloud.microsoft.com → reroute.microsoft.com
→ Azure Front Door anycast IPs (20.76.201.171, 20.112.250.133, 20.231.239.246, 20.70.246.20 …)
```

**Every bank edge hostname resolves whether or not anything is deployed behind it.** DNS presence is therefore zero evidence of bank readiness — consistent with the 2026-08-26 manual §4 finding ("declared topology and DNS coordinates… not certified"). Any bank-facing allowlist/DNS confirmation must be backed by (a) the dedicated PIP attachment and (b) an authenticated endpoint check, not by resolution alone.

---

## 7. Gaps and recommended next actions

| # | Gap | Recommended action |
|---|-----|--------------------|
| G1 | BBVA S.A. absent (no namespace, edge, RG, or doc pack) | Decide contracting entity; author `bank-bbvaesmm` namespace plan + `rg-korenet-edge-bbva-production`; commission BBVA S.A. onboarding pack (subsidiary packs are not a substitute) |
| G2 | Japan banks have agent-nodes only — no edge chart, no dedicated egress | **JP-adapted edge program authored 2026-11-30** (§2): per-bank configs + rollout runbook + executor script + chart-schema fix. Deploy still blocked on JP prerequisites: `korenet.cloud/role=edge-node` node labels on japanwest, per-bank edge secrets, workload identities, and a JP observer SQL infra runbook |
| G3 | ~~6/21 SA banks on shared egress~~ **RESOLVED 2026-11-30** | Quota raised to 60; all 21 banks bound to dedicated PIPs |
| G4 | Wildcard DNS masks real readiness | Publish only per-bank records backed by attached PIPs, or document the wildcard explicitly in bank packs |
| G5 | BoJ/SARB semantics | Treat central banks as intelligence/data relationships, not payment corridors; exclude from settlement-rail matrices |
| G6 | Duplicate `fnb-agent-node` in SA `korenet` ns | Reconcile or document as intentional shadow |
| G7 | Doc-pack coverage | `bank_edge_docs_all/` covers ZA banks well but Japan(JP) lacks BOJ/MUFG/Mizuho/SMBC packs and Spain(ES) lacks BBVA S.A. — regenerate packs for actual namespace roster |

---

*Prepared for internal onboarding planning. Contains no secret values. Live state verified 2026-11-30; cluster state drifts — re-verify before quoting to any bank.*
