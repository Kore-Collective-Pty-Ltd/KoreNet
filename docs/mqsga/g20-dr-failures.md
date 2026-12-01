# G20 — `mcp-dr-intelligence`: 29 Failing Resources — Investigation & Live-State Correlation

> Closes the dedicated look requested by `MQSGA-DISCOVERY-REPORT.md` §6.5 (gap G20, High).
> Read-only investigation. No mutations performed.
>
> - **Report source:** `mcp-dr-intelligence` → `dr_getReport`
> - **correlationId:** `af1bc717-b39d-449f-a0f1-8c83b84fd8c5`
> - **generatedAt:** `2026-10-29T17:32:39Z` — 86 tracked resources, 29 FAILING
> - **Cluster correlated:** `akskoreneet` (context `akskoreneet`, kubectl authenticated)
> - **Cluster snapshot:** ~2,150 deployments; only 2 non-Running pods (`korenet-credit-settlement` cronjob pair, CrashLoopBackOff — unrelated to any listed resource)

## Key finding up front

**All 29 failures share the same signature: `backupAgeHours = 498137.5443` ≈ 56.85 years.**
Back-computing from `generatedAt` yields `lastBackupAt ≈ 1969-12-31 23:59:59 UTC` — **Unix epoch**.
Every failing resource therefore has *no backup timestamp in the upstream inventory feed*
("never recorded"), not an actually-old backup. That drives `stale_backup` + `rpo_breach`
on all 29 (implied RPO ≈ 29.9M minutes) and is a **feed/monitoring artifact**.

The **other** gap dimensions are independent inventory facts and remain real posture gaps:
`hasReplica=false` on 28/29, `hasDrill=false` on 29/29, `retentionDays` 0 or 7 vs required 7/30/35.

None of the 29 resources is itself a Kubernetes workload — they are Azure PaaS/infra
(ACR, Service Bus, Azure SQL DBs, one Recovery Services vault file-share item). Live
correlation is therefore via in-cluster consumers/dependents.

## Failing resources — detail table

| # | Resource | Type | Tier | Stated failure (gaps) | Failing since | Live cluster status (akskoreneet) | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | `acr/korenetsacr` | Container Registry | t1 | stale_backup(C), rpo_breach(C), no_replica(C), no_drill(H), rto_gap(H), retention_short(H) 0/35d | never recorded (epoch) | **Healthy & in active use** — `korenetsacr.azurecr.io` serves ~2,954 pod image refs; recently-pulled images running | **REAL_FAILURE** (posture: no geo-replication despite 60-min RTO) — freshness dims are MONITORING-GAP |
| 2 | `acr/KoreHubContainerRegistry` | Container Registry | t2 | same gaps (sev H/M); ret 0/30d | never recorded (epoch) | **Not found in cluster** — no pod image refs from this registry on akskoreneet (likely other env) | **MONITORING-GAP** — ACR has no "backup" control; unverifiable via cluster; no replica is real posture gap |
| 3 | `acr/acrkorenetbffkoudglinj2` | Container Registry | t1 | same as #1 | never recorded (epoch) | **Not found in cluster** — no image refs | **MONITORING-GAP** (as #2; env-suffixed registry) |
| 4 | `acr/acrkorenetcjyr25pvnbxgm` | Container Registry | t1 | same as #1 | never recorded (epoch) | **Not found in cluster** — no image refs | **MONITORING-GAP** (as #2) |
| 5 | `servicebus/korenet` | Service Bus ns | t1 | stale_backup(C), rpo_breach(C), no_replica(C), no_drill(H), rto_gap(H), retention_short(H) 0/35d | never recorded (epoch) | **Consumers healthy** — `sb-archiver-edge` 1/1, `sb-archiver-sentinel` 3/3 (korenet ns) | **REAL_FAILURE** (posture: no geo-DR for 60-min RTO); backup dims = MONITORING-GAP (SB has no backup concept) |
| 6 | `servicebus/korenet-bond-servicebus` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** — `bonds` 1/1, `green-bonds`, `acquisition-bond`, `korenet-akskoreneet-bonds` all ready | **REAL_FAILURE** (posture); backup dims MONITORING-GAP |
| 7 | `servicebus/korenet-bus` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** (fleet-wide SB usage) | **REAL_FAILURE** (posture); backup dims MONITORING-GAP |
| 8 | `servicebus/korenet-prod-sbus` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** | **REAL_FAILURE** (posture); backup dims MONITORING-GAP |
| 9 | `servicebus/korenet-servicebus` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** | **REAL_FAILURE** (posture); backup dims MONITORING-GAP — **duplicate coverage:** overlaps #5/#7/#8 (four prod-sounding SB namespaces for one estate) |
| 10 | `servicebus/sb-jpm-module-prod` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** — `jpm` 3/3, `jpm-primeval-source` 4/4, `kore-jpm-*` all ready (default + korenet ns) | **REAL_FAILURE** (posture); backup dims MONITORING-GAP |
| 11 | `servicebus/sb-korenet-bffkoudglinj2` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Not found in cluster** — suffix matches env registry `acrkorenetbffkoudglinj2`; no matching workload | **MONITORING-GAP** — posture gap real but consumer unverifiable in this cluster |
| 12 | `servicebus/sb-korenet-cjyr25pvnbxgm` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Not found in cluster** — env-suffixed, as #11 | **MONITORING-GAP** (as #11) |
| 13 | `servicebus/sb-korenet-mcp` | Service Bus ns | t1 | same as #5 | never recorded (epoch) | **Consumers healthy** — all `mcp-*-intelligence` deployments 1/1 incl. `mcp-dr-intelligence` itself | **REAL_FAILURE** (posture); backup dims MONITORING-GAP |
| 14 | `servicebus/sb-korenet-staging` | Service Bus ns | t3 | stale_backup(H), rpo_breach(H), no_drill(M), rto_gap(M), retention_short(M) 0/7d, no_replica(L) | never recorded (epoch) | **Not found in cluster** — staging-tier namespace; `benjii-prime-staging` ns healthy but unrelated | **MONITORING-GAP** — tier3/staging, weakest severity set |
| 15 | `sql-korenet-dr-eus2/KoreData` | Azure SQL DB | t1 | stale_backup(C), rpo_breach(C), no_replica(C), no_drill(H), rto_gap(H), retention_short(H) 7/35d | never recorded (epoch) | **Consumers healthy** — core workloads running; DB reachable or dependents would crash | **REAL_FAILURE** — retention 7<35d, no replica, no drill are real config facts; freshness dims MONITORING-GAP (SQL auto-backups exist, feed can't see them) |
| 16 | `sql-korenet-dr-eus2/KoreNet` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** | **REAL_FAILURE** (as #15) |
| 17 | `sql-korenet-dr-eus2/KoreNetLedgerDb` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `koreledger`, `korenet-ledger`, `ledger-core`, `ledger-truth` all ready | **REAL_FAILURE** (as #15) |
| 18 | `sql-korenet-dr-eus2/KoreNetProd` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** | **REAL_FAILURE** (as #15) — possible duplicate of #16 coverage |
| 19 | `sql-korenet-dr-eus2/SentinelDb` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `sentinel`, `korenet-sentinel*`, `sentinel-ledger-finality` all ready | **REAL_FAILURE** (as #15) |
| 20 | `sql-korenet-dr-eus2/edge_ledger_absa` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `edge-absa-southafricanorth` 2/2, `absa-agent-node`, `absa-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 21 | `sql-korenet-dr-eus2/edge_ledger_bidvest` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `edge-bidvest-southafricanorth` 2/2, `bidvest-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 22 | `sql-korenet-dr-eus2/edge_ledger_capitec` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `edge-capitec-southafricanorth` 2/2, `capitec-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 23 | `sql-korenet-dr-eus2/edge_ledger_cbe_eswatini` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Not found in cluster** — no `cbe`/`eswatini` workload on akskoreneet | **REAL_FAILURE** (posture) — consumer verification N/A; possibly served by regional edge cluster |
| 24 | `sql-korenet-dr-eus2/edge_ledger_fnb` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `fnb-edge` 2/2, `fnb-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 25 | `sql-korenet-dr-eus2/edge_ledger_investec` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `investec-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 26 | `sql-korenet-dr-eus2/edge_ledger_nedbank` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `edge-nedbank-southafricanorth` 2/2, `nedbank-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 27 | `sql-korenet-dr-eus2/edge_ledger_sbs_eswatini` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Partial match** — `sbsa-ledger-sync-worker` 1/1 (name adjacent; Eswatini-specific workload not confirmed) | **REAL_FAILURE** (posture); consumer match tentative |
| 28 | `sql-korenet-dr-eus2/edge_ledger_standard_bank` | Azure SQL DB | t1 | same as #15 | never recorded (epoch) | **Consumers healthy** — `edge-standardbank-southafricanorth` 2/2, `standardbank-ledger-sync-worker` 1/1 | **REAL_FAILURE** (as #15) |
| 29 | `vault-mbf01uw7/AzureFileShare;EAFCF7A8…5B2` | Recovery Services vault protected item (Azure Files) | t2 | stale_backup(H), rpo_breach(H), no_drill(M), retention_short(M) 0/30d — **hasReplica=true** (only resource with one) | never recorded (epoch) | **Indirectly healthy** — ~10 `azurefile-csi`/`azurefile-csi-premium` PVCs Bound; specific share unverifiable by ID via kubectl | **REAL_FAILURE** — a vault *backup item* reporting zero recorded backups + 0-day retention is a genuine gap; verify vault policy via Azure (not visible via cluster) |

Gap-severity legend: C=CRITICAL, H=HIGH, M=MEDIUM, L=LOW.

## Verdict summary

| Verdict | Count | Resources |
|---|---|---|
| REAL_FAILURE (genuine DR-posture gap; availability fine) | 21 | #1, #5–#10, #13, #15–#22, #24–#29 |
| MONITORING-GAP (feed/model artifact; no cluster evidence) | 8 | #2–#4, #11–#12, #14, plus the `stale_backup`/`rpo_breach` dimensions on **all 29** |
| STALE (finding contradicted by live state) | 0 | — |

## Interpretation

1. **No availability incident.** Every failing resource that has in-cluster dependents is
   live and serving: `korenetsacr` actively pulls images; all `edge_ledger_*` consumers
   (edge gateways + ledger-sync workers) are ready; SB consumers (`sb-archiver-*`, jpm,
   bonds, mcp-*) are healthy. The "FAILING" status is about **DR/backup posture**, not health.

2. **Universal epoch artifact.** Identical `backupAgeHours` on all 29 proves the upstream
   inventory snapshot supplies `lastBackupAt = epoch` (unset). Freshness/RPO scores of
   0.0000 are therefore artifacts — a MONITORING-GAP class defect in the feed, matching
   the §6.5 finding that `*-intelligence` upstream snapshots are partially unpopulated (G19).

3. **Real posture gaps that survive correlation:**
   - **No geo-replica** on 28/29 (all except the vault item) — acute for the 26 tier-1
     resources with a 60-minute RTO target.
   - **Zero recorded restore drills** across the entire failing set.
   - **Retention below policy**: SQL DBs at 7d vs 35d required (consistent with default
     short-term retention — LTR never configured); ACR/SB/vault at 0d.
   - **Duplicate coverage:** `servicebus/korenet`, `korenet-bus`, `korenet-servicebus`,
     `korenet-prod-sbus` (#5,#7,#8,#9) are four namespaces with prod-sounding names for
     one estate — likely redundant tracking entries; same question for `KoreNet` vs
     `KoreNetProd` DBs (#16/#18).

4. **Duplication noted:** this gap class is already captured at capability level —
   `omega-coverage-matrix.md` row 15 (OMEGAETERNITY, Continuity/DR/archival, **PARTIAL**:
   "no backup/restore automation, no DR drill evidence") — and as gap G20 in
   `MQSGA-DISCOVERY-REPORT.md`. The resource-level detail here is the new evidence.

## Recommended next actions (propose-only, owner decision)

- Fix upstream inventory feed so `lastBackupAt` is populated (or excluded) — currently
  every resource fails freshness regardless of real backup state.
- Verify `vault-mbf01uw7` file-share backup item actually has a working backup policy
  (retention 0d + epoch backup is the most suspicious single finding).
- Confirm geo-replication posture for the 26 tier-1/60-min-RTO resources, or formally
  accept the gap.
- Adjudicate the four duplicate-looking prod Service Bus namespaces (and `KoreNet` vs
  `KoreNetProd`) — same adjudication class as G8.
- Schedule at least one restore drill — `hasDrill=false` on all 29.
