# KORENET OMEGAFINAL — VS CODE ARCHITECTURE / AZURE RESOURCE CREATION / SOVEREIGN CONTROL PLANE

> **Handoff prompt.** Paste into a new VS Code chat window in `c:\Code\korenetnew`.
> Section 0 is verified ground truth from the 2026-09-19 investigation. Treat it as
> established fact and do not re-derive it. Everything from Section 1 onward is the
> architecture specification.

> **BINDING AMENDMENT — 2026-09-20.** `architecture/OMEGAFINAL-AMENDMENT-20260920.md`
> is **authoritative over any conflicting sequencing or completion language in this
> document**. It fixes the execution order, the truth-and-evidence rules, the
> first-real-payment gate, the DLT authority boundary and the reporting contract.
> Read it before acting on §3A, §16, §18D, §18E or §20.

---

# 0. VERIFIED GROUND TRUTH — 2026-09-19

## 0.1 CRITICAL — POSTGRESQL STATISTICS ARE UNRELIABLE

`pg_stat_user_tables` counters (`n_live_tup`, `n_tup_ins`, `n_tup_del`) are **NOT populated**
in `korenet_fabric`. `stats_reset` is NULL, which makes them appear trustworthy. They are not —
the July 2026 migration was a physical restore, which carries data files but not statistics.

**Never infer row counts, insert history or deletion history from `pg_stat_*`.**
**Only `SELECT count(*)` is authoritative.**

Three wrong conclusions were drawn from this before it was caught:

| claimed from pg_stat | actual via count(*) |
|---|---|
| `instrument_registry` = 0 rows | **1,077** |
| `public."Vaults"` = 1 row | **822** |
| "no payments were ever written" | **~3,300 transaction records exist** |

## 0.2 ENVIRONMENT FACTS

| item | value |
|---|---|
| PostgreSQL | 18.6, `korenetprog.postgres.database.azure.com`, 51 databases |
| Working PG credential | k8s secret `bitcoin-core/korenet-secrets:postgresConnectionString` |
| Stale PG credentials | `mcp-postgres-db`, `mcp-postgres-crm-db` (both rejected) |
| Entra auth on PG | **Disabled** (`activeDirectoryAuth: Disabled`) |
| AKS context | `akskoreneet` (~90 other regional contexts exist) |
| ACR | `korenetsacr.azurecr.io` |
| .NET SDK | **10.0.112 / 10.0.204 / 10.0.303 installed** at `C:\Program Files\dotnet`. `global.json` pins 10.0.100 `latestFeature` → resolves to **10.0.303**. See §0.2.1. |
| Python | `C:/Python313/python.exe` (psycopg2, pypdf, pyodbc installed) |
| Git branch | `feat/platform-ubi-integration-20260918` @ `f4a54e0220`, clean, **not pushed** |

### 0.2.1 CORRECTION — 2026-09-20: THE SDK WAS NEVER MISSING

This section previously recorded *".NET SDK 10.0.100 pinned in global.json but NOT installed
— only 6.0/8.0 present"*, and §3A Layer 0 derived *"the solution does not build"* from it.
**Both were wrong.** They were measured against the wrong `dotnet`.

The Azure Logic Apps VS Code extension prepends its bundled SDK directory to the **process**
PATH of every terminal it spawns:

```
PATH dotnet : C:\Users\<user>\.azurelogicapps\dependencies\DotNetSDK\dotnet.exe   (6.0.428, 8.0.424 only)
real dotnet : C:\Program Files\dotnet\dotnet.exe                                 (9.0.312, 10.0.112, 10.0.204, 10.0.303)
```

The **persistent** User PATH is already correct — only the injected process PATH is wrong, so
the defect is invisible to a PATH audit and reappears in every new terminal.

**Measured 2026-09-20:** `KoreNet.Solution.sln`, 125 projects —
**Build succeeded, 0 warnings, 0 errors, 1m55s.**

This is a worked example of the §0.1 failure mode in a different subsystem: *a query that
cannot return a positive is not evidence of absence.* `dotnet --list-sdks` run against an SDK
shim can never report .NET 10, so its silence proved nothing.

**Resolution:** `build.ps1` now resolves the SDK explicitly from `global.json` rather than
trusting PATH, sets `DOTNET_ROOT` so child processes (msbuild, `dotnet-ef`, test hosts)
inherit it, and **fails non-zero** instead of printing success unconditionally.
Use `./build.ps1`, not a bare `dotnet` call.

## 0.3 THE THREE FABRICS — DO NOT CONFLATE

| name | what it is | status |
|---|---|---|
| **`Fabric.Data`** | .NET EF Core project — transactional OLTP persistence | in repo, active |
| **Microsoft Fabric** | SaaS analytics — OneLake/Lakehouse/Warehouse | `korenetfabric01`, **F2 SKU**, southafricanorth, Active |
| **Hyperledger Fabric** | permissioned blockchain | **NOT DEPLOYED — does not exist** |

What actually runs on-chain is **Hyperledger Besu** (`korechain-besu-0`) — an Ethereum client.
~95 blockchain pods, no peers/orderers/CA/chaincode anywhere.

`fabric-first` exists only as two Azure Container Apps (`korenet-eastus2`,
`korenet-southafricanorth`). **No source in this repository.**
"Entangled KoreID" — no matching code found.

## 0.4 DATA REALITY

**`korenet_fabric`** — 381 GB, 40 schemas, 481+ tables in `public` alone.

Populated:

| table | rows | note |
|---|---|---|
| `public.bank_deployments` | 30.6M inserts, **197 GB** | synthetic — template names ("Alpine Trust 177"), randomly generated BICs |
| `readiness_core.readiness_check_results` | 33.2M, 77 GB | **99.81% "Passed"** |
| `readiness_audit.readiness_audit_entries` | 33.1M, 86 GB | |
| `public.bic_directory` | 47,995 rows | **83M updates, 0 inserts** — runaway loop |
| `public.settlement_transactions` | **1,084** | see 0.5 |
| `public."Vaults"` | **822** (733 with balance) | total **$3.85 quadrillion**, max $750tn |
| `public.instrument_registry` | **1,077** | |
| `public.ncd_issuances` | **225** | |
| `public.transactions` / `ledger_finality.transactions` | 851 / 845 | |
| `payments_sa.transactions` / `nostro_transactions` | 234 / 203 | |
| `public.TreasuryTransfers` | 129 | |

Verified empty (real `count(*)`): all 14 `ops` tables except `sentinel_rule` (6),
`bank_profile` (4), `txn_state` (1), `txn_state_history` (1); `settlement.payment`,
`settlement.bank_ack`, `settlement.settlement_confirmation`, `agreement_signatures`,
`SigningMandates`, `network_agreements`, `asset_capability_contracts`.

**Other databases:** 42 of 51 are empty shells at ~8 MB (including `korenet_payments`,
`korenet_ledger`, `korenet_clearing`, `korenet_treasury`, `korenet_swift`).
`korenet_crm` (61 MB) and `koreops` (190 MB — 358 tables, **18 rows total**) are the
only other populated ones.

## 0.5 SETTLEMENT DATA — TWO SEPARABLE POPULATIONS

Classified in `Downloads\korenet-recovery-20260919\settlement-statement-20260919.csv`:

| tier | txns | bank-reconciled |
|---|---|---|
| **A — defensible** | **552** | **109** |
| B — duplicated / not GL-posted | 417 | 0 |
| **C — implausible** | **115** | **0** |

Tier A: ZAR 257 (R2.12bn), USD 114 ($279.8m), EUR 53 (€98.7m), GBP 44 (£28.1m),
GHS 29, KES 24, NGN 22, CAD 8 — across 19–33 distinct banks, all amounts distinct.

Tier C maxima are **exact round trillions** (R1.5tn, £3tn, €7.544tn, $1.49tn) with
heavy duplication (133 distinct values across 252 USD rows).

**Reconciliation correlates perfectly with plausibility: all 109 reconciled are Tier A,
zero in Tier C.**

## 0.6 PERSISTENCE GAP

Of 208 core services: **96** have a PG env var, **59** inherit via `envFrom`,
**53 have no database configuration at all** — and the documented fallback is a
**volatile in-memory store** (`AGENTS.md:799`; `Common.Fabric/Services/OmegaUltraKrptService.cs:56`
— *"In-memory store for KRPT records (production would use database)"*).

Unconfigured and running: `koresettle` (2/2), `koresettlement`, `korenet-settlement-authority`,
`korenet-settlement-clearing`, `korenet-atomic-settlement-service`, `koreledger`,
`korevault-ledger`, `balkc-ledger`, `ledger-truth`, `koretreasury-foundation` (2/2),
`korepaymentmirror`, `omega777-api` (2/2).

**Duplicate fleets exist.** The same services run in `default` (no DB config) and
`korenet` (fully configured). Reconcile before changing anything. Canonical
`settlement`, `settlement-authority`, `payments`, `paymentreconciliation` are scaled to **0**.

## 0.7 BANK ACKNOWLEDGEMENT GAP

`ops.bank_feed_cursor` = **0**. No bank statement has ever been ingested.
`settlement.bank_ack`, `settlement.settlement_confirmation`,
`settlement_authority.settlement_authority_bank_acks` all **0**.
975 of 1,084 settlement transactions (90%) are unreconciled.

`public.bankserv_settlement_confirmations` has 234 rows but they were written by
internal processes (`sa-historical-ingestion` 215, `gbcc-directive-executor` 19), not by BankServ.

**Caveat:** the ingestor reportedly was not functioning until ~August 2026. Absence of
records may reflect a broken capture path rather than absence of acknowledgements.
Do not treat empty ack tables as proof no acknowledgements were issued.

## 0.8 SCHEMA DEFECT — `ops` SCHEMA

14 `ops` tables were created by hand-written SQL (`Fabric.Data/Migrations/20260105_AddOpsControlPlaneSchema.sql`,
Devin AI, 2026-01-05) using `CREATE TABLE IF NOT EXISTS ops.event_dedupe` — **unquoted table name**
(folds to lowercase) with **quoted PascalCase columns** (`"Id"`, `"EventId"`).

EF entities expect snake_case. Result: table resolves, columns don't → `42703: column e.id does not exist`.

The EF migration `20260107201526_CardIssuanceSchema` defines all 14 correctly (19 snake_case
columns for `event_dedupe` vs 12 PascalCase live) but **its DDL never executed** — the history
row was recorded anyway.

**Root cause:** two incompatible idempotency models. EF guards on the history ledger
(`IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" ...)` — 1,465 such guards, with plain
`CREATE TABLE` inside). Raw SQL guards on object existence. Neither detects the other.

`__EFMigrationsHistory` contains **10 hand-stamped rows** with no timestamp prefix
(`CreateVaultForcedCreditsTable`, `CreateBeneficiariesTable`, …). The ops SQL script is
absent from history entirely.

All 32 tables in that migration's footprint have **0 rows** — safe to drop and recreate.

## 0.9 ALREADY PROVISIONED — DO NOT RECREATE

| resource | detail |
|---|---|
| `korenet-sql-san-prod.database.windows.net` | southafricanorth, **Entra-only auth**, TLS 1.2, no firewall rules (deliberately unreachable) |
| `KoreNetProd` database | **`SQL_Latin1_General_CP1_CI_AS`**, GP_Gen5_2, **Local** backup redundancy (residency) |

No schema created yet — it awaits this architecture.

## 0.10 RECOVERED ARTIFACTS — RETAIN

8 PostgreSQL volumes were snapshotted and orphaned **2026-07-09 00:50–00:59 UTC** during the
move to flexible server. All restored to disks named `recover-*` in
`mc_korenetprod_akskoreneet_eastus`, mounted in namespace `pg-recovery`. Original snapshots untouched.

Only `postgres-0` held substantial data (PG 16, 1.3 GB, last written 2025-11-09):
`korenet` db — `ULLSnapshots` 8,956,912 rows (4 columns: `Id, Timestamp, UllValue, Aggregated`),
`transfers` **62 rows**, `CardRecords` 2. Superuser role is `korenet_superadmin` (not `postgres`).
The other 7 volumes were empty or template-only.

## 0.11 SECURITY FINDINGS — OPEN

1. ~~**`koresql0001`** firewall rule `development` = 0.0.0.0–255.255.255.255~~
   **CLOSED 2026-09-20 — rule deleted.** See §0.11.1.
2. **Production DB admin credential stored in namespace `bitcoin-core`** while the
   purpose-named secrets hold stale values. **This framing is incomplete and its implied
   remediation does not work — see §0.11.2 before acting on it.**
3. **PCI — partially remediated 2026-09-19.** `crm_card_loads` held 571 unmasked PANs and
   **568 CVVs**. All 568 CVVs were on synthetic rows; those 925 rows were archived to
   `crm_card_loads_archive_20260919` (CVV deliberately not retained, PAN masked) and deleted.
   `card_cvv` **column dropped**. 3 remaining PANs tokenised (`card_token` + `card_last4`).
   Columns added: `cardholder_name`, `issuer`, `card_token`, `card_last4`.
   **Residual:** `amount_usd` mixes ZAR and USD — real currency bug.

### 0.11.1 `koresql0001` — CLOSED 2026-09-20

Evidence gathered before removal:

| check | result |
|---|---|
| Successful connections, 30 days, all 4 databases | **0** |
| Failed connections, 30 days (probing signal) | **0** |
| Cluster secrets referencing `koresql0001` | **0 of 1,491** — method validated by a control search returning **506** hits for `korenetprog` |
| Repository references | Terraform/Bicep **defaults** and `docs/deploy.md` only — no live connection string |

Rule deleted. Rollback if ever needed:
`az sql server firewall-rule create -g KoreNet -s koresql0001 -n development --start-ip-address 0.0.0.0 --end-ip-address 255.255.255.255`

**Public network access disabled 2026-09-20** (`az sql server update -n koresql0001 -g KoreNet --enable-public-network false`).
There are **no private endpoints and no VNet rules**, so the server is now unreachable by any
route. Verified three ways, not one:

| signal | result |
|---|---|
| ARM read-back, independent of the write | `publicNetworkAccess: Disabled` |
| TCP to `:1433` | **still succeeds** — the regional gateway is shared Azure infrastructure. This is expected and is *not* evidence either way. |
| `sqlcmd` login probe | `Connection was denied because Deny Public Network Access is set to Yes` — refused **before authentication** |
| Control probe against `korenet-sql-san-prod` | `Azure Active Directory only authentication is enabled` — a *login-layer* error, proving the probe discriminates and the koresql0001 denial is specific |

Rollback: `az sql server update -n koresql0001 -g KoreNet --enable-public-network true`.

**Residual, not remediated:** SQL admin `sqladmin` still exists with **no Entra admin**, and
four databases remain Online and billable (`KoreNet`, `KoreNetLedgerDb`, `KoreData` GP_Gen5_4,
`SentinelDb`) with zero recorded use. Decommissioning them is an owner decision; the server
being unreachable is not the same as the data being disposed of.

### 0.11.2 THE CREDENTIAL FINDING IS ESTATE-WIDE — MEASURED 2026-09-20

`korenet-secrets` is **not** a misplaced secret in one namespace. Measured:

| measurement | value |
|---|---|
| Namespaces carrying `korenet-secrets` | **16** |
| Distinct PostgreSQL connection strings across them | **8** |
| Namespaces holding the *working* value | **7** — `bitcoin-core`, `bitcoin-supersonic`, `default`, `koreid-deals`, `korenet-bridges`, `korenet`, `koresafe-wallets` |
| Workloads consuming `korenet-secrets` | **955** |
| Bulk `envFrom` container references | **394** |
| Individual `secretKeyRef` entries | **10,796** |

The `bitcoin-core` copy is a **64-key catch-all**, not a database secret: Entra and Graph
client secrets, seven JWT key aliases, LICK and universal HMAC keys, Service Bus, Redis,
`encryption-key`, `paylockx-api-key`, **Kraken API key/secret/deposit address**, and
**JPM account name, number, routing and SWIFT**.

**Consequence:** relocating or deleting the `bitcoin-core` copy reduces exposure by **zero**
— six other namespaces hold the same value — while risking up to 955 workloads. `korenet`'s
copy is additionally owned by Argo (`argocd-controller/Apply` on all 196 keys), so a
`kubectl patch` is reverted on the next sync.

The only remediation that changes the security position is **rotate, consolidate, and
repoint references through the chart**, in that order, with the reference removal preceding
key removal (a `secretKeyRef` fails a pod only when the key is *absent*, so deleting a key
breaks every `optional: false` consumer on next restart).

That is a credential-rotation programme with a 955-workload blast radius. It is an owner
decision and a governed runbook, **not** an agent action.

## 0.12 READINESS LAYER IS NOT TRUSTWORTHY

33.2M readiness checks report **99.81% Passed**, including `ledger_state_consistent_treasury`,
`account_to_ledger_mappings_liquidity` and `corridor_to_ledger_mappings_reconciliation` —
against schemas containing **zero rows**. 89,955 sampled passes are flagged `is_genesis_blocker`.

### 0.12.1 ROOT CAUSE — MEASURED 2026-09-20

This section previously read *"the checks assert query success, not data integrity."*
**That was too generous. No query was executed.**

Measured across all 22 validators in
`src/modules/KoreNet.PreGenesisReadiness/…/Application/Validators`:

| measurement | value |
|---|---|
| Validators with **no** `DbContext` / connection / repository / `HttpClient` dependency | **22 of 22** |
| Validators ending in `await Task.CompletedTask` — i.e. performing no I/O | **21 of 22** |
| Validators that can **ever assign** `CheckStatus.Failed` | **1 of 22** (`GoLiveControlValidator`) |
| `CheckStatus.Warning` assignments across the whole layer | **0** |

Every other `CheckResult` was a hardcoded `CheckStatus.Passed` with a literal message.
`LedgerIntegrityValidator` alone emitted **98 constant passes per run** (7 scopes × 14 checks).

The readiness layer was **a constant function returning PASS**, executed 33.2 million times.
The 0.19% of failures came entirely from the one validator that could produce them.

Compounding it: `CheckStatus.Passed = 0` is the **enum default**, so a default-constructed
status is a pass. Left unchanged — the value is persisted as an integer across 33.2M rows —
but no new code may rely on the default.

### 0.12.2 REMEDIATION — 2026-09-20

**The invariant is central and cannot be bypassed:** `CheckResult` downgrades any
`Passed` carrying no `EvidenceJson` to `Skipped` **on construction**. A validator can no
longer assert a pass it cannot evidence, and a future validator inherits the rule without
having to remember it.

Effect, measured by running every validator:

| validator group | before | after |
|---|---|---|
| 20 constant-pass validators | all checks `Passed` | **zero passes** — all `Skipped` |
| `GoLiveControlValidator` | 12 structural passes + evidenced governance passes | structural → `Skipped`; **governance passes retained** (they already serialise their state as evidence) |
| `LedgerIntegrityValidator` | 98 constant passes | data-backed: populated ⇒ `Passed` with count, empty ⇒ `Failed`, unmapped ⇒ `Skipped` |

Supporting pieces:

- **`IReadinessFactProbe`** + **`NpgsqlReadinessFactProbe`** — row counts via **`count(*)`,
  never `pg_stat`** (§0.1), identifiers validated and quoted.
- **`DataBackedCheck`** — resolves **downward**: missing relation ⇒ `Failed`, empty ⇒
  `Failed`, probe cannot run ⇒ `Error`.
- **`ReadinessClassifier`** / `ReadinessScoringEngine` — unevaluated checks excluded from
  the score denominator; an **unevaluated genesis blocker blocks readiness**.

**62 tests.** Mutation-verified twice: removing the evidence coercion fails 46 of them;
relaxing the ledger row minimum fails 4.

**Consequence to expect:** the platform now reports `NotReady` with a low score. That is the
correct answer. The previous 99.81% was the absence of a measurement, not a good result.

**Still outstanding:** only `LedgerIntegrityValidator` has real probes. The other 21 report
`Skipped` — honest, but uninformative. Each needs its own probe before any domain can
legitimately reach ready. **No aggregate readiness figure may be quoted until then.**

---

# 1. ROLE

You are the principal architecture and infrastructure implementation agent operating inside
the KoreNet repository through VS Code.

Inspect the existing repository and implement/reconcile the complete KoreNet target
architecture: infrastructure-as-code, Azure resource topology, databases, fabrics,
networking, security, deployment topology, Sovereign Control Plane, bank workloads, edge
workloads, attestation and certification framework.

This is NOT a conceptual exercise. Create the actual repository artifacts.

Do not create fake resources, fake bank connectivity, fake settlement, fake balances or
fake certification.

Do not overwrite working architecture blindly.

**DISCOVER → RECONCILE → IMPLEMENT → VALIDATE.**

---

# 2. PRIMARY OBJECTIVE

One canonical KoreNet architecture spanning:

```
GLOBAL → SOVEREIGN CONTROL PLANE → GLOBAL FABRIC → REGIONAL FABRICS
→ BANK WORKLOADS → EDGE WORKLOADS → AGENTS/NODES → GATEWAYS
→ SERVICES/MODULES → DATA/LEDGER/EVENT FABRICS
→ EXTERNAL BANK/PAYMENT/BLOCKCHAIN NETWORKS → EVIDENCE/ATTESTATION/CERTIFICATION
```

Represented simultaneously as: executable IaC, application architecture, deployment
topology, machine-readable topology, diagrams, documentation, certification/evidence model.

---

# 3. REPOSITORY DISCOVERY

Before editing, inspect the entire repository and build an architecture inventory:
`.sln`, `.csproj`, Dockerfiles, Helm, Kubernetes, Terraform, Bicep, GitHub Actions,
scripts, migrations, appsettings, configuration, Azure SDK usage, SQL contexts, Cosmos
integrations, Service Bus, Logic Apps, Microsoft Fabric references, Hyperledger, KoreChain,
agents, gateways, Sentinel, OmniVision, KRPT, tests, documentation.

Do not create a second implementation of an existing component unless the existing one is
demonstrably incomplete or incorrect.

---

# 3A. BUILD ORDER — BINDING

**The plane numbers in §4 are a taxonomy, not a build sequence.** Build in the order below.
An agent working top-down through §4 would build the control plane before the data it
attests over, and would reach the mandatory remediations (§18) last — exactly inverted.

```
LAYER 0  PRECONDITIONS        nothing downstream is verifiable until these hold
LAYER 1  DATA FOUNDATION      ← PRIMARY. §3B separations + §5.0 journal
LAYER 2  PAYMENTS CORRECTNESS ISO 20022, bank feed, screening, reconciliation
LAYER 3  EVENT + INTEGRATION  outbox, event fabric, gateways with real consumers
LAYER 4  CONTROL + ATTESTATION now has genuine evidence to compute from
LAYER 5  SCALE-OUT            regional, bank, edge — only after ONE bank works
LAYER 6  ANALYTICS + DLT      Microsoft Fabric, Hyperledger Fabric
```

**Layer 0 must complete first**, in full:

1. Readiness checks fail on empty (§18.1) — without this nothing else can be validated
2. Duplicate fleet reconciliation to one canonical namespace (§18.4)
3. Data tiering and quarantine of the synthetic estate (§3B.7)
4. Security remediation — `koresql0001` firewall, `bitcoin-core` credential (§0.11)
5. ~~Build restoration~~ — **CLOSED 2026-09-20.** The SDK was installed all along; the defect
   was PATH shadowing. Solution builds clean via `./build.ps1` (§0.2.1).
6. Scheme/licence/participation discovery (§18C) — non-code, but **schema-shaping**

Item 6 is not optional sequencing. Whether participation is **direct or sponsored** determines
addressing, settlement account structure and safeguarding layout. Build the Layer 1 schema
before that answer exists and it gets built twice.

## 3A.1 EXECUTION STEPS — AS AMENDED 2026-09-20

The seven layers above are the dependency model. They are executed as **six steps**, because
Layers 3 and 4 are one step: attestation computed over an evidence path that does not yet
emit events attests nothing.

| step | layers | implementation session |
|---|---|---|
| **0** Preconditions | Layer 0 | Phase 0 |
| **1** Accounting and data foundation | Layer 1 | Phase 1 |
| **2** One bank end-to-end | Layer 2 | Phase 2 |
| **3** Event/integration **and** control over real evidence | Layers 3 + 4 | Phase 3 |
| **4** Scale-out | Layer 5 | Phase 4 |
| **5** Analytics / DLT / documentation | Layer 6 | Phase 5 |

Step 2 terminates at the **first-real-payment gate** (§18D.1). Step 4 does not begin until
that gate is passed with genuine external evidence.

---

# 3B. DATA FOUNDATION — PRIMARY PLANE

**This is the first thing built and the thing everything else depends on.** Seven distinct
separations must hold simultaneously. Each is independently enforceable; none may be implied
by convention.

## 3B.1 LEDGER SEPARATION — by book

Four books, never merged, never netted across (§5):

| book | authority | may be written by |
|---|---|---|
| **Safeguarded Client Funds** | client money under PSD2 Art. 10 | journal entries only, with purpose constraint |
| **KoreNet Operational Ledger** | internal application state | journal entries only |
| **Bank Shadow Ledger** | expected vs observed bank-side state | ingested bank data + computed expectation |
| **External Bank Ledger** | **authoritative** — outside the platform | nothing; read-only observation |

Enforce `book` as a non-nullable column on every account (§5.0.3). A journal entry may not
span books without an explicit inter-book transfer entry type.

## 3B.2 PURPOSE SEPARATION — by account

`account_purpose` non-nullable: `SAFEGUARDING | OPERATIONAL | SETTLEMENT | NOSTRO | SUSPENSE | FEE`.

Cross-purpose movement between `SAFEGUARDING` and `OPERATIONAL` is **rejected by database
constraint** unless carrying an authorised entry type with maker-checker evidence (§5.0.5).

## 3B.3 PROVENANCE SEPARATION — by origin

`OBSERVED | COMPUTED | SEEDED` on every entry (§5.0.6).

**Governing rule: `SEEDED` rows may never contribute to a reported balance, a regulatory
total, or a certification.** Enforce in the balance projection, not in reporting code.

## 3B.4 STORE SEPARATION — by workload

| store | owns | must never |
|---|---|---|
| **Azure SQL** (`KoreNetProd`) | journal, accounts, payments, settlement, reconciliation, evidence, topology | be bypassed for transactional writes |
| **Cosmos DB** | projections, topology read models, agent state | hold authoritative accounting state |
| **Microsoft Fabric / OneLake** | analytics, historical, reconciliation reporting | be the transactional accounting database |
| **Hyperledger Fabric** | multi-party attestation, agreed state | hold balances (§18E.1) |
| **Besu / KoreChain** | tokenisation or anchoring, per §18E.0 | be cited as settlement proof |
| **Redis** | cache, working state | be the only copy of anything |

Every one of these currently exists in some form. The separation is the deliverable, not the
provisioning.

## 3B.5 SCHEMA SEPARATION — within Azure SQL

Prefer schemas over database proliferation. Fourteen logical domains:

```
identity · core · vault · payments · settlement · ledger · shadow_ledger
reconciliation · topology · krpt · evidence · certification · attestation · operations
```

**Exactly one DDL author per object.** EF Core owns a schema, or raw SQL does — never both.
§0.8 documents precisely what happens otherwise. CI must reject raw-SQL DDL against
EF-owned objects and reject hand-stamped `__EFMigrationsHistory` rows.

## 3B.6 ENVIRONMENT SEPARATION — by subscription and cluster

Current state is **one AKS cluster with `default` and `korenet` namespaces running
near-identical fleets** (§0.6). That is a split-brain, not an environment boundary.

For a regulated payments workload, environments separate by **subscription and cluster**.

**Explicitly forbidden:** retrofitting the `default`/`korenet` split into a pseudo-environment
boundary. It is the path of least resistance and would permanently entrench the defect.
Resolve to one canonical namespace first (Layer 0, item 2), then build real environments.

## 3B.7 TIER SEPARATION — the existing estate

Do not migrate the estate wholesale. Disposition is per-class:

| data | rows / size | disposition |
|---|---|---|
| `bank_deployments` | 30.6M / **197 GB** | **Abandon.** Forensic export, drop. Template names, random BICs, no counterparty. |
| `readiness_check_results` + `readiness_audit_entries` | 66.3M / **163 GB** | **Abandon**, retain a sample. 33.2M rows asserting 99.81% Passed against empty schemas is a **liability in an examination**, not an asset. |
| `bic_directory` | 47,995 | **Re-source** from the authoritative SWIFT directory. 83M updates / 0 inserts = unknown provenance. |
| Settlement **Tier A** | 552 (109 reconciled) | **Migrate.** The 109 corroborated → `OBSERVED`; the 443 unreconciled → **`SEEDED`** (uncorroborated, *not* invalid — §0.7). |
| Settlement **Tier B** | 417 duplicates | **Quarantine**, status `UNRESOLVED`, feed the break lifecycle. Do not delete — a duplicate may be a real double-posting. |
| Settlement **Tier C** | 115 implausible | **Quarantine. Never post to the journal.** Exclude from every aggregate. |
| `public."Vaults"` | 822 / $3.85 quadrillion | **Identities only. Zero the balances.** Rebuild from posted entries. |
| 42 empty shell databases | ~8 MB each | **Drop.** They create ambiguity about where truth lives. |

**The risk this prevents:** migration is a provenance reset. Tier C rows landing in
`KoreNetProd` with a fresh `created_at` and an attestation ID would have their synthetic
origin erased — and the attestation machinery (§17) would then **certify** them. That
reconstitutes the §0.12 failure at higher formality, with a signature attached.

---

# 3C. MODULE BOUNDARIES AND INTERNAL TRANSPORT — BINDING

Strict module boundaries, enforced at compile time and in CI. A boundary that is a naming
convention is not a boundary.

| module | owns | may reference |
|---|---|---|
| **`KoreNet.Common`** | primitives, `Money`, identifiers (§7.1), result types, clock abstraction | nothing in this table |
| **`KoreNet.Config`** | typed configuration, validation-at-startup, fail-closed binding | `Common` |
| **`KoreNet.Auth`** | authentication, token validation, principal resolution | `Common`, `Config` |
| **`KoreNet.Security`** | signing, LICK, key access via Key Vault, crypto agility | `Common`, `Config`, `Auth` |
| **`KoreNet.Data`** | persistence, journal, migrations — **the single DDL author** (§3B.5) | `Common`, `Config`, `Security` |
| domain modules | payments, settlement, vault, bank, agent, edge | the five above, never each other's internals |

Rules:

- **Acyclic.** Enforce with an architecture test that fails the build on a cycle, not a
  review convention.
- **No domain module references another domain module's persistence.** Cross-domain reads go
  through a published contract or an event, never a shared `DbContext`.
- **`KoreNet.Common` has no Azure, no EF, no HTTP dependency.** If it needs one, the type
  belongs in a different module.
- **`Money` lives in `Common` and is unavoidable** — amount plus ISO 4217 currency, integer
  minor units, no implicit conversion, no float constructor (§5.0.2).

## 3C.1 INTERNAL TRANSPORT

| traffic | transport |
|---|---|
| **Internal Fabric service-to-service** | **gRPC**, `.proto` contracts version-controlled, backward-compatible field numbering, mTLS, deadline on every call |
| External / partner APIs | REST over HTTPS through the gateway fabric (§10) |
| Asynchronous domain facts | Service Bus (§8) via the transactional outbox — never a direct call |

gRPC contracts are the **published boundary** between modules deployed separately. Breaking
a `.proto` is a versioned change with a migration path, not an edit. Every internal call
carries `CorrelationId`, and payment-path calls additionally carry `UETR` (§7.1).

---

# 4. CANONICAL ARCHITECTURE — PLANES

## PLANE 01 — SOVEREIGN CONTROL
KoreOrchestrator, Sovereign Control Plane, Sovereign Registry, Sovereign Policy Engine,
deployment / topology / attestation / certification / cutover / rollback / fleet
controllers, emergency controls.

*Internal platform-control architecture. Does not imply legal or governmental sovereignty.*

## PLANE 02 — GLOBAL FABRIC
Global service registry, topology registry, policy, identity, orchestration, evidence,
attestation, observability. Azure resources only where required.

## PLANE 03 — REGIONAL FABRICS
Per region: control, compute, data, eventing, security, observability, integration.
Each carries: RegionId, jurisdiction, residency policy, allowed workloads, security
classification, deployment state, certification state.

## PLANE 04 — BANK WORKLOAD FABRIC
Each bank is an independent workload:

`BankId, LegalEntity, Region, Jurisdiction, ResourceGroup, VNet, Subnet, BankNode,
BankAgent, EdgeNodes, Gateways, PaymentRails, SettlementRails, DataStores, ShadowLedger,
Reconciliation, Observability, Security, Certification, Evidence, Rollback`

Banks may deploy in parallel. They must NOT share certification state. A failed bank
workload must not contaminate healthy workloads unless policy requires it.

## PLANE 05 — EDGE FABRIC
`edge.node`, `agent.node`, bank agent, secure registration, identity, attestation,
heartbeat, capabilities, local event buffering, synchronization, configuration, telemetry,
rollback, quarantine. All under Sovereign Control Plane policy.

## PLANE 06 — KORENET APPLICATION FABRIC
APIs, services, gRPC, gateways, contracts, messaging, orchestration, agents.
Reconcile existing domains (`common.fabric.korenet.cloud`, `shared.fabric.korenet.cloud`,
`data.fabric.korenet.cloud`) rather than duplicating.

**See §0.3 — keep KoreNet Fabric, Microsoft Fabric and Hyperledger Fabric strictly distinct.**

## PLANE 07 — MICROSOFT FABRIC / ONELAKE
Workspace, OneLake, Lakehouse, Warehouse, Eventhouse, KQL, semantic/reporting layer,
reconciliation / historical / observability analytics.

`Azure SQL → ingestion → OneLake → Lakehouse/Warehouse/Eventhouse → KQL/analytics`

**Microsoft Fabric is NOT the transactional accounting database.** Existing capacity is
F2 (2 CU) — size appropriately or document the constraint.

## PLANE 08 — DATABASE FABRIC

Azure SQL is the primary operational relational database. Implement/reconcile: logical
server, databases, schemas, private endpoints, Private DNS, encryption, auditing, backup,
DR, managed identity, monitoring.

Logical domains: Identity, Core, Vault, Payments, Settlement, Ledger, ShadowLedger,
Reconciliation, Topology, KRPT, Evidence, Certification, Attestation, Operations.

**Prefer schema separation** unless there is genuine reason for separate databases.

Collation: identifiers **case-insensitive** (`SQL_Latin1_General_CP1_CI_AS`, already set).
Columns holding hashes, LICK/HMAC signatures, UETRs, Base58/EIP-55 addresses must be
**case-sensitive** (`COLLATE SQL_Latin1_General_CP1_CS_AS`) or binary — under CI collation
two different signatures compare equal.

---

# 5. LEDGER SEPARATION

| ledger | meaning |
|---|---|
| **Safeguarded Client Funds** | client money held under PSD2 Art. 10 — legally distinct, never commingled |
| **KoreNet Operational Ledger** | internal application accounting/workflow state |
| **Bank Shadow Ledger** | expected and observed bank-side state |
| **External Bank Ledger** | external and authoritative |

**Never represent Azure SQL or KoreNet ledger state as proof that the external bank ledger
has posted.** See §0.7 — this is the single most important control gap in the platform today.

## 5.0 DOUBLE-ENTRY JOURNAL — THE FOUNDATION

**This is the single largest omission in the original specification and must be built before
any other ledger work.** `public."Vaults"` currently holds **$3.85 quadrillion across 822 rows**
with a $750tn maximum. No double-entry system can produce that, because every credit requires
an identified offsetting debit. Those balances exist because they were **written**, not **posted**.

### 5.0.1 IMMUTABLE JOURNAL

Two tables. Append-only. No exceptions.

**`journal_entry`** (header — one per balanced transaction)

| column | rule |
|---|---|
| `entry_id` | immutable surrogate key |
| `entry_no` | gapless monotonic sequence per book |
| `business_date` | derived from instant per §18A.2 calendar rules — **not** the UTC date |
| `value_date` | settlement value date |
| `posted_at_utc` | instant of posting, UTC, never local |
| `description` | mandatory, non-empty |
| `source_system` | originating system |
| `provenance` | **`OBSERVED` / `COMPUTED` / `SEEDED`** — mandatory, see §5.0.6 |
| `correlation_id`, `uetr`, `external_reference` | links to the Entanglement Registry (§7) |
| `idempotency_key` | **UNIQUE constraint** — the durable duplicate guard |
| `posted_by` | operator or service principal |
| `reverses_entry_id` | populated only on reversal entries |

**`journal_line`** (detail — two or more per entry)

| column | rule |
|---|---|
| `line_id`, `entry_id`, `line_no` | |
| `account_id` | FK to chart of accounts |
| `direction` | **`DR` or `CR`** — no other value |
| `amount_minor` | **`bigint`, minor units, always positive** — sign is carried by `direction`, never by the amount |
| `currency` | ISO 4217, inseparable from the amount (§4.2) |

### 5.0.2 NON-NEGOTIABLE INVARIANTS

Enforce in the database, not in application code:

1. **Every entry balances**: `SUM(DR.amount_minor) = SUM(CR.amount_minor)` **per currency, per entry**.
   A multi-currency entry must balance within each currency independently; cross-currency
   movement requires an explicit FX conversion pair through a conversion account carrying
   rate, source and timestamp.
2. **Minimum two lines** per entry, touching **at least two distinct accounts**.
3. **No `UPDATE`, no `DELETE`** on `journal_entry` or `journal_line` once posted.
   Revoke the privileges; do not rely on convention. Corrections are made **only** by posting
   a reversal entry followed by a corrected entry.
4. **`amount_minor > 0`** always. A negative amount is a modelling error, not a credit.
5. **Trial balance holds continuously**: across the whole book, per currency,
   `SUM(DR) = SUM(CR)`. Assert it as a scheduled check that **fails loudly**, not a report.
6. **Balances are derived, never authoritative.** A stored balance is a cache. It must be
   reconcilable to the journal at any instant, and a mismatch is a **P1 incident**, not a
   variance to investigate later.

### 5.0.3 CHART OF ACCOUNTS

| column | rule |
|---|---|
| `account_id`, `account_code`, `account_name` | |
| `account_type` | `ASSET` / `LIABILITY` / `EQUITY` / `INCOME` / `EXPENSE` |
| `normal_balance` | `DR` for asset and expense; `CR` for liability, equity and income |
| `account_purpose` | **`SAFEGUARDING` / `OPERATIONAL` / `SETTLEMENT` / `NOSTRO` / `SUSPENSE` / `FEE`** — non-nullable (§5.1) |
| `currency` | single-currency accounts; multi-currency is modelled as one account per currency |
| `book` | which ledger (§5) this account belongs to |
| `is_postable` | false for summary/roll-up accounts |
| `opened_at`, `closed_at` | accounts are closed, never deleted |

### 5.0.4 FOUR-COLUMN LEDGER ACCOUNT

The account view over the journal, in classic four-amount-column form:

| Date | Reference | Particulars | **Debit** | **Credit** | **Balance DR** | **Balance CR** |
|---|---|---|---|---|---|---|

Rules:

- Running balance appears in **`Balance DR` or `Balance CR` according to the account's
  `normal_balance`** — never as a signed single column. A liability account carrying a debit
  balance is a visible anomaly, and the four-column form surfaces it on sight.
- Opening balance, period movements and closing balance reconcile arithmetically:
  `opening ± movements = closing`.
- **Derived from `journal_line`, never stored as the source of truth** — implement as a view
  or a continuously-reconciled projection.
- Ordered by `entry_no`, giving a deterministic, replayable running balance.

### 5.0.5 SAFEGUARDING ENFORCEMENT VIA THE JOURNAL

Without the journal, §5.1 segregation is unenforceable — you cannot prove funds did not move
between purposes without an immutable record of movements.

- Any entry with a `DR` on a `SAFEGUARDING` account and a `CR` on an `OPERATIONAL` account
  (or the reverse) must be **rejected by constraint** unless it carries an explicitly
  authorised entry type with maker-checker evidence.
- **Daily safeguarding reconciliation**: total client liability vs total safeguarded asset
  balance, both derived from the journal. Any shortfall is a **reportable event** (§18B.2),
  not a queue item.

### 5.0.6 PROVENANCE — RECORD IT AT WRITE

Every entry declares its origin:

| value | meaning |
|---|---|
| **`OBSERVED`** | derived from external evidence — an ingested `camt.053`, a bank acknowledgement |
| **`COMPUTED`** | derived internally from other posted entries (fees, accruals, FX) |
| **`SEEDED`** | migrated or manually created without external corroboration |

**Governing rule:** `SEEDED` entries may exist, but may **never** contribute to a reported
balance, a regulatory total, or a certification (§17).

This is nearly free on day one and impossible to retrofit — the Tier A/B/C classification in
§0.5 had to be reconstructed forensically precisely because provenance was never recorded.

### 5.0.7 MIGRATION OF THE EXISTING ESTATE

- `public."Vaults"` — **migrate identities only, zero the balances.** Rebuild every balance
  from posted journal entries. A balance with no originating entry is not a balance.
- Settlement **Tier A** (552, of which 109 bank-reconciled) — post as opening entries.
  The 109 corroborated become `OBSERVED`; the remaining 443 become **`SEEDED`**
  (uncorroborated, **not** invalid — see §0.7).
- Settlement **Tier B** (417 duplicates) and **Tier C** (115 implausible) — **never post.**
  Quarantine outside the journal and feed the break lifecycle (§18A.2).

---

## 5.1 SAFEGUARDING — ARCHITECTURAL, NOT POLICY

If KoreNet holds third-party funds, PSD2 Art. 10 / EMD2 Art. 7 require segregation. This is
a schema and control requirement, not a document:

- Client funds in **designated safeguarding accounts**, never in operational accounts
- **No commingling** — enforced by schema constraint and by reconciliation, not convention
- **Daily safeguarding reconciliation**: client liability total vs safeguarded balance,
  with a hard break-escalation path
- Safeguarding shortfall is a **reportable event**, not a queue item
- Operational cash flows must be provably incapable of drawing on safeguarded balances

Model `AccountPurpose` as a first-class, non-nullable discriminator:
`SAFEGUARDING | OPERATIONAL | SETTLEMENT | NOSTRO | SUSPENSE | FEE`.

---

# 6. COSMOS DB

Only where it provides material value: globally distributed projections, topology read
models, agent state, distributed state, high-scale projections, read models.

Do not silently replace Azure SQL as the operational accounting store.
Implement partition keys, consistency, indexing, private networking, RBAC, encryption,
backup, regional replication.

*Current state: 8 Cosmos accounts exist, all with no data usage; `korenetcosmos` is Gremlin API.*

---

# 7. ENTANGLEMENT REGISTRY

`KoreEntanglementRegistry` — bidirectional lookup across:

```
KoreID → Azure SQL ID → BankId → AccountReference → VaultId → TargetAccountId
→ DestinationVaultId → CorrelationId → ExternalReference → BankReference
→ UETR → ProviderReference → HyperledgerTransactionId → KoreChainTransactionId
→ DeploymentId → EvidenceId → AttestationId → Region → Jurisdiction → Version → Hash
```

## 7.1 DETERMINISTIC CORRELATION — THE SIX MANDATORY IDENTIFIERS

Six identifiers are mandatory on every payment-path record and every emitted event. They
are **not interchangeable**, and collapsing any two of them destroys the ability to prove
where a fact came from:

| identifier | scope | assigned by |
|---|---|---|
| **`KoreID`** | platform-wide subject identity | KoreNet |
| **`UETR`** | one end-to-end payment, UUIDv4, immutable | originator, propagated unchanged |
| **`CorrelationId`** | one logical operation across services and events | KoreNet, at the boundary |
| **`ExternalReference`** | the counterparty-visible reference we emitted | KoreNet |
| **`BankReference`** | the reference **the bank** returned — acknowledgement, statement entry | **the bank** |
| **`ProviderReference`** | the reference a rail, scheme or PSP returned | **the provider** |

`BankReference` and `ProviderReference` are **externally assigned**. A record carrying a
KoreNet-generated value in either field is a fabricated correlation, not a correlation —
they are the fields that make §16's evidence rules enforceable. Both are nullable until the
external party supplies them, and **never** back-filled from an internal value.

*No existing implementation found — this is net-new.*

---

# 8. EVENT FABRIC

**Service Bus** — commands, domain events, KRPT, payment, settlement, reconciliation, bank
integration, agent communication. Topics, subscriptions, queues, retry, dead-letter,
duplicate detection, idempotency, correlation, ordering where required.

**Event Grid** — Azure/resource event-driven integrations.
**Event Hubs** — high-volume streaming.

Do not duplicate messaging responsibilities.

*Current: 10 SB namespaces. `korenet-servicebus` largest topics are
`korenet-infrastructure-errors` (3.46 GB), `sentinel-events` (2.06 GB, 21 subscriptions),
`korenet-infrastructure-events` (1.90 GB). **All payment/settlement topics are 0 bytes.**
19 of 21 `sentinel-events` subscriptions carry a `no-agent-heartbeat` rule.*

---

# 9. COMPUTE / CONTAINER / NETWORK / IDENTITY / SECURITY

**AKS** — node pools, workload identity, autoscaling, network policy, ingress, health
probes, observability, secret integration, image verification, rollback.

**ACR** — private endpoint, managed identity, image provenance, SBOM, vulnerability
scanning, signing, retention, lifecycle. Production uses verified artifacts only.

**Network** — hub/spoke, regional VNets, subnets, NSGs, route tables, Azure Firewall,
private endpoints, Private DNS, WAF, Front Door, controlled egress.
`GLOBAL → REGION → BANK → EDGE` must be reflected in network topology.

**Identity** — Entra ID, managed identities, workload identity, RBAC, least privilege,
certificate-based identity where appropriate. **Never commit credentials.**

**Security** — Key Vault, HSM where required, certificate management, secret references,
key/certificate rotation, PQC readiness, cryptographic agility, Defender for Cloud.
**Remediate §0.11 items 1 and 2.**

---

# 10. GATEWAY FABRIC

APIM, Front Door, WAF, ingress, internal and external APIs.

Gateway classes: API, KoreID, Bank, Payment, Settlement, Vault, Blockchain, Hyperledger,
Oracle, Router, Agent, Edge, Data, Event, Security, Operations, Support, GBCC, GBA.

Each requires: authentication, authorization, rate limiting, idempotency, correlation,
telemetry, audit, versioning, health, rollback.

---

# 11. LOGIC APPS / OBSERVABILITY / POLICY

**Logic Apps** — bank onboarding, connectivity, payment, settlement, reconciliation, UETR
matching, shadow ledger, vault-bank pairing, evidence, certification, certificate expiry,
incident response, deployment validation, DR validation, post-cutover validation.

**Observability** — Azure Monitor, Log Analytics, App Insights, OpenTelemetry, dashboards,
workbooks, alerts, action groups. Correlate: `KoreID, CorrelationId, UETR,
ExternalReference, BankId, Region, Jurisdiction, AgentId, NodeId, KRPT, ReleaseId,
DeploymentId, EvidenceId`. **Never log secrets.**

**Policy** — approved regions, encryption, managed identities, private networking,
diagnostics, approved SKUs, tags, public endpoint restrictions, backups, DR, security
baseline. Validate before enforcing.

---

# 12. SOVEREIGN CONTROL PLANE

**Registry** — resources, nodes, agents, banks, regions, workloads, releases, evidence,
attestations, certifications.

**Policy Engine** — jurisdiction, residency, deployment, capabilities, bank workloads,
agents, financial limits, security, release gates.

**Orchestrator** — topology, deployment, bank fan-out, edge fan-out, validation, cutover,
rollback.

**Attestation** — identity, source, build, artifact, deployment, configuration, security,
connectivity, operational readiness.

**Certification** — calculated from evidence.

**Cutover** — `FREEZE → SNAPSHOT → VERIFY → APPROVE → ACTIVATE → TEST → RECONCILE →
ATTEST → CERTIFY → SEAL`.

---

# 13. AZURE RESOURCE CREATION

Terraform or Bicep per repository standard. Reusable modules for: resource groups, VNets,
subnets, NSGs, routes, firewall, private DNS, private endpoints, AKS, ACR, Azure SQL,
Cosmos, Service Bus, Event Grid, Event Hubs, Storage, Key Vault, APIM, Front Door, WAF,
Log Analytics, App Insights, Monitor, managed identities, Logic Apps, policies, Fabric
dependencies.

`DISCOVER → CLASSIFY → PLAN → VALIDATE → APPLY → VERIFY → ATTEST`

**Never blindly recreate existing infrastructure.** See §0.9.

Structure (preserve better existing structure if present):

```
infra/{global,regional,bank,edge,networking,security,data,messaging,compute,observability,sovereign,policies}/
```

Environments: DEV, TEST, STAGING, PRODUCTION (optional DR, SANDBOX).
Every resource tagged: Environment, Region, Jurisdiction, Owner, System,
DataClassification, ManagedBy, ReleaseId.

---

# 14. MACHINE-READABLE TOPOLOGY

`architecture/topology/korenet-topology.yaml` containing global, regions, jurisdictions,
banks, workloads, nodes, agents, gateways, services, databases, fabrics, dependencies,
network boundaries, trust boundaries, certification, evidence.

IaC and diagrams must be reconcilable against it.

---

# 15. DIAGRAMS + PDF

Coffee-table-grade diagrams, **generated from §14 and CI-verified to match it**. A
hand-drawn diagram diverges from the system and then misrepresents it.

```
01 Master KoreNet          02 Logical Architecture     03 Physical Architecture
04 All Fabrics             05 Network Topology         06 Database Architecture
07 Data Architecture       08 Event Architecture       09 Bank Workload
10 Agent Fleet             11 Gateway Fabric           12 Edge Fabric
13 Sovereign Control       14 Security Architecture    15 CI/CD Pipeline
16 DR / Resilience         17 Attestation + Certification
18 Cutover Sequence
```

`KoreNet_Master_Sovereign_Architecture_Descriptive_PDF.pdf` must correspond to the actual
repository architecture. Any view that cannot be generated from the topology file is
`CODE_DEFINED` at most — never evidence of a provisioned estate.

---

# 16. SOURCE-OF-TRUTH RULE

| layer | authority | **does not** prove |
|---|---|---|
| External Bank Ledger | **authoritative external posting** | — |
| Double-Entry Journal (§5.0) | **authoritative internal accounting balances** | external posting |
| KoreNet Operational Ledger | internal application state | external posting |
| Bank Shadow Ledger | expected/observed external reconciliation state | external posting |
| Universal Settlement | internal settlement state | external posting |
| KoreChain (Besu) | chain state only | settlement, posting, or balances |
| Azure SQL | operational persistence | — |
| Cosmos | distributed projections/state | — |
| Microsoft Fabric | analytics/historical/reconciliation plane | — |

**Hyperledger Fabric is deliberately absent from this table.** It is not deployed (§0.3).
It is added only once it carries real endorsed transactions, and then only as authority for
*that a fact was agreed, by whom and when* — never for balances (§18E.1). Listing an
authority layer that does not exist is the pattern that produced the current estate.

## 16.1 EVIDENCE RULES — BINDING

1. **Internal ledger, shadow ledger, Universal Settlement, blockchain/DLT state, generated
   messages and generated certificates do not prove external bank posting.**
2. **No external bank posting is asserted without external bank evidence** — an ingested
   `camt.053` / `camt.054`, a `pacs.002` acknowledgement, or an equivalent artifact
   originating from the bank and carrying a `BankReference` the bank assigned (§7.1).
3. **Uncorroborated records retain their provenance** (§5.0.6) and may not contribute to a
   reported balance, a regulatory total, a settlement proof, or a certification.
4. `SELECT count(*)` is authoritative for population. `pg_stat_*` is not (§0.1).
5. IaC existence is `CODE_DEFINED`, never `RESOURCE_PROVISIONED` (§20).

**No diagram, implementation, report or certification may contradict this.**

---

# 17. ATTESTATION + CERTIFICATION

Every critical Azure resource: `ResourceId, ResourceType, Subscription, ResourceGroup,
Region, Jurisdiction, ConfigurationHash, ReleaseId, SourceCommit, DeploymentId,
SecurityState, PolicyState, HealthState, EvidenceId, AttestationId, Timestamp, Signer,
Signature, Status`.

Certification: `NOT_EVALUATED | PENDING | PASS | FAIL | EXPIRED | REVOKED`
Health: `UNKNOWN | PLANNED | PROVISIONING | READY | DEGRADED | FAILED | QUARANTINED |
DRAINING | DECOMMISSIONED`

**Never translate UNKNOWN into READY or PASS.**

---

# 18. MANDATORY REMEDIATIONS — FROM §0

Fold these into the architecture; they are defects, not preferences.

1. **Readiness checks must fail on empty** (§0.12). Assert row counts, not query success.
   **Do this first** — it is the prerequisite for trusting any validation.
2. **Eliminate in-memory fallback** (§0.6). Remove at code level so it cannot silently
   reappear. Service without a connection string must **fail closed**, not run volatile.
3. **Bank feed ingestion** (§0.7). MT940/MT950 into `bank_feed_cursor`; settlement gated on
   ingested acknowledgement; `SETTLED` unreachable without one.
4. **Reconcile duplicate fleets** (§0.6) — `default` vs `korenet` namespaces.
5. **One DDL author per object** (§0.8). EF owns schema, or raw SQL does — never both.
   No hand-stamped `__EFMigrationsHistory` rows. Add CI check rejecting them.
6. **Close `koresql0001` firewall**; relocate the `bitcoin-core` credential (§0.11).
7. **Tier settlement data** (§0.5). Certification must not treat Tier C as settled.
8. **Fix `amount_usd`** mixing ZAR and USD in `crm_card_loads` (§0.11).
9. **Migrate MT → ISO 20022 MX** (§18A.1). MT is retired for cross-border; the canonical
   internal model must be MX-native with a schema that holds structured party and
   remittance data.
10. **Model safeguarding accounts** (§5.1) as a non-nullable `AccountPurpose` discriminator
    with enforced segregation and daily reconciliation.
11. **Sanctions screening in-path, blocking, fail-closed** (§18A.3).
12. **DORA artifacts** (§18B) — ICT register, incident classification and reporting clock,
    resilience testing programme, exit strategies.
13. **Scheme-access gates** (§18C) modelled as evidenced states that block
    `LAUNCH_AUTHORISED`.

---

# 18A. PLANE 09 — PAYMENTS DOMAIN FABRIC

The platform-level spec above is strong; the payments domain is largely absent. These are
correctness requirements, not preferences.

## 18A.1 ISO 20022 — MT IS BEING RETIRED

**CBPR+ MT/MX coexistence ended November 2025.** The repository currently emits and parses
MT103, MT202, MT199, MT940, MT910 and related types. **Migrate to ISO 20022 MX and remove MT
from all new paths.**

| retire | replace with |
|---|---|
| MT103 (customer credit transfer) | **`pacs.008.001`** |
| MT202 / MT202COV (FI transfer) | **`pacs.009.001`** |
| MT199 / MT299 (free format) | **`camt.998`** or a typed message — never free text in a payment path |
| MT940 / MT950 (statement) | **`camt.053.001`** |
| MT942 (interim) | **`camt.052.001`** |
| MT900 / MT910 (debit/credit advice) | **`camt.054.001`** |
| acknowledgement / status | **`pacs.002.001`** |
| initiation | **`pain.001.001`** |
| initiation status | **`pain.002.001`** (already used on the ČSOB rail — extend this pattern) |
| cancellation request | **`camt.056.001`** |
| resolution of investigation | **`camt.029.001`** |

This is **not** a format-translation exercise. ISO 20022 carries structured party data,
`Purp` purpose codes, `RmtInf` structured remittance, `LEI`, and regulatory reporting
elements. **The persistence schema must hold them** — truncating MX into MT-shaped columns
defeats the migration and will fail scheme validation.

Requirements:
- Canonical internal payment model is **MX-native**; MT exists only in a quarantined
  legacy-inbound adapter, never outbound
- Full XSD validation against the relevant scheme rulebook version, with version pinning
- `UETR` (UUIDv4) mandatory and propagated end-to-end
- Character-set enforcement (SWIFT `x` / SEPA-permitted set) at the boundary
- Truncation is a **hard failure**, never silent

## 18A.2 PAYMENT CORRECTNESS — CURRENTLY UNMODELLED

| requirement | note |
|---|---|
| **Settlement finality** | Define precisely when a payment becomes irrevocable, per rail. Legally significant and currently undefined. |
| **Cut-off times, value dating, business calendars** | Per currency, per rail, per holiday calendar. Payments are time-bound. |
| **Charge bearer** | `OUR / SHA / BEN` — present in existing messages, modelled nowhere. |
| **Limits framework** | Per-transaction, daily, counterparty, corridor — enforced pre-release. |
| **Maker-checker on payments** | Runbook gates exist; dual authorisation in the payment path does not. |
| **Reconciliation break lifecycle** | Open → investigating → resolved → written-off, with aging and escalation. 975 unreconciled items currently have nowhere to go. |
| **FX rate sourcing** | Which rate, from whom, at what timestamp, within what tolerance. 9 currencies are live. |
| **Returns / recalls / rejects** | `pacs.004`, `camt.056`, `camt.029`. Payments fail; there is no unhappy path. |
| **Duplicate detection** | End-to-end idempotency key distinct from `UETR`, enforced at persistence. |

## 18A.3 SANCTIONS SCREENING — IN-PATH, BLOCKING

Screening must be **synchronous and blocking before release**, not observational after.

- All parties screened: debtor, creditor, agents, ultimate parties, and free-text fields
- List version recorded against every decision (auditable replay)
- Every hit and every clear-down individually audited with operator identity
- Fail-closed: screening unavailable ⇒ payment does not release
- Screening outcome is part of the settlement gate, alongside the bank acknowledgement (§0.7)

---

# 18B. PLANE 10 — REGULATORY & OPERATIONAL RESILIENCE (DORA)

**DORA (EU 2022/2554) has applied since 17 January 2025.** Slovakia is in scope. These are
legal obligations with deadlines, not maturity goals.

## 18B.1 ICT RISK MANAGEMENT FRAMEWORK
Documented, board-approved, reviewed at least annually. Asset inventory, dependency mapping,
and classification of ICT assets supporting critical or important functions.

## 18B.2 INCIDENT MANAGEMENT AND REPORTING
- Classification per DORA criteria: clients affected, duration, geographic spread, data
  losses, criticality of services, economic impact
- **Major ICT incidents reported to the competent authority within regulatory deadlines**
  (initial, intermediate, final) — the reporting clock is part of the incident workflow
- Root-cause analysis retained and auditable

Implement as a first-class workflow, not a Teams thread. The Sovereign Control Plane is the
natural home; incident classification must be computed from telemetry, not asserted.

## 18B.3 RESILIENCE TESTING
- Annual testing programme: vulnerability assessment, scenario testing, performance testing
- **TLPT (threat-led penetration testing)** every 3 years for significant entities
- Test findings tracked to closure with evidence

## 18B.4 ICT THIRD-PARTY RISK
- **Register of Information** on all ICT third-party providers, in the prescribed format —
  Azure, SWIFT, ČSOB, Lloyds, any processor
- Contractual requirements: audit rights, sub-outsourcing limits, exit provisions
- **Concentration risk assessment** — the platform is single-cloud on Azure; this must be
  stated and assessed, not left implicit
- **Documented, tested exit strategy** for each critical provider

## 18B.5 OTHER MANDATORY REGIMES

| regime | requirement |
|---|---|
| **PCI-DSS 4.0** | Mandatory since March 2025. PANs are stored (§0.11). Define scope, SAQ type, and whether tokenisation removes systems from scope. |
| **SWIFT CSP** | Annual CSCF attestation if SWIFT-connected. Architecture must satisfy the mandatory controls. |
| **GDPR vs record-keeping** | Erasure rights conflict with AML/payment retention obligations. Resolve explicitly per data class with a documented lawful basis. |
| **RTO / RPO** | State numeric objectives per service tier and **test them**. "DR" without objectives is not DR. |
| **Key ceremony** | HSM custodian model, dual control, escrow, witnessed ceremony, documented rotation. |

---

# 18C. PLANE 11 — SCHEME ACCESS AND AUTHORISATION

**Rails are not reach.** ČSOB Slovakia connectivity exists in code; it does not confer the
ability to move client money lawfully.

| gate | status to establish | blocks |
|---|---|---|
| **Authorisation** — PI or EMI licence (NBS, or passported into SK) | must be evidenced | all client-fund movement |
| **SEPA scheme adherence** — EPC SCT / SCT Inst | direct or via sponsor | all EUR SEPA traffic |
| **Participation model** | direct vs **indirect via sponsoring bank** | addressing, BIC, settlement account, liquidity |
| **Reachable BIC** | own or sponsor's | inbound routing |
| **Safeguarding accounts** | opened and designated | see §5.1 |
| **Scheme testing / certification** | rulebook conformance | production access |

**These are not implementable in code.** The architecture must:

1. **Model them as explicit gates** with states `NOT_STARTED | IN_PROGRESS | EVIDENCED |
   VERIFIED | EXPIRED` — the same discipline as resource certification (§17)
2. **Refuse to report LAUNCH_AUTHORISED** while any gate is unevidenced
3. Support **indirect participation** as a first-class topology (sponsor BIC, sponsor
   settlement account, on-behalf-of addressing) — it changes routing and reconciliation
4. Record the **licence reference, scope, jurisdiction and expiry** in the Sovereign Registry

---

# 18D. GO-LIVE GATES

Separate four independent dimensions. A platform may be fully green on the first and
unlawful to operate.

```
TECHNICALLY_READY     code builds, tests pass, infra provisioned and healthy
OPERATIONALLY_READY   DR tested to stated RTO/RPO, runbooks, on-call, SLOs, incident process
COMPLIANT             licence, scheme adherence, safeguarding, DORA, PCI-DSS 4.0, SWIFT CSP
LAUNCH_AUTHORISED     all three evidenced and signed by the accountable owner
```

Rules:
- Each dimension computed **from evidence**, never asserted
- `UNKNOWN` never resolves to ready, compliant or authorised (§17)
- **A single unevidenced compliance gate blocks `LAUNCH_AUTHORISED` regardless of technical
  state** — this is the control that prevents the §0.12 failure mode, where the platform
  reported 99.81% Passed while unable to settle anything
- Gate state is versioned and expires; certification is not permanent

## 18D.1 FIRST-REAL-PAYMENT GATE — BLOCKS SCALE-OUT

**Do not generalise bank deployment** until **one** bank demonstrates a genuine path through
the full lifecycle under that rail's **actual finality rules**:

```
INITIATED → SCREENED → RELEASED → ACK_RECEIVED → RECONCILED → SETTLED
```

| requirement | evidence |
|---|---|
| `SETTLED` is **unreachable** without the required external acknowledgement **and** reconciliation evidence | a **negative test**, demonstrated — not an assertion |
| The acknowledgement is **genuine** | ingested from the bank, carrying a `BankReference` the bank assigned (§7.1) |
| Finality is **defined for that rail** | written, versioned, referenced by the state machine (§18A.2) |

**A synthetic bank acknowledgement cannot satisfy this gate.** If no genuine file is
available, the correct state is `BLOCKED_BY_EXTERNAL_DEPENDENCY` with a named owner — never
a fabricated input that lets the pipeline appear to complete.

This gate sits between execution step 2 and execution step 4 (§3A.1). Everything in Layer 5
is blocked on it. One bank working beats N banks generic; generalising bank onboarding
before one bank onboarding exists is what produced `bank_deployments` at 30.6M rows.

---

# 18E. PLANE 12 — DISTRIBUTED LEDGER FABRIC

## 18E.0 DECIDE WHAT THE CHAIN IS FOR — GATE, NOT ASSUMPTION

Record the answer explicitly in the Sovereign Registry before building. The three purposes
lead to different technology and cannot be satisfied by one design by accident:

| purpose | best fit | note |
|---|---|---|
| **Anchoring / notarisation** — proving a record existed at a time | either; a hash chain in Postgres also satisfies it | lowest differentiation |
| **Tokenised settlement asset** — issuing something representing value | **Besu / EVM** — ERC standards, mature tooling | |
| **Multi-party shared ledger with counterparties** | **Hyperledger Fabric** | requires counterparties to run peers |

**Current state to be honest about (§0.3):** Besu has produced **889,903 blocks carrying 477
transactions** — empty blocks on a timer. That is a heartbeat, not a ledger. It does not
currently anchor the 1,084 settlements or 822 vaults.

## 18E.1 ARCHITECTURAL POSITION — READ THIS BEFORE BUILDING

**The chain is downstream of the double-entry journal (§5.0), never a substitute for it.**

**Hyperledger Fabric is not an accounting balance authority.** If deployed, it records
agreed facts and attestations, and requires a **genuine independent counterparty
endorsement** to carry any assurance at all (§18E.4).

| layer | authority |
|---|---|
| **Journal** | authoritative for **what the balances are** |
| **External bank ledger** | authoritative for **external posting** |
| **Chain** | authoritative for **that a fact was agreed, by whom, and when** |

**Existing Besu block production is not settlement evidence.** 889,903 blocks carrying 477
transactions are empty blocks on a timer — a heartbeat, not a ledger.

Chaincode **must not hold balances**. It holds attestations, agreed state transitions and
proofs. A balance that exists on-chain but has no originating journal entry is the §0.4
defect reproduced on more expensive infrastructure.

**Neither chain connects to banks.** Bank connectivity is SWIFT, host-to-host (the ČSOB SK
MultiCash rail), bank APIs and scheme rails. No production bank accepts payment instructions
over a Fabric network you operate. Fabric's value here is **multi-party agreement**, not
connectivity — do not let it displace §18.3 bank feed ingestion on the critical path.

## 18E.2 "FABRIC FIRST" — RESOLVE THE NAME

The term currently resolves to three unrelated systems. The architecture must state which is
meant at every use site:

| term | system |
|---|---|
| **KoreNet Fabric** | service mesh / API fabric (`common.fabric.korenet.cloud`, `data.fabric.korenet.cloud`) |
| **Microsoft Fabric** | analytics — OneLake, Lakehouse (`korenetfabric01`, F2) |
| **Hyperledger Fabric** | permissioned DLT — **this plane** |

`fabric-first-integration` currently exists as two Azure Container Apps with **no source in
this repository**. Establish which Fabric it integrates before extending it.

## 18E.3 NETWORK TOPOLOGY

| component | specification |
|---|---|
| **Organisations (MSPs)** | `KoreNetMSP` as founding org; **one MSP per counterparty** — each bank is its own org with its own CA and peers |
| **Peers** | ≥2 per org (endorsing + committing) for availability; anchor peers per org for cross-org gossip |
| **Ordering service** | **Raft (etcdraft)**, 3 or 5 nodes, spread across availability zones. Never a single orderer. |
| **Channels** | privacy boundary. One channel per corridor or per counterparty relationship — **not** one global channel |
| **Private Data Collections** | for amounts and PII that must not reach every peer on a channel; only the hash goes to the shared ledger |
| **Identity** | **X.509 via Fabric CA**, or issue from existing PKI. Maps to bank identity models far better than Ethereum accounts |
| **State database** | **CouchDB** where rich queries are needed; LevelDB where throughput matters |
| **Client access** | **Fabric Gateway API** (v2.4+) — do not hand-roll SDK connection management |

## 18E.4 ENDORSEMENT POLICY — THIS IS THE ENTIRE POINT

**A single-organisation Fabric network is a slow database with a consensus layer doing nothing.**
Its value is that parties who do not trust each other must both sign before state changes.

```
AND('KoreNetMSP.peer', 'BankMSP.peer')
```

That policy means a settlement fact cannot be recorded unless **the bank's own peer endorses it**.
That is a materially stronger claim than anything in the current estate — and it is the only
reason to choose Fabric over Besu.

**Consequence to accept up front:** until at least one counterparty runs a peer, this plane
delivers no assurance the journal does not already provide. Getting a bank to commit to
running a peer is a **commercial** milestone, not an engineering one — track it in §18C
alongside scheme access.

Build the network so a counterparty org can be added by configuration (channel config update),
never by redeployment.

## 18E.5 CHAINCODE

- **Language**: Go — most mature, best performance, strongest tooling.
- **Strictly deterministic**: no wall-clock reads, no randomness, no external network calls,
  no map iteration without sorted keys. Non-determinism fails endorsement and is
  time-consuming to diagnose.
- **Scope**: settlement attestation, instrument lifecycle, reconciliation agreement,
  evidence anchoring. **Not** balances, not pricing, not screening.
- **Idempotent** by construction — keyed on the §5.0.1 idempotency key.
- **Versioned** with a documented upgrade and rollback path per channel.
- Emit **chaincode events** consumed into the Event Fabric (§8) via a block listener.

## 18E.6 DEPLOYMENT ON AKS

- Fabric Operator or maintained Helm charts; pin the Fabric version explicitly.
- **StatefulSets with persistent volumes** for peers and orderers — ledger data is not
  ephemeral. Note §0.10: orphaned volumes have already cost this platform once.
- Zone-spread orderers; PodDisruptionBudgets on peers.
- Fabric CA keys in **Key Vault / HSM** (§20), never in cluster secrets.
- Genesis block and channel artifacts version-controlled and attested (§17).
- **Backup and restore of peer ledgers tested** before any production use — see §3.1, the
  Local-redundancy conflict applies here too.

## 18E.7 BESU COEXISTENCE

Do not migrate Besu to Fabric as a first act — it currently carries 477 transactions and
migrating an unused chain is pure cost on the critical path.

| decision | action |
|---|---|
| Tokenisation is required | **Keep Besu** for the token; Fabric for multi-party attestation. Two chains, distinct purposes, both documented in §16. |
| Tokenisation is not required | **Retire Besu** once Fabric carries the anchoring use case. Do not run two chains out of inertia. |

**Hyperledger Fabric has been removed from the §16 source-of-truth table.** Do not re-add it
until it is deployed and carrying transactions endorsed by a counterparty organisation
(§18E.8). Listing an authority layer that does not exist is the pattern that produced the
current estate.

## 18E.8 EXIT CRITERIA

This plane is complete only when:

1. A counterparty organisation — not a second KoreNet org — runs a peer and endorses.
2. A settlement fact is recorded under `AND('KoreNetMSP.peer','BankMSP.peer')` and the
   transaction is **rejected** when the counterparty peer declines.
3. Chaincode determinism is proven by replaying a block range on a fresh peer to identical state.
4. Peer ledger backup and restore is demonstrated, not assumed.
5. Every on-chain settlement fact traces to a journal entry (§5.0) — and the reverse
   orphan check runs continuously.

---

# 19. VALIDATION

Run: Terraform/Bicep validation, dependency, network, identity, security, database,
Service Bus, AKS, ACR, Logic App, Microsoft Fabric, topology, bank workload, edge,
observability, attestation, certification validation.

Fix what is locally fixable. Clearly identify external prerequisites.

**Use `count(*)` for every data assertion — never `pg_stat_*` (§0.1).**

---

# 20. DEFINITION OF DONE

Complete only when architecture + resource definitions + databases + all fabrics + network
+ identity + security + compute + eventing + bank workloads + edge + agents + gateways +
Sovereign Control Plane + attestation + certification + observability + documentation +
diagrams + PDF are implemented or explicitly blocked by a verified external dependency.

**Do not claim Azure resources are provisioned merely because Terraform/Bicep exists.**

## 20.1 REPORTING CONTRACT — SIX STATES, NOT COLLAPSIBLE

Every material item is reported as **exactly one** of:

```
CODE_DEFINED                      artifact exists in the repository
RESOURCE_DISCOVERED               found in the estate, configuration not asserted
RESOURCE_PROVISIONED              exists in Azure/AKS, health not asserted
RESOURCE_HEALTHY                  provisioned and passing its own probes
RESOURCE_CERTIFIED                healthy and certified from evidence (§17)
BLOCKED_BY_EXTERNAL_DEPENDENCY    cannot proceed; the dependency is named, with an owner
```

Collapsing these is the reporting failure that produced §0.12. `CODE_DEFINED` is not
`RESOURCE_PROVISIONED`. `RESOURCE_HEALTHY` is not `RESOURCE_CERTIFIED`. `UNKNOWN` is
none of them and never resolves upward.

## 20.2 PER-SESSION EVIDENCE RECORD

Every implementation session ends with three lists — not a summary:

1. **Demonstrated** — the command, its output, and the evidence it produced.
2. **Not demonstrated** — attempted or specified but unproven.
3. **Blocked** — the dependency, and **on whom**.

## 20.3 THE EXTERNAL DEPENDENCY REGISTER IS NOT A DoD LIST

The External Dependency Register
(`architecture/DEVIN-PHASED-IMPLEMENTATION-PROMPTS.md`) is a register of **gates with named
owners**. It is deliberately **not** part of this Definition of Done.

A Definition-of-Done item that no agent can meet will eventually be declared met. Keep the
two separate: the DoD covers what implementation can complete; the register covers what only
an external party can unblock, and those items remain `BLOCKED_BY_EXTERNAL_DEPENDENCY`
until their evidence exists.

# END PROMPT
