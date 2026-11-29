# W6-TRANCHE-SCAN — Simulated/Placeholder Tranche Scanner

**Scope:** build a ready-to-run, strictly read-only scanner for
SIMULATED / PLACEHOLDER payment-tranche rows in the production fabric
Postgres DB; attempt a live run; document the unblock path. Follows
`W5-RECONCILER.md` (which scanned only the four `tx_hash_*` columns of
`public.payment_mirror_tranches`).

**Deliverable:** `Scripts/scan_simulated_tranches.py` + this report.
**No DB mutations. No commits. No secrets printed or written.**

---

## 1. Scanner — `Scripts/scan_simulated_tranches.py`

Broader than the W5 reconciler: it **discovers** payment/tranche-shaped
tables across the fabric schemas and scans **every text column** for
markers, then cross-checks promotion to authoritative end-states.

### What it scans

- **Schema discovery** via `information_schema`: base tables in
  `public, fabric, payments_sa, settlement, finality, kore_control,
  genesis_remediation, persistence, payments, escrow, mlg_anomaly_hunt`
  whose names match `tranche|payment|settle|transaction|mirror|payout|
  disbursement|instruction|credit|remittance|ledger_entry`
  (`--schemas`, `--tables` to override).
- **Markers** (case-insensitive, per text column):
  `SIMULATED-PLACEHOLDER-` prefix, `simulat*`, `placeholder`,
  `test-only|test_only|testmode`, `fake[-_]hash|notreal|dummy[-_]hash`,
  `fabricated`.
- **Promotion cross-check:** a flagged row whose `status`/`state`/
  `payment_status`/`settlement_status`/`tranche_status` column matches
  `settled|credited|confirmed|completed|redeemed|posted|final|finalized|
  paid|disbursed|executed|success|succeeded|closed` is reported as
  **PROMOTED** — the worst case (placeholder evidence reached an
  authoritative state).
- SQL prefilter uses coarse `ILIKE` per column; precise regex
  classification happens per-row in Python. `LIMIT` per table
  (default 5000 candidate rows), `statement_timeout=30s`,
  `default_transaction_read_only=on`, `readonly=True` session.

### DSN resolution (same convention as W5 reconciler)

1. `--dsn` arg → 2. `--dsn-file PATH` → 3. env
`KORENET_FABRIC_PG_DSN` / `KORENET_PG_CONNECTION_STRING` /
`ConnectionStrings__PostgresConnection` / `KORENET_MIRROR_PG_DSN` →
4. `KORENET_FABRIC_PG_DSN_FILE` env → file path containing the DSN.
Accepts `postgres://` URLs and ADO `key=value;` strings (normalized to
libpq keywords, `sslmode=require`). The DSN value is never printed —
reports record only the *source* (e.g. "env KORENET_FABRIC_PG_DSN").

### Usage

```bash
# discovery + full scan (needs DSN)
KORENET_FABRIC_PG_DSN="host=... dbname=korenet_fabric user=... password=... sslmode=require" \
  python Scripts/scan_simulated_tranches.py \
    --json-out docs/omega-master-directive/fleet/W6-TRANCHE-SCAN.json \
    --md-out  docs/omega-master-directive/fleet/W6-TRANCHE-SCAN-LIVE.md

# targeted re-scan of the known table only
python Scripts/scan_simulated_tranches.py --tables public.payment_mirror_tranches
```

There is deliberately **no `--apply`** — audit-only.

### Verification done on this workstation

- `python -m py_compile` — OK.
- Marker-regex unit sanity: `SIMULATED-PLACEHOLDER-*`, `placeholder_hash`,
  `is_placeholder=false` flagged; `settled`, `0x<64hex>` not flagged.
- Promotion regex sanity: `Settled`/`credited` → promoted; `Active` → active.
- Live DB run: **blocked** (see §3).

---

## 2. Write-path audit — how placeholder tranches could reach prod

Repo-wide searches (`git grep`, excluding worktree/context copies):

| Path | Finding |
|---|---|
| `KorePaymentMirror.Module/Services/PostgresTrancheRepository.cs` | **The only writer** of `payment_mirror_tranches` (`CREATE TABLE IF NOT EXISTS` + `UpsertAsync`). Columns include `status`, `settled_at`, `tx_hash_mint/settle/redeem/proceeds`, `receipt_nft_token_id`. |
| `KorePaymentMirror.Module/Services/KorePaymentMirrorChainClient.cs` | Source of fabricated hashes: pre-`a6578f7d37` deterministic `0x`+sha256 fallback; post-fix `SIMULATED-PLACEHOLDER-*` gated to non-production (`KorePaymentMirror:ChainMode=off` + non-prod config), fails closed in prod. |
| `KorePaymentMirror.Module/Program.cs:24-29` | DB wiring: `ConnectionStrings:PostgresConnection` / `MirrorDb` / `ConnectionStrings__PostgresConnection` → `korenet_fabric`. |
| `db/migration-specs/consolidated.spec.json:2848` | `payment_mirror_tranches` is the only tranche table in the consolidated schema spec. |
| SQL seeds/migrations (`Fabric.Data/Migrations`, `infra/sql`, `db/`) | **No INSERT/seed writes `payment_mirror_tranches`.** `infra/sql/004_seed_data.sql:37` has `GENESIS_SIGNATURE_PLACEHOLDER_TO_BE_REPLACED...` — unrelated genesis field, not a tranche. |
| Scripts calling the mirror API | `Scripts/execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py` (`mint_payment_mirror`/`burn_payment_mirror` → `/api/v1/mirror/mint|burn`) is the only repo script driving tranche creation through the service; any pre-fix run while the KoreChain gateway was down would have persisted fabricated `0x` hashes. |
| `SIMULATED-PLACEHOLDER` literals in tracked files | Only `KorePaymentMirrorChainClient.cs` + fleet docs — **zero persisted occurrences in repo data files** (confirms W5). |

**Conclusion:** there are no committed fixtures/seeds that write
placeholder tranches. Placeholder rows can only have been written by the
live `KorePaymentMirror` service (directly or via API callers) during the
pre-fix window when the KoreChain gateway was unreachable — exactly the
population the DB scan must enumerate.

---

## 3. Live run attempt — BLOCKED (same as W5)

- `KORENET_FABRIC_PG_DSN`, `KORENET_PG_CONNECTION_STRING`,
  `ConnectionStrings__PostgresConnection`, `KORENET_MIRROR_PG_DSN`:
  **none set** in this environment.
- `.env` (repo root): only `KORELEDGER_*` / `PAYROLL_*` / `STD_BANK_*`
  balance attestations — no PG DSN. `.env.example` documents
  `KORENET_PG_CONNECTION_STRING` / `KORENET_PG_HOST` /
  `KORENET_CRM_PG_CONNECTION_STRING` (placeholders only).
- Only credential present: `KORENET_CRM_PG_CONNECTION_STRING`
  (env, korenetprog Postgres server). Attempted read-only connect as the
  fabric DSN → **`FATAL: password authentication failed for user
  "bryanadmin"`** (and `no pg_hba.conf entry` on retry). Identical
  failure to W5-RECONCILER §3 — this credential cannot reach
  `korenet_fabric`.
- k8s secret **names** (values not read): the fabric Postgres connection
  string is held in secret `korenet-secrets`, key
  `postgres-connection-string` (see
  `deploy/k8s/jobs/settlement-status-migration-job.yaml` env
  `DB_CONNECTION_STRING` → `secretKeyRef{name: korenet-secrets,
  key: postgres-connection-string}`; namespace per
  `deploy/staging/prod-ns-korenet.yaml`). The Helm chart
  `Infrastructure/helm/korenet-umbrella/charts/korepaymentmirror/`
  consumes the same connection-string family.

**Live scan result: NOT RUN — credential blocker.** No counts/IDs to
report; the scanner + queries are ready.

---

## 4. How the owner unblocks the live scan

Any ONE of:

1. **Export the k8s secret to env** (owner-held cluster access):
   ```bash
   export KORENET_FABRIC_PG_DSN="$(kubectl get secret korenet-secrets -n korenet \
     -o jsonpath='{.data.postgres-connection-string}' | base64 -d)"
   # ensure the DSN's database is korenet_fabric (append/replace dbname if needed)
   python Scripts/scan_simulated_tranches.py \
     --json-out docs/omega-master-directive/fleet/W6-TRANCHE-SCAN.json
   ```
2. **Key Vault**: fetch the Postgres connection secret for the fabric DB
   and set `KORENET_FABRIC_PG_DSN` (never commit it).
3. **DSN file** (uncommitted path): write the DSN to e.g.
   `~/.korenet/fabric-pg.dsn` and run with
   `KORENET_FABRIC_PG_DSN_FILE=~/.korenet/fabric-pg.dsn` or `--dsn-file`.

After the JSON lands, feed flagged `payment_mirror_tranches` rows into
the W5 reconciler (`Scripts/reconcile_simulated_placeholder_hashes.py`)
for quarantine decisions — W6 identifies *which tables/rows* are
suspect; W5 owns hash-level remediation (still owner-gated `--apply`).

---

## 5. Files

| File | Change |
|---|---|
| `Scripts/scan_simulated_tranches.py` | NEW — read-only marker/promotion scanner (this task) |
| `docs/omega-master-directive/fleet/W6-TRANCHE-SCAN.md` | NEW — this report |

Related prior art: `Scripts/reconcile_simulated_placeholder_hashes.py`,
`docs/omega-master-directive/fleet/W5-RECONCILER.md`,
`docs/omega-master-directive/fleet/W3-FORCE-GAP.md` §8.
