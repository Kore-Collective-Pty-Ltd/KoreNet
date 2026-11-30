# Global Bank Handoff & Allowlisting Matrix — Consolidated

**Generated:** 2026-11-30 by Devin — **updated same day after implementation pass**
**Status:** `DRAFT` — evidence inventory only. Nothing in this document is a payment instruction, proof of funds, bank acknowledgement, account-opening approval, production credential, common-account designation, subledger authorization, or authority to move value. Bank-originated evidence remains the only acceptance proof (see `KRN-DBANK-TECH-SUBLEDGER-20260826-001` §16 acceptance boundary).

**2026-11-30 implementation delta (owner-instructed, "all in-scope banks granted", full-attach approved):**
- **8 additional SA banks promoted to dedicated egress**: `rg-korenet-edge-{african-bank,tymebank,discovery,eml-mutual,grindrod,ithala,mercantile,postbank}-production` created in southafricanorth with `pip-gw-edge-*` Standard/Static PIPs; `korenet-edge-gateway` flipped `ClusterIP→LoadBalancer` via `helm upgrade --reuse-values --set gateway.serviceType=LoadBalancer` + Azure PIP annotations; Network Contributor granted to cluster identity `56412df3-…` on all 14 new RGs (matching the absa pattern). **All 8 LB bindings completed and verified 2026-11-30** after RBAC propagation (postbank required a reconcile annotation to force re-sync).
- **6 SA banks blocked by quota**: `IPv4StandardSkuPublicIpAddresses` in southafricanorth is 30/30 — `sarb`, `sasfin`, `standardchartered`, `stanlib`, `ubank`, `zerobank` have Network Contributor grants but no PIP yet. RGs created; PIPs pending quota increase or reclaim of idle non-bank PIPs (Corne*/superrmm/AVD-quickstart hold ~9).
- **BBVA S.A. onboarded (shadow)**: `bank-bbvaesmm` namespace created on `aks-korenet-banks-westeurope` with full institution metadata; `edge-gateway-secrets` hydrated; `bbva-agent-node` (`bank-agent-node:1.2.0-bankidfilter`) deployed 1/1 Running. Remaining governed steps authored as `RB-ONBOARD-BBVAESMM-001` (PENDING_IMPLEMENTATION — needs executor script + owner approval envelope). Bank profiles added: `config/banks/bbva.yaml`, `config/banks/smbc.yaml`.
- **Japan**: all four banks (BOJ, MUFG, Mizuho, SMBC) already carry agent-nodes — matches the global non-SA pattern (agent-node only; `korenet-edge` chart remains an SA-program). No edge rollout needed unless the SA observer model is extended to JP.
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
| 15 | South African Reserve Bank | `bank-sarbzajp` | sarb-agent-node | 4/4 @2/2 | none provisioned (central bank — see §4 caveat) |
| 16 | Sasfin Bank | `bank-sasfzajj` | sasfin-agent-node | 4/4 @2/2 | none provisioned |
| 17 | Standard Bank | `bank-sbzazajj` | standardbank-agent-node | 4/4 @2/2 | `20.164.209.200` (pip-gw-edge-standard-bank) **+ `4.221.90.15` (pip-edge-standardbank-vm — new)** (rg-korenet-edge-standard-bank-production) |
| 18 | Standard Chartered SA | `bank-scblzajj` | standardchartered-agent-node | 4/4 @2/2 | none provisioned |
| 19 | Stanlib | `bank-slibzajj` | stanlib-agent-node | 4/4 @2/2 | none provisioned (asset manager, not a bank — onboarding semantics differ) |
| 20 | UBank | `bank-ubanzajj` | ubank-agent-node | 4/4 @2/2 | none provisioned |
| 21 | Bank Zero | `bank-zermzajj` | zerobank-agent-node | 4/4 @2/2 | none provisioned — **namespace+edge new (3d)** |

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

**Dedicated-IP coverage:** 15 of 21 SA banks now have a bound dedicated `rg-korenet-edge-*` public IP (verified 2026-11-30). The remaining 6 — `sarb`, `sasfin`, `standardchartered`, `stanlib`, `ubank`, `zerobank` — are blocked on the southafricanorth `IPv4StandardSkuPublicIpAddresses` quota (30/30); their RGs and RBAC grants exist, only the PIP is missing. Note: quota is regional — moving non-SA workloads to another cluster/region does **not** free southafricanorth PIP capacity; resolution requires a quota-increase request or reclaim of idle non-bank PIPs (Corne*/superrmm/AVD-quickstart hold ~9).

---

## 2. Japan — `aks-korenet-banks-japanwest`, `rg-korenet-banks-japaneast`

| Bank | Namespace | Agent node | Edge chart | Dedicated IP RG |
|---|---|---|---|---|
| **Bank of Japan** | `bank-bojpjpjt` (created 2026-11-26) | boj-agent-node 1/1 | none | none |
| MUFG (BOTKJPJT) | `bank-botkjpjt` | mufg-agent-node 1/1 | none | none |
| Mizuho (MHCBJPJT) | `bank-mhcbjpjt` | mizuho-agent-node 1/1 | none | none |
| **Sumitomo Mitsui (SMBCJPJT)** | `bank-smbcjpjt` | smbc-agent-node 1/1 | none | none |

All four agent-nodes are 1/1 Ready. **No `korenet-edge` chart is deployed in any japanwest bank namespace** and no dedicated edge RG/IP exists for Japan. KoreNet-side presence = agent-node only; no bank-side acceptance is evidenced.

---

## 3. BBVA — NOT DEPLOYED (gap)

- No `bank-*bbva*` namespace exists in **any** of the ten regional bank clusters (verified live 2026-11-30).
- No `rg-korenet-edge-bbva*` resource group or public IP exists.
- `bank_edge_docs_all/` contains document packs only for **BBVA subsidiaries**: Banco BBVA Argentina (`BFRPARBA`, AMERICAS), Banco BBVA Peru (`BCONPEPL`/`BNPEPEP1`, AMERICAS), BBVA China (`BBVACNSH`, ASIA). **No pack exists for BBVA, S.A. (Spain, BIC `BBVAESMM`)** — the likely contracting entity.
- Classification: `NOT_IMPLEMENTED` for deployment; `PARTIALLY_IMPLEMENTED` for onboarding-prep artifacts (subsidiary packs only).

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
- Implication: BBVA onboarding needs (a) a decision on contracting entity (BBVA S.A. vs subsidiary), (b) namespace + edge RG creation, (c) credential request mapped to API_Market corporate APIs and/or PSD2 XS2A depending on use case.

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
| G2 | Japan banks have agent-nodes only — no edge chart, no dedicated egress | Extend `korenet-edge` rollout (per RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001 pattern) to `bank-bojpjpjt`, `bank-botkjpjt`, `bank-mhcbjpjt`, `bank-smbcjpjt` if/when bank engagement is authorized |
| G3 | 6/21 SA banks still on shared egress (PIP quota exhausted) | File southafricanorth `IPv4StandardSkuPublicIpAddresses` quota increase, or reclaim ~9 idle non-bank PIPs; then create PIPs for sarb/sasfin/standardchartered/stanlib/ubank/zerobank — RGs+RBAC already in place |
| G4 | Wildcard DNS masks real readiness | Publish only per-bank records backed by attached PIPs, or document the wildcard explicitly in bank packs |
| G5 | BoJ/SARB semantics | Treat central banks as intelligence/data relationships, not payment corridors; exclude from settlement-rail matrices |
| G6 | Duplicate `fnb-agent-node` in SA `korenet` ns | Reconcile or document as intentional shadow |
| G7 | Doc-pack coverage | `bank_edge_docs_all/` covers ZA banks well but Japan(JP) lacks BOJ/MUFG/Mizuho/SMBC packs and Spain(ES) lacks BBVA S.A. — regenerate packs for actual namespace roster |

---

*Prepared for internal onboarding planning. Contains no secret values. Live state verified 2026-11-30; cluster state drifts — re-verify before quoting to any bank.*
