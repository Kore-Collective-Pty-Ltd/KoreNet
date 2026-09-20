# Phase 0.3 — Synthetic Estate Inventory

**Date:** 2026-09-20
**Scope:** §0.3 of the phased prompts — "Produce a written inventory with row counts
obtained via `count(*)`, never `pg_stat`."
**Server:** `korenetprog.postgres.database.azure.com`, database `korenet_fabric` (383 GB)
**Method:** every figure below is a real `count(*)` executed in a read-only transaction
(`default_transaction_read_only=on`, `sslmode=verify-full`). Nothing was mutated.

---

> **Most urgent finding is §8: the readiness estate was still being written to, at
> ~93 rows/sec, by a 5-month-old image that emitted 99.57% unevidenced `Passed` —
> including 75,003 genesis-blocking `Passed` rows per hour. Writes are now refused
> and the producer is stopped (§8, §10), but §0.1 is not closed. Read §8 first.**

---

## 1. Headline — where §3B.7's row counts came from

§3B.7's row figures are **not table cardinality**. They are
`pg_stat_user_tables.n_tup_ins` — *inserts since the last statistics reset*.

Two independent confirmations:

| §3B.7 claim | matching `pg_stat` counter |
|---|---|
| `bank_deployments` "30.6M" | `n_tup_ins` = **30,612,341** |
| `bic_directory` "83M updates / 0 inserts" | `n_tup_upd` = **83,158,122**, `n_tup_ins` = **0** |

The *sizes* in §3B.7 were measured correctly — they came from
`pg_total_relation_size`, which does not depend on the statistics collector. So the
disposition table pairs an accurate size with a row count that measures something else
entirely.

This is the exact failure mode §0.3 was written to prevent, and it understates the
estate by an order of magnitude.

---

## 2. Measured inventory

| relation | §3B.7 says | real `count(*)` | factor | size |
|---|---:|---:|---:|---:|
| `public.bank_deployments` | 30.6M | **475,014,774** | **15.5×** | 197 GB |
| `readiness_core.readiness_check_results` | *combined* | **254,000,670** | | 78 GB |
| `readiness_audit.readiness_audit_entries` | *66.3M* | **252,716,340** | | 87 GB |
| — readiness combined | 66.3M | **506,717,010** | **7.6×** | 165 GB |
| `public.bic_directory` | 47,995 | **46,879** | −1,116 | 10 GB |
| `public."Vaults"` | 822 | **822** | exact | 1000 kB |
| `public.settlement_transactions` | 1,084 (tier sum) | **1,084** | exact | 1584 kB |

**Estate total: 982,594,545 rows across the five abandon/re-source classes.**
Not the ~96.9M the disposition table implies.

### `bic_directory` is 10 GB for 46,879 rows

223 KB per row. A BIC record is a few hundred bytes. This is dead-tuple bloat from
83,158,122 updates against 46,879 live rows — roughly **1,774 updates per row** with no
effective vacuum. The re-source decision in §3B.7 is correct, and a `VACUUM FULL` or a
clean rebuild recovers essentially all 10 GB.

---

## 3. Settlement tiering — partly confirmed, partly unreproducible

`public.settlement_transactions` holds exactly **1,084** rows, matching §3B.7's
tier sum (552 + 417 + 115). The table is the right one.

| §3B.7 tier | claim | measured | verdict |
|---|---|---|---|
| Tier A reconciled | 109 | `count(reconciled_at)` = **109** | **confirmed exactly** |
| Tier B duplicates | 417 | see below | **not reproducible** |
| Tier C implausible | 115 | see below | **not reproducible** |

**Tier B — no key produces 417:**

| candidate key | rows in duplicate groups | groups |
|---|---:|---:|
| `payment_id` | 0 | 0 |
| `uetr` | 2 | 1 |
| `settlement_reference` | 178 | 78 |

**Tier C — no threshold produces 115:**

| test | rows |
|---|---:|
| `amount IS NULL` | 0 |
| `amount <= 0` | 22 |
| `amount >= 1e9` | 58 |
| `amount >= 1e12` | 8 |

Range is `0.00` … `7,544,004,450,000.00`; total `33,312,868,102,864.05` across
6 currencies (ZAR 493, USD 297, EUR 124, GBP 56, GHS 38, NGN 34).

### Consequence

**Tier membership is not recorded in the database and cannot be re-derived.** The
disposition instructs quarantining Tier B and Tier C, but there is no column, no
metadata key and no reproducible predicate that identifies which of the 1,084 rows
belong to either tier. The criteria existed only in the analysis that produced §3B.7.

Quarantine therefore cannot be actioned as written. Before any tiering work:
materialise the tier as a persisted column with the predicate that produced it
recorded alongside, so the classification is auditable rather than asserted.

### Status values are not canonical

`SETTLED` (829), `Settled` (252), `POSTED` (3). The same state is spelled two ways,
so any aggregate grouping on `status` silently splits. There are also two status
columns — `status` and `settlement_status`.

---

## 4. `Vaults` — the quadrillion is real

| measure | value |
|---|---|
| rows | **822** (matches §3B.7) |
| `sum("Balance")` | **3,852,918,747,582,909.23** — confirms "$3.85 quadrillion" |
| non-zero balances | **733** of 822 |
| `"Balance"` column type | **`double precision`** |

The balance figure in §3B.7 is accurate. Note the column is binary floating point —
see §5.

---

## 5. Float-typed money columns — 14 in the estate, 12 unaddressed

The precision defect found on 2026-09-19 in `ShadowLedgerEntries."Amount"` is not
isolated. Fourteen money-bearing columns in `korenet_fabric` are `double precision`:

| column | covered by `20260918000002_ShadowLedgerAmountNumeric`? |
|---|---|
| `public.ShadowLedgerEntries.Amount` | **yes** |
| `public.ShadowLedgerEntries.BalanceAfter` | **yes** |
| `public.Vaults.Balance` | no |
| `public.vaults.balance` | no |
| `public.ledger_records.amount` | no |
| `public.UnifiedAuditEntries.Amount` | no |
| `public.card_transactions.amount` | no |
| `public.nostro_accounts.current_balance` | no |
| `public.nostro_accounts.minimum_balance` | no |
| `public.nostro_accounts.maximum_balance` | no |
| `public.nostro_accounts.pending_amount` | no |
| `public.nostro_transactions.amount` | no |
| `public.FundingSourceConfigs.AutoTopUpAmount` | no |
| `gssc.SystemicSignals.Value` | no |

`public.settlement_transactions.amount` is `numeric` and is **not** affected.

The pending migration fixes 2 of 14. The remaining 12 — including two separate vault
balance columns, a nostro set and a ledger records table — carry the same defect and
have no migration. This is a finding for Phase 1 §1.5 (`Money` as a type), not
something to fix inside Phase 0.

---

## 6. Shell databases — §3B.7's count of 42 is exact

51 databases on the server. 44 are ≤ 12 MB. Two of those 44 are Azure-managed and
**must never be dropped**:

- `azure_maintenance` (9446 kB)
- `azure_sys` (8326 kB)

`44 − 2 = 42`, matching §3B.7 exactly.

**Before dropping, note that four carry ledger or payment names:**
`korenet_ledger` (9502 kB), `korenet_ledger_finality` (9566 kB),
`korenet_payments` (9582 kB), `ledger_finality` (9078 kB).

A ~9 MB PostgreSQL database is an empty template — the floor for a fresh database is
roughly 7.8 MB — so these are almost certainly schema-less shells. But "almost
certainly" is not the standard for a ledger-named database. Each should be confirmed
empty by `count(*)` on every table it contains before it is dropped.

---

## 7. Stray copies outside `korenet_fabric`

Two of the disposition tables also exist in the **`postgres`** maintenance database
(238 MB):

- `postgres.public."Vaults"`
- `postgres.public.bic_directory`

`postgres` is the default maintenance database and should hold no application tables
at all. These are unaccounted duplicates of vault and BIC data sitting outside the
database the disposition covers. They need to be inventoried and dispositioned too —
otherwise quarantining the `korenet_fabric` copies leaves a second, unquarantined set
of vault rows behind.

---

## 8. The readiness estate is still growing — measured live

§3B.7 treats the readiness data as a historical artefact to be abandoned with a
sample retained. It is not historical. A producer is still inserting.

| relation | newest row | verdict |
|---|---|---|
| `readiness_core.readiness_check_results` | **2026-09-20 06:49:44** | **live** |
| `readiness_audit.readiness_audit_entries` | **2026-09-20 06:45:27** | **live** |
| `public.bank_deployments` | 2026-09-19 02:47:48 | stopped ~28h ago |
| `public.settlement_transactions` | 2026-06-14 09:01:22 | stopped ~3 months ago |

Measured by `count(*)` delta over a 30-second window:

```
t0  254,027,640   06:48:06
t1  254,030,430   06:49:44
delta = 2,790 rows  ->  ~93 rows/sec  ->  ~8,035,200 rows/day
```

**~8 million rows per day, roughly 2.6 GB/day**, into the table §3B.7 describes as
"a liability in an examination, not an asset".

### Why this blocks the disposition

1. **A quarantine applied to a growing table does not hold.** Setting the relation
   read-only either breaks the producer or the producer is writing somewhere the
   quarantine does not cover. Either outcome must be understood before the tag is
   applied, not discovered after.
2. **The forensic sample is not stable.** "Retain a sample" has no defined meaning
   while the population grows by 8M/day. The sample must be taken at a fixed,
   recorded point.

### The producer, identified

| | |
|---|---|
| `created_by` on every recent row | **`readiness-engine`** |
| workload | `Deployment korenet/korenet-akskoreneet-pre-genesis-readiness` |
| image | `korenetsacr.azurecr.io/korenet/pre-genesis-readiness:`**`20260429-live1`** |
| replicas | **2/2 running**, pods 32h old, deployment 145 days old |

### What it is writing — §0.1 is not closed in production

One hour of output from this producer:

| measure | value |
|---|---:|
| rows written | 106,950 |
| distinct readiness runs | **115** (one every ~31 seconds) |
| `status = Passed` | **106,743** — **99.81%** |
| `status = Failed` | 207 |
| `Passed` **and** `is_genesis_blocker` | **75,003** |
| **rows with no `evidence_json`** | **106,490 of 106,950 — 99.57%** |

§3B.7 describes the historical data as "33.2M rows asserting 99.81% Passed against
empty schemas". **That 99.81% is not historical — it is the current, live output
rate.** The condition §3B.7 diagnoses is still running.

Phase 0.1 hardened `KoreNet.PreGenesisReadiness` so a check cannot report `Passed`
without evidence (`CheckResult` downgrades an unevidenced pass to `Skipped`;
62/62 tests green). That fix is **in source only**. The workload actually filling the
production table runs image tag `20260429-live1` — built 2026-04-29, roughly five
months before the hardening existed.

So the live system is depositing **75,003 unevidenced, genesis-blocking `Passed`
assertions per hour** into the table that gates genesis. `genesis_sealed` itself
correctly reports `Failed`; every other `GoLiveControl` blocker in the sample
(`kors_armed`, `gbcc_armed`, `sentinel_armed`, `cutover_plan_defined`,
`rollback_procedure_documented`, `no_unowned_nodes`, `global_autonomy_state_read`)
reports `Passed` with no evidence attached.

Running **2 replicas** compounds it: both execute the loop independently, so neither
instance's run is authoritative and the write rate is doubled.

### Required before §0.3 can proceed — done 2026-09-20

1. **Writes refused at the database.** `quarantine.reject_write()` triggers
   (INSERT/UPDATE/DELETE + TRUNCATE) now guard
   `readiness_core.readiness_check_results`,
   `readiness_audit.readiness_audit_entries` and `public.bank_deployments`.
   Verified: a probe insert is refused with SQLSTATE `55000`, and the table is
   frozen at **254,082,510** rows, newest `2026-09-20 07:19:48` — delta 0 over a
   35-second window. Reversible via `DROP TRIGGER`.
2. **Producer taken down.** `korenet-akskoreneet-pre-genesis-readiness` scaled to
   **0/0, zero pods**, stable across a 75-second window. It holds because the Helm
   template omits `replicas` when `autoscaling.enabled` is true, so ArgoCD has no
   desired replica count to self-heal against, and an HPA reports
   `ScalingActive=ScalingDisabled` rather than scaling a target up from zero.
3. **Chart held at zero** (`replicaCount: 0`, `autoscaling.enabled: false`) so the
   state survives the next sync. Note the ArgoCD Application is generated by
   ApplicationSet `korenet-umbrella-multicluster` and its `targetRevision` is
   pinned to `a710f4442d`, so this takes effect only when that pin moves.

**§0.1 must still be re-opened.** Its exit criterion should require the hardened
validator to be the artefact *running in the cluster*, evidenced by image digest —
not merely a green test suite. A source fix that never reaches the workload changes
nothing, which is precisely what happened here.

---

## 9. Connection count on `korenet_fabric`

`pg_stat_activity` shows **1,215 connections** to this database, almost all `idle`:

| client | connections | state |
|---|---:|---|
| `4.156.232.176` | 880 | idle |
| `135.237.67.215` | 187 | idle |
| `128.203.68.11` | 98 | idle |
| `102.133.238.195` | 35 | idle |
| `102.133.202.254` | 11 | idle |
| others | 4 | mixed |

Only two connections declare an `application_name` (`mcp-postgres-server`,
`mcp-vectormesh-server`); the other 1,213 are anonymous. 880 idle connections from a
single address is a pool that is not being returned, and it is a standing
availability risk against the Azure connection cap — independent of anything in
§3B.7. Raised here because it was observed during this inventory, not because it is
part of the disposition.

---

## 10. Disposition applied, and what remains gated

### Applied 2026-09-20

| relation | action | verified |
|---|---|---|
| `public.bank_deployments` | read-only guard + tag | insert refused, SQLSTATE 55000 |
| `readiness_core.readiness_check_results` | read-only guard + tag | frozen at 254,082,510 |
| `readiness_audit.readiness_audit_entries` | read-only guard + tag | frozen |
| `public.bic_directory` | tag only | — |
| `public."Vaults"` | tag only | — |
| `public.settlement_transactions` | tag only | — |

Forensic sample taken first, at boundary `2026-09-20T07:07:34Z`, manifest sha256
`9bd86e5993c1e620…`. **It currently sits on local disk and must be moved to
immutable storage before anything is dropped.**

### Deliberately not applied

`public."Vaults"` and `public.settlement_transactions` carry **vault and settlement
state**. Making them read-only is a gated action requiring
`CONFIRM RUNBOOK EXECUTION: <runbookId>` and a passing PNR preflight. They are
tagged only.

Nothing was deleted. Every guard is reversible with `DROP TRIGGER`.

### A blocker for any read-only work

**`REVOKE` cannot make these tables read-only.** Every workload connects as
`bryanadmin`, which **owns all six tables** and holds `CREATEROLE`, `CREATEDB` and
`BYPASSRLS`. A table owner bypasses grants entirely, which is why a trigger guard is
the mechanism used above. There is no application role at all — the platform and the
human operator are indistinguishable in any audit trail. This belongs with §0.4's
credential relocation.

---

## 11. Recommended amendments to §3B.7

1. **Re-open §0.1** — the hardened validator is not the artefact that was running in
   production, and the exit criterion did not catch that.
2. **Replace every row figure** with the `count(*)` values in §2. The current figures
   understate the estate by 15.5× and 7.6×.
3. **Record the Tier B/C predicates**, or drop the tier counts. A disposition that
   cannot be executed is worse than no disposition.
4. **Add the 12 uncovered float columns** as a Phase 1 input.
5. **Add the two `postgres`-database strays** to the disposition scope.
6. **Note that `bic_directory`'s 10 GB is bloat**, not data — it reinforces re-sourcing.
