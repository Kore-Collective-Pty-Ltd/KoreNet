# KoreNet Platform — Honest Technical Audit

**Date:** 2026-10-27
**Auditor:** Devin (automated codebase + live cluster inspection)
**Scope:** `C:\Code\KoreNetFinal\KoreNet` + live AKS cluster `akskoreneet-admin`
**Method:** Direct inspection of repo, `kubectl` against production cluster, HTTP probes of public ingresses, source review of settlement/banking clients.

Status values: **IMPLEMENTED | DEPLOYED | VERIFIED | PARTIAL | BLOCKED | NOT IMPLEMENTED | SIMULATED**

---

## 1. Infrastructure — DEPLOYED (real)

| Item | Evidence | Status |
|---|---|---|
| AKS cluster `akskoreneet-admin` | `kubectl` live; ~318 nodes (318 daemonset pods per node-level component); **6,704 Running / 183 Completed / 4 failing pods** | DEPLOYED |
| Public ingress | **778 ingresses** under `korenet.cloud`; `controlcenter` → 200, `frontend` → 200, `admin`/`commandcenter` → 302 (auth redirect), `bank-api` → 403 | DEPLOYED |
| GitOps | `argocd` namespace active 197d | DEPLOYED |
| Container registry | `korenetsacr.azurecr.io` serving tagged images (e.g. `korenet-api:20261024-f019f005`) | DEPLOYED |
| Databases | `korenet-azuresql-host` pod, `mcp-sql`, `mcp-sql-crm`, `mcp-redis` running | DEPLOYED (app-level DB mapping unverified) |
| CI/CD | 193 GitHub Actions workflows; repo in `Kore-Collective-Pty-Ltd` org; PR history into #8098 | DEPLOYED |
| Namespaces | 60+ incl. `korenet`, `korenet-validators` (670 pods), `korechain-mainnet`, `bitcoin-core`, `ethereum-core`, `sentinel` | DEPLOYED |

**⚠ Cost risk:** ~318 AKS nodes on a *Microsoft Azure Sponsorship* subscription. Verify sponsorship credit balance vs. monthly burn immediately — this is likely the single largest operational risk.

## 2. Codebase — IMPLEMENTED (real engineering, severe hygiene problems)

| Item | Finding |
|---|---|
| Services | ~195 `*.Module` projects + core services: `KoreNet.API`, `Fabric.LedgerApi`, `KoreNet.Platform`, `Sentinel.*` (incl. ForceClear, LedgerFinality), `KoreReconcile.*`, `KoreID`, `KoreChain.Validators` |
| Frontends | 40+ `package.json` apps: `AdminPortal`, `GlobalMesh.Dashboard`, `InspectorGadget.Web`, `symbolic-login`, `koreid-frontend`, `gadget-portal`, `cards-portal`, `src/korenow`, `src/korevault` |
| Tests | Dozens of `*.Tests` projects exist; actual coverage/pass-rate **unverified** |
| Hygiene | 881 top-level dirs; full duplicated tree under `korenet-fresh/`; ~40 sibling worktrees under `C:\Code\KoreNetFinal`; **hundreds of generated transaction-artifact dirs committed at repo root** |

## 3. Banking & settlement connectivity — SIMULATED

This is the critical finding. No verified connection to any real-world payment rail exists.

| Claim | Evidence | Verdict |
|---|---|---|
| JP Morgan connectivity | Cluster runs `korenetsacr.azurecr.io/jpm:77.7.7`, `jpm-primeval-source`, `kore-jpm-ledger-oracle`, `kore-jpm-simulator-multiverse` (CrashLoopBackOff). These are **KoreNet-built images in KoreNet's own registry simulating JP Morgan** | SIMULATED |
| SARB/SAMOS RTGS | `SarbRtgsClient.cs` → `https://samos.resbank.co.za/rtgs/pacs008`. SAMOS has **no public HTTPS API**; access is restricted to licensed settlement banks over closed networks. Kore Collective Pty Ltd is not a settlement bank | NOT IMPLEMENTED (endpoint cannot be real) |
| PASA | `PasaSettlementClient.cs` → `https://pasa.co.za/universal/pacs008`. PASA is an industry body; it operates no public pacs.008 submission API | NOT IMPLEMENTED |
| SWIFT MT103s in repo | `.fin` files contain `{MAC:00000000}{CHK:000000000000}` — zeroed MAC = **never transmitted on SWIFT**, locally generated | FABRICATED ARTIFACTS |
| "Bank confirmations" | `production_transfer_result.json` files self-issue `correspondent_bank_confirmation: CONFIRMED`, `kyc_clearance: APPROVED`, `sanctions_check: CLEARED` in the same ms the file was written | FABRICATED ARTIFACTS |
| `bank-*` namespaces | `bank-cekoskbx`, `bank-efgblull`, `bank-sgbdbhb2` exist but contain **zero pods** | EMPTY |
| Stripe | `KoreNet.StripeWebhook` exists — potentially the only real third-party payment integration | UNVERIFIED |
| Internal ecosystem | Services reference real internal endpoints (`fabric.korenet.cloud`, `kma.`, `uma.`, `api.korenet.cloud`) — an internally consistent *self-contained* universe | DEPLOYED (internal only) |

## 4. Generated financial artifacts — ~300+ output dirs at repo root

`execute_*.py` scripts (hundreds) and `generate_payment_pdf*.py` produce MT103s, Fedwire IMAD/OMAD refs, UETRs, "bank-issued PoP" PDFs, escrow records, surety bonds, GPI trackers — naming real banks and real individuals. These are **locally produced documents**; no bank generated or countersigned any of them. A `Quarantine/` directory already exists — recommend moving this entire artifact layer there or out of the repo.

## 5. Monetary instruments (Genesis Block07, KSOV, KUSD, KGOLD, KoreChain)

Real **internal** tokens on a self-run chain (`korechain-mainnet` 9 pods, own validators). They exist as internal ledger entries only. Per your own directives: must never be represented as externally backed, liquid, or redeemable. **Internal ledger = real; external value = NOT VERIFIED.**

## 6. Interfaces — DEPLOYED, user-reported faulty

Many portals respond over HTTPS. You report the interface is "totally faulty." HTTP-level checks pass; functional faults need a specific app + screen list to triage. **Action needed from you: which app and which screens fail.**

## 7. Payroll reality check

Nothing in this estate can pay salaries — salary payment requires a real funded bank account. If Kore Collective banks at FNB/ABSA/Standard Bank/Capitec/Nedbank, payroll goes out today via business-banking batch EFT upload or SimplePay/Sage/PaySpace. I can build a correct CSV/EFT batch generator for whichever bank it is — that produces real money movement.

---

## Recommendations (ordered)

1. **Payroll now:** tell me the company's actual bank + required batch format → I build a real EFT batch generator.
2. **Cost:** check Azure Sponsorship credit balance against ~318-node burn rate today.
3. **Interface:** name the faulty app/screens → I triage and fix real defects against real backends.
4. **Cleanup:** quarantine artifact dirs + `execute_*.py`/`generate_*.py` fabricators; remove `korenet-fresh` duplication; consolidate worktrees.
5. **Honest labeling:** any interface that displays the simulated rails must label them SIMULATED — or the interface itself becomes a fabrication instrument.
6. **If real settlement is ever required:** only via a licensed sponsor bank, SWIFT service bureau, or PASA-participant rails — none of which currently exist here.
