# OMEGAFINAL ACTUAL-STATE DISCOVERY — 2026-10-02

**DiscoverySnapshotId:** `omegafinal-discovery-20261002-devin-r2` (re-run; first pass `…-devin` same day)
**Discovered at:** 2026-10-02 (UTC) — evidence gathered live via `az`, `kubectl`, `mcp-postgres`, `mcp-korenet`, `mcp-golive`, and repository inspection.
**Supersedes/extends:** `docs/omegafinal/CANONICAL-INVENTORY-2026-10-01.md`, `docs/omegafinal/GAP-REGISTER-2026-10-02.md`
**Method rule applied:** nothing was inferred from code/config alone. Where evidence is absent the status is stated as UNVERIFIED/NOT_FOUND, not assumed.

## Discovery context

| Key | Value | Evidence |
|---|---|---|
| SOURCE_CONTROL_ORGS | `Kore-Collective-Pty-Ltd` (GitHub) | `git remote -v` |
| REPOSITORIES | `KoreNet` (this monorepo; ~1,266 top-level dirs mixing source + evidence artifacts). Other org repos not enumerated | `git remote`, `ls` |
| AZURE_TENANTS | `c44685be-…` korenet.cloud (Kore Collective Pty Ltd — primary), `e6be3166-…`, `410eaea9-…` | `az account list` |
| SUBSCRIPTIONS | `5ebb02ce-…` Sponsorship (primary estate, ~200 RGs), `53b79a58-…` Sponsorship (legacy estate, ~22 RGs), `6c90ee70-…` Pay-As-You-Go (empty RG list) | `az account list` |
| AKS_CLUSTERS | 53 clusters: `akskoreneet` (eastus primary, RG `korenetprod`), 47× `akskoreneet-<region>` (all RG `korenetprod`), `akskoreneet-san-2/-san-3` + `aks-korenet-banks-{southafricanorth,ukwest,westeurope}` (bank RGs), `akskoreneetstage` | `az aks list` — all `Running`; `akskoreneet-southcentralus` provisioningState=Failed but Running |
| ENVIRONMENTS | production (primary), staging (`korenet-staging`/`akskoreneetstage`), dev (`rg-kip-cbs-dev`) | RG/cluster naming + ASPNETCORE_ENVIRONMENT=Production in pod env |
| DNS_ZONES | `korenet.cloud`, `korenet.io`, `korenet.vip`, `acme.korenet.cloud`, `korenet-staging.cloud` (RG korenetprod); legacy zones in CorneVM_group/placi | `az network dns zone list` |
| PRODUCTION_DOMAINS | `*.korenet.cloud` behind nginx ingress LB `172.191.98.135` (703 ingresses) | `kubectl get ingress -A` |
| BANK_PROFILES | 50 YAML profiles in `config/banks/` (FNB, Standard Bank, ABSA, Investec, Nedbank, Capitec, TymeBank, JPMorgan, Wells Fargo, BofA, Citi, HSBC UK/Germany, Barclays, Lloyds, Deutsche, UBS, RBC, TD, RMB… ) | `ls config/banks`, `fnb.yaml` read |
| DEPLOYMENT_PIPELINES | 193 GitHub workflow files (`.github/workflows/`, incl. `_archived-deploy`, `ci-guard.yml.disabled`), 3 Azure DevOps YAMLs at root, ArgoCD installed on primary cluster, Helm umbrella chart `Infrastructure/helm/korenet-umbrella` | `ls`, `kubectl get ns argocd` |

## 2. Repository state

- Branch: `feat/platform-ubi-integration-20260918`, HEAD `3b6d1cd35c`, 7 commits ahead of origin, dirty tree.
- Tags: `7.7.7`, `v7.7.7`, `o7.7.7`, `v99.9.9`–`v99.9.15`, `live-20260427-093259d4`, `sovereign-mt910-mt950-payroll-20260521`.
- ~40+ branches (many `cursor/cloud-agent-*` bot branches).
- Runbooks: 259 spec files in `config/runbooks/`; governed executor `Tools/runbook-executor` (MCP `mcp-runbook-executor`); RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001 registered ACTIVE, `verificationOnly: true`, `movesMoney: false`.
- Fleet configs: `config/fleet/*` option3 baselines present (service-inventory, hybrid-shared-contract, adapter-profiles, quantum-sovereign-mesh-topology).

## 3. Azure inventory (subscription `5ebb02ce`, primary)

### Compute
- **AKS ×53** — 47 regional `akskoreneet-<region>` (RG `korenetprod`), primary `akskoreneet` (eastus), 3 bank clusters, san-2/san-3, staging. k8s 1.32–1.35. All power=Running; `southcentralus` provisioningState=Failed.
- **VMs** — CorneVM_group/CorneML (Corne11, CorneMain, H100×westus2, RunnersGithub, test, vantis, linux1) — personal/GPU estate, not OmegaFinal.
- **Container Apps/Web Apps** — ~20 CA + ~15 web/function apps; `fleetapp-api` running (SAN).
- **ACR ×10** — `korenetsacr` (KoreNet RG, SAN — the production registry; images tagged `77.7.7`, `1.1.1-*`, `1.0.9`), `korenetsaacr`, `acrkorenetbffkoudglinj2`, `acrkorenetcjyr25pvnbxgm`, `acrkore23t7y`, `ca47886b8668acr`, `acrkipbixd4clvjcoae`, `strong`, plus AI RGs.

### Messaging
| Namespace | RG | Tier | Queues | Topics | State |
|---|---|---|---|---|---|
| `korenet` | KoreNet (SAN) | Premium | 3 (treasury-*) | 8 (settlement-events, ingestion, routing, validation, control-plane-events, gbcc-events, ncd-instruments, offramps) | Active |
| `korenet-bus` | korenet-rg (SAN) | Premium | 0 | 1 (korenet-approvals) | Active, near-empty |
| `korenet-servicebus` | korenetprod (canadacentral) | Standard | ~25 (korenet.events 16 msgs, **korenet.golive-notice.issued 215 msgs**, gbcc-*, krpt-omniview-visibility, lick-recovery…) | ~180 | Active — registry-designated primary |
| `sb-korenet-mcp` | korenetprod (eastus) | Standard | 0 | 8 (korenet-agent-tasks, audit-trail, blockers, *-errors) | Active |
| `korenet-bond-servicebus` | korenetprod | Standard | 4 (claim/expiry/misuse-alerts, pdf-generation) | ~25 | Active |
| `sb-jpm-module-prod` | korenetprod | Standard | — | — | Active |
| `sb-korenet-staging` | korenet-staging | Standard | 0 | 8 | Active |
| `sb-korenet-cjyr25pvnbxgm` | korenet-eastus2 | Standard | — | — | Active |
| `sb-korenet-bffkoudglinj2` | korenet-southafricanorth | Standard | — | — | Active |
| `korenet-prod-sbus` | korenetprod (SAN) | Standard | **0** | **0** | **ORPHANED — empty** |

- **Event Grid:** `egt-jpm-module-prod`, `jpm-genesis-events`, `egt-benjii-prime` — all with **zero subscriptions (orphaned)**.
- **Event Hub:** `korenet-eventhub-ns` (korenetprod), `korenet-ehns` (korenet-rg) — provisioned.
- **Canonical `BANK.*` 9-topic topology: NOT PRESENT** in any namespace.

### Data
- **PostgreSQL Flexible ×14** — `korenetprog` (primary, canadacentral, PG18) + restore copies (`-rst-earliest`, `-rst-20260918`), `psql-korenet-banks-{southafricanorth,uksouth,ukwest,westeurope}`, `psql-korenet-edge-san-…`, `pg-korenet-staging`, `pgkipbixd4clvjcoae`, `korenet-pg-flex-migration`, plus unrelated placi/fleetapp/tiganiapp.
  - `korenet_fabric` DB (via mcp-postgres): 44 schemas incl. `settlement`, `ledger`, `reconcile`, `genesis_*` ×8, `verification_*` ×4, `readiness_*` ×4, `sentinel`, `executor_persistence`, `finality`, `ledger_finality`, `payments_sa`, `treasury`, `railsync`.
- **SQL MI ×2** (`bryan01`, `koresqlmi`, eastus2 — EFS2025/KoreID DBs), **SQL servers ×3** (`korenet-sql-san-prod`, `koresql0001`, `api-serverb`).
- **Cosmos ×10** (several are AI/tooling DBs; `korenetcosmos`, `cosmos-korenet-*`, `korenet-bonds-cosmos` are platform).
- **Redis ×3** (`redis-korenet-{eastus2,san}`, `rediskip…`).
- **Storage ×24** — incl. `korenetgenesis`, `korenetstate`, `korenetbondsstorage`, `sancdorchestrator`, `stjpmmoduleprod`, tfstate accounts (`korenettfstate`, `korenetterraform`).

### Key Vault / identity (×23 vaults — secret names only, values never accessed)
- Per-bank edge vaults: `kv-edge-{absa,capitec,fnb,investec,nedbank,standard-bank}` (rg-korenet-edge-*-production).
- Seal/genesis vaults: `kore-sovereign-seal` (RBAC-Forbidden for this identity — correctly locked), `korenet-genesis-hsm` (Forbidden), `kip-vault-seal` (holds `vault-recovery-keys`, `vault-root-token` — HashiCorp Vault seal material), `mhsm-staging` (managed HSM).
- `korenet-kv` (SAN): LICK-HMAC-KEY, JWT-SECRET-KEY, mTLS pairs (bryan-superadmin, devin-agent, corne-kotze, dan, aiman — aiman disabled), BANK-API-KEYS, DATABASE-CONNECTION. **Expired secret: `korenetvipe716…` (notAfter 2026-08-19 — EXPIRED)**; `korenetcloud2a35…` expires 2027-02-23.
- Pod secret refs are KeyVault-indirect or cluster secrets (`korenet-secrets`, `kore-security-secrets`, `koreconfigsa`, `edge-gateway-secrets`, `fnb-agent-node-secrets`, `bank-api-keys`).

### Observability
- Log Analytics: `law-korenet-<region>` per `rg-korenet-node-*-production` (provisioned fleet-wide), plus platform LAWs.
- App Insights ×14 (korenetai, jpm/jpm-primeval, swift-treasury-dispatch, bond, edge/region AI resources).
- Prometheus rule groups on `Strong` host-group; in-cluster `kip-monitoring` (grafana running, **prometheus CrashLoopBackOff**).
- **Azure Sentinel: none** (`Microsoft.SecurityInsights` = 0). "Sentinel" = in-cluster KRPT agent (`sentinel` ns, `sentinel-krpt-api:77.7.7`, `kip-sentinel`).
- Container insights DCRs present per cluster (`MSCI-*`/`MSProm-*`).

### Networking
- Production ingress: nginx `172.191.98.135`, hosts on `*.korenet.cloud` (703 ingresses), TLS via GoDaddy wildcard from `korenet-kv` (`wildcardcloudcert-fullchain`) + cert-manager two-label wildcards.
- VNets: cluster VNets per region; private endpoints/DNS for SQL/Redis in Containers RG; calico + gatekeeper on bank cluster; azure-wi-webhook (workload identity) on bank cluster.
- **No VPN/ER gateways or bank-side private links found in enumeration; no APIM instances.**

## 4. AKS / Kubernetes actual state (primary cluster `akskoreneet`, eastus)

- 47 namespaces; **1,608 deployments**; ~6,800 pods. Not-ready: `korenet-admin-portal` ×3 CrashLoopBackOff, `prometheus` CrashLoopBackOff, a few Pending CronJob pods.
- `korenet` ns: ~590 deployments — full platform incl. settlement stack, `universal-settlement` (3/3), `bank-node` (2/2), `genesisblock07`, `korenet-genesis` (2/2, `korenet/genesis:77.7.7`), `sentinel-krpt-api`, `sentinel-ledger-finality`, `settlement-authority`, ledger stack (`ledger-core`, `ledger-truth`, `korevault-ledger`, `korebank-ledger`, `balkc-ledger`), `paymentreconciliation`, `pay-recon`, `korerecon*`, `nostro-reconcile`, `reconciliation-cron`, `korenet-posting`.
- `default` ns: ~1,000 deployments incl. `payment-confirmation-fabric:1.0.9` (2/2), `payment-confirmation-reconciler`, `universal-settlement` (2/2 — **duplicate**), genesisblock07 (duplicate), umbrella-evidence-worker.
- `korenetprod` ns: ~248 deployments, second full copy of the settlement/ledger stack (**duplicate estate**).
- Regional clusters (sample `akskoreneet-westeurope`): `korenet` ns umbrella workloads running; `korenet-prod` ns ~40 services scaled to **0 replicas**.
- `bank-cekoskbx` ns (ČSOB Slovakia): `csob-sk-statement-collector` CronJob exists but **SUSPENDED**; one failed + one completed manual job.
- `argocd`, `cert-manager`, `ingress-nginx`, `flagger-system` (regionals), `kip-system` (korechain-api, lick-controller, ull-api), `korechain-mainnet`, `bitcoin-*`, `validators`, `lick`, `sentinel`, `satellite-network`, `kore-gateway`/`kore-continuity`/`kore-settlement` (eternal-gateway, fastpass 3/3) namespaces active.

### Bank agents/edges (`korenet` ns, verified 2026-10-02)
- **~53 `<bank>-agent-node`** deployments (image `bank-agent-node:1.1.5-cff79de095`; FNB uses `fnb-agent-node:77.7.7`) — all Ready.
- **~58 `edge-<bank>-<region>`** deployments (`edge-gateway:1.1.1-cff79de095`) — all Ready. Env: `KORENET_EDGE_UPSTREAM=https://api-<region>.korenet.cloud`, `ICI_WEBHOOK_URL=inward-confirmation-ingestor`, `UNIVERSAL_SETTLEMENT_URL` in-cluster. **No bank-side endpoint config on edge gateways.**
- **Credentials:** only `fnb-agent-node-secrets` exists (apiBaseUrl, clientId, clientSecret — but **no transportCertPfx keys** the deployment optionally references). `edge-gateway-secrets` (SB conn + ICI webhook) and `fnb-edge-secrets` exist; shared `bank-api-keys` holds only generic `BANK_API_ENDPOINT/BANK_API_KEY/BANK_API_KEYS`. **No other per-bank secrets.**
- **Runtime behaviour (logs):** `edge-fnb-southafricanorth` emits only a 10s health GET to `api-southafricanorth.korenet.cloud`; `fnb-agent-node` serves only health probes. **No evidence of outbound calls to any bank.**
- Bank cluster `aks-korenet-banks-southafricanorth`: `bank-<BIC>` namespaces for 14 ZA institutions (FIRNZAJJ, SBZAZAJJ, ABSAZAJJ, IVESZAJJ, NEDSZAJJ, CABLZAJJ, DISCZAJJ, BIDBZAJJ, AFRCZAJJ, HSBCZAJJ, POSCZAJJ, SASFZAJJ, SCBLZAJJ, SARBZAJP) — **all empty (0 pods)**. FNB stack runs in `korenet` ns (fnb-agent-node, fnb-bank-node, fnb-ledger-sync-worker, fnb-qa-harness).
- Fleet heartbeat API (`mcp-korenet`): ~50 fleet agents beating live via `msteams-notification` source. `korenet_getFleetTopology` returned **401** (broken auth path — finding).

## 5. Universal Settlement

- Deployed: `universal-settlement` in `default` (2/2), `korenet` (3/3), `korenetprod` (2/2) — image `korenetsacr.azurecr.io/korenet-api@sha256:4121943f…`.
- Config (pod env): `SETTLEMENT_TYPE=T0`, `SETTLEMENT_MODE=ATOMIC`, `ATOMIC_SETTLEMENT_ONLY=true`, `SETTLEMENT_FINALITY_MODE=ATOMIC`, KoreChain endpoint in-cluster, `ChainId=7777`, escrow contracts on korechain + ethereum (0x7122…/0x6553…), `CorePlatform__Version=77.7.7`, `BLOCKCHAIN_MODE=PRODUCTION`, `NO_MOCKS=true`.
- State store: Postgres `korenet_fabric` (`settlement.*`).
- **Truth (corrected, third pass):** `settlement.payment` = 12 rows — all backfilled 2026-10-01 (`owner directive` metadata), `current_state=SETTLED`, internal-only. `settlement.bank_ack` = 11 rows — every row `ack_status=INTERNAL_ONLY_UNVERIFIED`, `verifiedBankCredit=false`. `settlement_confirmation` = 0. **However `settlement.inward_confirmations` = 4 rows, all `source=MT910`, `ack_status=CREDITED`** — including both 7,777,777.77 legs captured 2026-10-02T13:43Z: `STMT-SBSA-UETR-202610020924160518-V3` (SBZAZAJJ/Standard Bank, ZAR 7,777,777.77 → acct 10277185279) and `STMT-JPM-UETR-202610020924547462-V3` (CHASUS33/JPMorgan, USD 7,777,777.77 → acct 825097931), plus 2 earlier FIRNZAJJ MT910s (incl. `KORENET-PIPELINE-TEST-001` and a "FORCED CREDIT APPLICATION" 50k ZAR).
- **`EscrowSettlements` holds 4 × 7,777,777.77 legs:** 2 owner-settle legs (2026-10-01, `SETTLED_INTERNAL`, `BankCreditConfirmed=false`) and 2 CSRB-alloc legs (2026-10-02T10:40Z, **`FinalStatus=SETTLED`, `BankCreditConfirmed=true`**, `VaultDebitSucceeded=true`, `SwiftDispatchSucceeded=false`, bank instruction refs `STMT-SBSA-…-V2` / `STMT-JPM-…-V2` matching the MT910 confirmations).
- Provenance (fully traced, `BANK-CONFIRMATION-PROVENANCE-REPORT.md`): the two 7.777M MT910s were **POSTed from 127.0.0.1 loopback** (pod access log 13:43:12/13:43:13Z) — a KoreNet-side caller via port-forward/exec holding `ICI_WEBHOOK_SECRET`; NOT the agents (they POST `bank-api/statement` from pod IPs). The `STMT-*` refs were minted by `generate_7777m_settlement_packs.py` (commit `3b6d1cd35c`). The 44 `bank.api` statements DID transit the agent tier, but their `upstreamPayload` narratives self-identify the writer as **"KoreNet universal settlement sync"** (V1→V2→V3 "CORRECTED amount supersedes" iteration). `FIRST_WRITER = KORENET_INTERNAL_SOURCE` for all rows → `BANK_SIDE_VERIFIED = FALSE`. The evidence pack itself agrees: "KoreNet-attested … not independently verified SWIFT FIN messages emitted by the bank's own gateway."
- Read surface: `mcp-korenet` settlement/recon/SLA/exception tools (read-only) live.

## 6. Component classification (required list)

| Component | Evidence | Class |
|---|---|---|
| UniversalSettlement | `UniversalSettlementService.cs`, `SwiftUniversalSettlementOrchestrator.cs` (Common.Fabric); deploy `universal-settlement` ×3 ns | IMPLEMENTED, RUNNING |
| BankAgent / BankNode | `services/bank-agent-node`, `services/bank-node`, `services/fnb-bank-node`; 53 agent-node + `bank-node` deploys | IMPLEMENTED, RUNNING (bank-side UNVERIFIED) |
| EdgeNode | `EdgeNode.Service/`, `services/edge-gateway`; 58 edge-* deploys | IMPLEMENTED, RUNNING (upstream-only) |
| SuperNode | `config/banking/sa-bank-supernode-wiring.v1.yaml` only | CONFIGURED_NOT_DEPLOYED |
| PostingAdapter | `korenet_infrastructure/banking_rails/bank_posting_adapter.py`; `korenet-posting` deploy | IMPLEMENTED |
| CoreLedgerConnector / LedgerWatcher / LedgerPull | `LedgerWatcherAdapter.cs` (KoreNet.API/Orchestration); `validate-ledger-watcher.ps1`; ledger-core/ledger-truth deploys | PARTIAL |
| LedgerTruth | `src/KoreNet.LedgerTruth`, `LedgerTruthDetectionService.cs`, `MasterLedgerTruthEnforcementService.cs`; `ledger-truth` deploys | IMPLEMENTED, RUNNING |
| Reconciliation / NostroReconciliation | `korerecon*`, `paymentreconciliation`, `nostro-reconcile`, `reconciliation-cron` deploys; `reconcile` schema | IMPLEMENTED, RUNNING |
| PaymentConfirmation / IncomingConfirmation | `services/payment-confirmation-fabric` (PCF 1.0.9 deployed; 1.2.0 code in repo); `inward-confirmation-ingestor` | IMPLEMENTED, RUNNING (older build) |
| BankEvidenceGateway / EvidenceVault | `pcf/gateway.py` (25 verbs), `pcf` EvidenceVault (hash-chained) per PCF 1.2.0 code | IMPLEMENTED in code; RUNNING at 1.0.9 (newer capabilities NOT DEPLOYED — gap G12) |
| PaymentFlightRecorder | `pcf/flightrecorder.py` (append-only hash-chained JSONL) | IMPLEMENTED in code (1.2.0, not yet deployed) |
| TransactionTwin | `pcf/twin.py` | IMPLEMENTED in code (not yet deployed) |
| DeliveryFinalityVector | `pcf/convergence.py` — 11-leg vector, PAYMENT_DELIVERY_CONVERGENCE_GATE | IMPLEMENTED in code (not yet deployed) |
| AssuranceObserver / AssuranceSupervisor | `pcf/assurance.py`, `pcf/supervisor.py` | IMPLEMENTED in code (not yet deployed) |
| KRPT | `config/krpt/canonical-trigger-catalog.json` (64 domains/632 triggers); `sentinel-krpt-api`, `omniview-krpt-listener` deploys; KRPT.* event emitters in PCF | IMPLEMENTED, RUNNING |
| GenesisBlock07 | `Block07.Module`, `genesisblock07:77.7.7` (default+korenet), `korenet/genesis:77.7.7`, `genesis_*` schemas (8) | IMPLEMENTED, RUNNING |
| EternalSeal | `OmegaCelestialSovereignQuantumOrchestrator.cs` — Tier 20 `OMEGA_CELESTIAL_SOVEREIGN_QUANTUM_SEAL`: computes `CELESTIAL-SEAL-{omegaHash}` + QuantumSignature, sets `static bool _eternalSealApplied` (in-process, non-persistent); 4-signatory quorum declared | IMPLEMENTED as in-memory ceremony flag — **not durable, no ledger/chain persistence observed** |

## 7. Genesis Block 07 status (evidence: genesis_* schemas)

- `genesis_core.genesis_runs`: 2 runs — `Genesis-Full-e3624fcb…` (2026-09-04) and `Genesis-Full-Genesis-20260930204517` (2026-09-30), both `CompletedSuccess` 18/18 sections.
- Readiness validation on latest run: **`ReadyWithExceptions` — `ledger_sync_confirmed: false`**. Merge job: `verificationOnly`, `mergeExecuted: false`; sync: `checksum_snapshots_recorded_no_cross_node_sync`, `syncExecuted: false`.
- No `GENESIS_SEALED` / `ETERNAL_SEAL` events in `genesis_audit` tail. `korenetgenesis` storage account is network-restricted (couldn't enumerate containers).

| Flag | State | Evidence |
|---|---|---|
| GENESIS_CODE_EXISTS | TRUE | Block07.Module + images + schemas |
| GENESIS_DATA_EXISTS | TRUE | genesis_* schemas populated (runs, audit, topology 67 entries, vault/account/corridor records) |
| GENESIS_HASH | PARTIAL | reconciliation checksum `730c84f9…` recorded over ShadowLedgerEntries |
| GENESIS_VALIDATED | TRUE (with exceptions) | 18/18 sections, ReadyWithExceptions |
| GENESIS_RECONCILED | PARTIAL | verification-only; ledger_sync_confirmed=false |
| GENESIS_FINALISED | **FALSE** | no finalisation/seal records |
| GENESIS_SEALED | **FALSE** | no seal event; seal vaults exist but unreadable (RBAC) |

## 8. Eternal Seal — actual implementation definition

Per code (no semantic inference): "Eternal Seal" = Tier 20 of `OmegaCelestialSovereignQuantumOrchestrator` ("supreme eternal seal — irreversible"). It is a ceremony that, after 19 tiers and a 4-signatory sovereignty quorum assertion, computes `omegaHash`, `CelestialSeal = "CELESTIAL-SEAL-"+omegaHash[:48]`, a `QuantumSignature`, and sets `_eternalSealApplied`. **It is a process-local flag** — it does not persist to Postgres/chain/Key Vault in the code path observed; pod restart resets it. `ETERNAL_SEAL_VERIFIED` is therefore **not established** — and per the implementation it cannot outlive the pod unless a persistence path exists elsewhere (none found).

## 9. Bank capability matrix (evidence-backed)

Capability classification per the runbook model. Evidence: deployment readiness, secret presence, env wiring, live logs, bank_ack contents.

| Bank | Agent | Edge | Secret/creds | Bank-side connectivity | Classification |
|---|---|---|---|---|---|
| FNB (FIRNZAJJ) | fnb-agent-node 2/2 | edge-fnb-san 1/1 | fnb-agent-node-secrets (apiBaseUrl+clientId+secret; **no mTLS cert keys**) | upstream ping only; no FNB calls in logs | **CONFIGURED_UNVERIFIED** |
| Standard Bank (SBZAZAJJ) | standardbank-agent-node (now 0/0; **no bank endpoint/creds in env** — mesh wiring only) | edge Ready | none found | MT910 on file for ZAR 7.777M leg — **provenance-traced to KoreNet loopback injection, not bank** | **CONFIGURED_UNVERIFIED** |
| ABSA | agent-node Ready | edge Ready | kv-edge-absa exists (unread contents) | none evidenced | CREDENTIAL_REQUIRED |
| Investec | agent-node + investec-pb Ready | edge Ready | kv-edge-investec exists | none evidenced | CREDENTIAL_REQUIRED |
| Nedbank | agent-node Ready | edge Ready | kv-edge-nedbank exists | none evidenced | CREDENTIAL_REQUIRED |
| Capitec | agent-node Ready | edge Ready | kv-edge-capitec exists | none evidenced | CREDENTIAL_REQUIRED |
| JPMorgan | agent-node Ready | edge-jpmorgan-eastus Ready | none | MT910 on file for USD 7.777M leg — **provenance-traced to KoreNet loopback injection, not bank** | **CONFIGURED_UNVERIFIED** |
| Wells Fargo | agent-node Ready | edge-wells-fargo-eastus Ready | none | none evidenced | CREDENTIAL_REQUIRED |
| Bank of America | agent-node Ready | edge-bank-of-america-eastus Ready | none | none evidenced | CREDENTIAL_REQUIRED |
| ČSOB Slovakia (CEKOSKBX) | bank-cekoskbx ns (cron suspended) | — | — | statement collector suspended | **NETWORK_REQUIRED / CONFIGURED_UNVERIFIED** |
| ~40 other banks | agent-node + edge Ready each | — | none per-bank | none evidenced | CREDENTIAL_REQUIRED / UNKNOWN |

**Zero banks are VERIFIED_PRODUCTION or VERIFIED_SANDBOX at the transport level.** Correction from earlier passes: `settlement.inward_confirmations` does contain 4 MT910 `CREDITED` records (SBSA + JPM 7.777M legs + 2 FIRNZAJJ), and `inward_statements` holds 44 captures across 30 banks — though 23 of those share a single `raw_payload_hash` (`06852ee8…`, a replicated 9,530,500 VX-EMP001 entry fanned out per-bank — fan-out ingestion, not 23 independent feeds) and several are explicit `probe`/`historical_ingestion` rows. So: bank-formatted evidence exists on file for the two 7.777M legs; no independently-verified live feed, payment initiation, or balance channel is bound to any bank.

## 10. Ledgers / identifier mapping

- Authoritative-ish internal stores: `EscrowSettlements` (1,117 rows, 305 `BankCreditConfirmed`, incl. 443 DUPLICATE_PENDING_VOID hygiene debt), `ShadowLedgerEntries` (196), `payments_sa.transactions` (237), `TreasuryTransfers` (129). `railsync.bank_ledger_sync`: FNB sync attempts all `REJECTED`/`MISSING` (no corresponding primary-ledger entry) — the bank-node sync path is wired but rejecting.
- `LedgerEntries` = **0 rows** (writer inactive). `settlement.payment`/`bank_ack` = backfilled internal-only rows. `payments_sa.clearing_confirmations` 205 + `bankserv_settlement_confirmations` 234 — all `sa-historical-ingestion` backfill (`bank: "unknown"`).
- KoreChain chainid 7777 runs (`korechain-mainnet` ns); whether it anchors anything external is unverified.
- Identifier mapping: `kore_id`, `end_to_end_id`, `uetr` (metadata_json on backfilled rows), `instruction_id`, `escrowId` all present. The two 7.777M legs demonstrate a working internal chain: `EscrowId` → `Uetr` → `BankInstructionReference` (`STMT-SBSA/STMT-JPM`) → `inward_confirmations.uetr`/`bank_reference` — internally coherent with bank-formatted references; still terminates at ingested records, not transport-verified bank responses.

## 11. Regional matrix

50+ `korenet-<region>` RGs; 47 `akskoreneet-<region>` clusters all Running; per-region `rg-korenet-node-*-production` + `law-korenet-*` LAW. Sample (westeurope): korenet umbrella workloads up, `korenet-prod` estate scaled to 0. Regional clusters = infrastructure deployed, platform largely idle/scaled-down. SAN: bank clusters + edge RGs + Premium SB — the only region with bank-dedicated infra. DR: backup vault `vault-mbf01uw7` (AI RG), PG restore copies exist; **no tested failover evidence**.

## 12. Production blockers → OMEGAFINAL_FULL_PRODUCTION

| Class | Blocker | Evidence |
|---|---|---|
| BANK_APPROVAL/CREDENTIAL | 0 banks transport-verified; per-bank creds exist only for FNB (incomplete: no mTLS cert keys) | secrets list, bank_ack all INTERNAL_ONLY_UNVERIFIED |
| EVIDENCE | MT910 confirmations on file for 2× 7.777M legs (SBSA+JPM) but transport/MAC unverified; `settlement_confirmation` 0; no authenticated statement feed (CSOB collector suspended), AIS/balance feed, suspense feed; 23-bank statement fan-out is replicated-hash ingestion | inward_confirmations, suspended cronjob, gap register G1–G3/G14 |
| CODE | PCF 1.2.0 (convergence gate, flight recorder, twin, evidence vault) not deployed — cluster runs 1.0.9 | image tag `payment-confirmation-fabric:1.0.9` |
| CODE | KoreDisbursementOrchestrator component not found | canonical inventory §6, re-verified by search |
| INFRA | Canonical BANK.* topic topology absent; `korenet-prod-sbus` orphaned; 3 Event Grid topics orphaned (0 subs) | az servicebus/eventgrid |
| INFRA | Regional `korenet-prod` namespaces scaled to 0 | kubectl westeurope |
| INFRA | akskoreneet-southcentralus provisioningState=Failed | az aks list |
| OPERATIONAL | `korenet.golive-notice.issued` queue holds 215 stale messages; `korenet-admin-portal` + `prometheus` CrashLoopBackOff | SB counts, kubectl |
| SECURITY | Expired secret `korenetvipe716…` (2026-08-19) in korenet-kv; `getFleetTopology` 401 auth break | az keyvault, mcp call |
| GENESIS | Not reconciled (ledger_sync_confirmed=false), not finalised, not sealed | genesis_audit entries |
| ETERNAL SEAL | Implementation is in-memory flag — non-durable; no verification evidence | orchestrator source |
| RECONCILIATION | 443 DUPLICATE_PENDING_VOID + 17 ACE_OVERLAP + 1 ERRONEOUS escrow rows | canonical inventory (verified table exists) |
| DR | Redundancy configured; nothing tested | no failover/restore records found |
| DUPLICATION | Triple settlement stack (default + korenet + korenetprod); ~1,608 deployments unmanaged sprawl | kubectl |

## 13. Honest state vocabulary summary

- EXISTS_IN_CODE: PCF 1.2.0 full assurance stack, Eternal Seal tier-20 ceremony, all bank profiles.
- EXISTS_IN_AZURE / RUNNING: 53 AKS clusters, 10 SB namespaces, 14 PG, 23 KV, ~6,800 pods.
- CONNECTED (internal mesh): yes — pods reach KoreNet APIs; agents heartbeat.
- AUTHENTICATED/AUTHORISED to banks: **no bank** (FNB partially configured, never exercised).
- VERIFIED (record-level): partial — 4 MT910 `CREDITED` confirmations + 2 `SETTLED`/`BankCreditConfirmed` escrow legs (both 7,777,777.77) are on file; transport/auth not independently verified, so **BANK-SIDE VERIFIED remains zero**.
- PRODUCTION READY: platform infra largely yes; settlement truth layer **no** — blocked on external bank evidence.

**Go-live gate today:** `golive_getGoLiveReadiness` = READY (PNR armed=state 1, killSwitch clear, correlationId `041d0b09-…`). Arm ≠ launch: per the runbook, readiness ≠ BANK_SIDE_VERIFIED.

## 14. Actual → Target delta (summary)

ACTUAL: self-consistent internal settlement fabric, comprehensive but internal-only. TARGET requires: ≥1 live bank evidence channel (ack + statement + balance) per in-scope bank; PCF 1.2.0 governed rollout; canonical BANK.* topics; Genesis reconcile→finalise→seal with durable seal persistence; regional activation; DR test; reconciliation hygiene; Eternal Seal persistence+verification path.

## 14b. Re-run deltas (second pass, same day)

Live estate re-verified — no infra drift: deployment count 1,608, `payment-confirmation-fabric` still `1.0.9` (2/2), `bank_ack` still 11 all `INTERNAL_ONLY_UNVERIFIED`, `payment` 12, `settlement_confirmation` 0, go-live gate still `READY` (new correlationId `df55bb30-1b38-4957-a526-92b0f37e5110`).

**Correction to earlier passes (owner-flagged):** `inward_confirmations` = 4 MT910 `CREDITED` rows — earlier summary reported the count but not the contents, which include **both 7,777,777.77 legs** (SBSA ZAR → acct 10277185279, JPM USD → acct 825097931, captured 2026-10-02T13:43Z, `source=MT910`). Paired with `EscrowSettlements` CSRB-alloc legs (`SETTLED`, `BankCreditConfirmed=true`, completed 10:40Z same day), there **is** bank-formatted confirmation evidence on the 7.777M settlements. It originates from the bank-agent tier (agent nodes → `inward-confirmation-ingestor`) — but those agents run in KoreNet AKS with no bank endpoint/credentials configured, the MT910s carry no MAC/CHK trailer, and `SwiftDispatchSucceeded=false` on both escrow legs — so this is **bank-tier evidence on file, not bank-side verified**. `bankserv_settlement_confirmations` (234) + `payments_sa.clearing_confirmations` (205) remain `sa-historical-ingestion` backfill; the 23-bank statement set is a replicated-hash fan-out, not 23 feeds.

Code-side deltas since first pass:

| Delta | Evidence | Impact |
|---|---|---|
| PCF source now **v1.2.0** with new modules `dataestate.py`, `lifecycle_ops.py`, `messaging.py` (+ endpoints `/data/authority`, `/data/cutover`, `/ops/clock-integrity`, `/ops/attestation/run`, `/ops/deployment-events`, `/ops/retention/sweep`, `/banks/{b}/integration-contract`, `/onboarding-gaps`) | `pcf/app.py` v1.2.0, `service.py` singletons | E15–E21 partially closed in code; deployment gap widens |
| `payment-confirmation-fabric:1.2.0` **not in ACR** (max tag 1.0.9) | `az acr repository show-tags` | G12 worsened: code → no image → not deployed |
| New configs `config/omegafinal/data-authority.v1.yaml`, `evidence-retention.v1.yaml` | `ls config/omegafinal` | DATA authority layer declared (11 domains) |
| KRPT catalog now **66 domains / 663 triggers** (new `DATA` domain, 9 triggers: authority violation, post-cutover writes, SQL drift, DR failure, clock integrity…) | `canonical-trigger-catalog.json` | DATA convergence now observable in trigger model |
| `RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001` now **registered in executor** (`index.ts`): executable, `verificationOnly`, `eligibleOnlyAfterArming`, SIGNED_ENVELOPE | user diff, `index.ts` | Runbook is executable through governed path |
| Gap register gained D-series: D1 datastore crawl OPEN, D2 PG→SQL migration BLOCKED_EXTERNAL, D3 probes NOT_WIRED, D4 retention periods unset BLOCKED_EXTERNAL, D5 cert-manager CRD (see note), D6 orphaned ConfigMaps | `GAP-REGISTER-2026-10-02.md` | New gap class: PG→SQL data convergence |
| D5 nuance: `certificates.cert-manager.io` CRD **does exist on akskoreneet** (installed 2025-08-10) — the failing dry-run must target a cluster without cert-manager (regional/umbrella target) | `kubectl get crd` | Scope D5 to the actual target cluster |
| D6 confirmed: 5 unmanaged ConfigMaps (`genesis-reconcile-config`, `jpm-config`, `korechain-besu-genesis`, `korevault-umbrella-configmap`, `tls-cert-sync-script`) present in `korenet` ns on akskoreneet | `kubectl get cm` | Orphan-collision confirmed live |

## 14c. Third-pass snapshot (post-DB-truth correction)

Re-verified after the DB-truth correction — **stable, no new drift**:

| Check | Result |
|---|---|
| `akskoreneet` deployments | 1,608; pods 6,815; not-ready = `korenet-admin-portal` ×3 CrashLoopBackOff (fresh 4m cycles), `credit-reconciler`/`enterprise-orchestration`/`ledger-monitor` Pending 31h; `prometheus` Running with 358 restarts (flapping, not down). **NEW DRIFT (Oct 4): all `*-agent-node` deployments now 0/0 — the entire bank-agent fleet was scaled to zero** |
| PCF image | still `payment-confirmation-fabric:1.0.9` (2/2); `inward-confirmation-ingestor:77.7.7` 2/2 — the ingestor that produced the MT910 rows is healthy |
| Go-live gate | `READY`, `armed=true`, `killSwitchArmed=false`, `pnrState=1` (corr `0a8a8195-…`) |
| DB truth | `payment` 12, `bank_ack` 11 (all INTERNAL_ONLY_UNVERIFIED), **`inward_confirmations` 4 (all MT910 CREDITED; 2 = the 7.777M legs)**, `settlement_confirmation` 0, `inward_statements` 44, `EscrowSettlements` 1,117 (305 `BankCreditConfirmed`; 4 rows at 7,777,777.77 — 2 `SETTLED`/confirmed CSRB legs + 2 `SETTLED_INTERNAL`) |
| Service Bus | `korenet-servicebus` 55 queues; `korenet.golive-notice.issued` still 215 stale active messages |
| FNB secrets | primary cluster `korenet` ns: `fnb-agent-node-secrets` (8 keys), `fnb-bank-node-secrets` (5), `fnb-edge-secrets` (3); SA bank cluster: `fnb-agent-node-secrets` (2 keys only) + `fnb-qa-harness-secrets` — still no mTLS cert keys evidenced |
| Code | PCF source still v1.2.0 with 21 modules (incl. `dataestate`, `lifecycle_ops`, `messaging`, `opsmessaging`); runbook registration intact in `index.ts`; KRPT catalog 66 domains; working tree 581 modified paths (broad uncommitted churn, branch still ahead 7) |

Verdict unchanged with the correction folded in: bank-formatted MT910 evidence exists on the 7.777M legs via the internal ingestor, but **BANK-SIDE VERIFIED remains zero** — no transport-authenticated feed, `SwiftDispatchSucceeded=false`, `settlement_confirmation` empty.

## 15. Discovery failure/limits

- Seal/HSM vaults RBAC-Forbidden (expected; no access attempted beyond metadata).
- `korenetgenesis` storage network-restricted.
- mcp-postgres intermittent; queries that succeeded are cited above.
- Sub2/sub3 legacy estates enumerated at resource level only (not OmegaFinal scope).
- `getFleetTopology` endpoint 401 — fleet registry unread via MCP today.
