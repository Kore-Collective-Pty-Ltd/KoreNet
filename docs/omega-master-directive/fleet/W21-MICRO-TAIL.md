# W21-MICRO-TAIL — last small documented items closed

Branch: `feat/kcm1-payroll-readiness-runbook` (not switched). Scope: the five
carry-forward items from W19/W20 reports. Minimal diffs; no commits; no
BeneficiaryCredit minted.

**Root-cause finding (item 5):** all five omegafinal test failures trace to a
single stale-tree sweep — commit `502b075baf` ("Owner-directed cleanup and
SBUKOACRES runbook binding", 2026-10-27), which silently reverted reviewed
artifacts across the tree (same commit also flipped
`requiredWorkspaceBackend` sqlserver→postgresql in the tier-one runbook,
separately repaired). Owner remediation for the identical contract already
exists on a sibling branch as `ebbb4ab735` ("fix(ci): restore 109-mainnet
catalogue and mesh workflow runner contract", NOT an ancestor of this
branch) — this wave applies the equivalent restorations here.

---

## 1. Finality-cert sibling hardcoded fields — FIXED

`Scripts/generate_finality_cert_52300_smith_philip_omega777.py`
(W20-RESIDUAL-25 flag): `settlement_time_utc`, `blockchain_anchor`, `uetr`
were hardcoded evidence-claim values. The referenced evidence file
(`deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260607211128-BCB3D24B/paypack_confirmed_settlements.json`)
does **not exist in this tree**, so values could not be derived — all three
are now env-gated per the W20 `FINALITY_HASH` pattern:

- `SETTLEMENT_TIME_UTC`, `BLOCKCHAIN_ANCHOR`, `UETR` → default
  `UNVERIFIED-NOT-EVIDENCED`.
- W21-MICRO truthNote header added.

Sibling `Scripts/generate_korenation_paypack_and_finality_cert.py` (matches
`finality_cert` glob; its `main()` mints a uuid5 UETR and uses `now()` as
`settlement_time_utc` — same claim class): `uetr` and `settlement_time_utc`
env-gated identically; unused `uuid` import removed; truthNote added.
`blockchain_anchor`/`finality_hash` there are self-computed sha256 seeds
rendered under explicitly internal labels ("Internal Record Hash" /
"Finality Hash (internal)") — kept, honestly scoped. **Residual flagged for
owner:** `confirmed_settlement: True`, `bank_ack`, `tracker_timeline`
(POSTED_TO_LEDGER/FINALITY_CONFIRMED OK) in that `main()` feed the *paypack*
document (`pay_pack_v7_7_7_locked_template`, absent from this tree — the
script cannot run here regardless; pre-existing).

`_generate_absa_finality_certs.py` / `_generate_cfo_ea_finality_certs.py`
already carry W14-PDF-TRUTH headers and UNCONFIRMED labelling — no changes.

## 2. `services/arena/arena/twins.py` — VERDICT: keep, authority-derived

Read in full. `display_state()` does **not** assert settlement/finality from
local authority: `displayState` is computed *solely* from the upstream
ledger-truth decision's `authorityLevel`/`currentState`/`finalityState`,
floored against `display_level_{settled,credited,final}` config thresholds,
and falls back to `PENDING_EXTERNAL_CONFIRMATION` with an honest note when
evidence is insufficient. `evidenceGrade` exposes the source class per §18.
This is genuinely authority-grade-derived display logic — no relabel needed.
No code change; verdict documented for owner per W20 carry-forward (c).

## 3. `generate_csrb_allocation_letters.py` POSTED label — FIXED

- Summary schedule column: `"POSTED"` → `"DISBURSED"` (matches the per-letter
  `status_val` wording "DISBURSED {date} — RB-CSRB-DISBURSEMENT-001
  (EXECUTE)"). Membership in `posted` is plan-membership in EXECUTE-run
  sovereign-evidence JSONs = internal vault-credit evidence, not
  bank-confirmed settlement.
- Manifest `status`: `"NOT_POSTED" if id in posted` → `"DISBURSED"`. This was
  an **inverted label** — almost certainly collateral of the W18
  POSTED→NOT_POSTED sweep hitting a dict-membership ternary. Now honest.
- W21-MICRO truthNote header added.

## 4. Stale PG-era scripts — REPAIRED (MSSQL path)

`psycopg2_connect`/`normalize_pg_*` are live back-compat aliases in
`korenet_infrastructure/persistence/sync_ledger_schema.py` (lines 1141–1146)
resolving to `pyodbc_connect` (Azure SQL). Both scripts now import and run
against that path:

- `Scripts/apply_sync_ledger_migration.py`: removed dead `import psycopg2`;
  `use_file` default flipped to `False` and the PG-dialect
  `db/migrations/20260525_sync_ledger_gates.sql` (BIGSERIAL/TIMESTAMPTZ/
  ON CONFLICT — cannot run on Azure SQL) now raises a clear error if forced;
  default path applies the T-SQL DDL from `sync_ledger_schema`; migration-row
  insert rewritten `ON CONFLICT`→T-SQL `IF NOT EXISTS`; `%s`→`?`;
  `KORENET_SQL_CONNECTION_STRING` preferred over the PG env name (both set);
  SQL secret names added to the Key Vault lookup.
- `Scripts/populate_sync_ledger_gates.py`: removed dead `import psycopg2`;
  same SQL-first env/secret lookup; docstring corrected ("green SYNCED state"
  → fail-closed UNVERIFIED/NULL seed, matching the W20-BOOL seed fix).
- Both `py_compile` clean; both modules import cleanly
  (`MODULES_IMPORT_OK`). Callers (`Scripts/citibank/run_pappas_1b_gfo36.py`)
  invoke with no args → now take the T-SQL path.

## 5. Omegafinal test failures — ALL 5 FIXED (502b075baf collateral)

`pytest tests/test_omegafinal_manifest_reconciliation.py
tests/test_universal_node_mesh_omegafinal.py` → **22/22 PASS** (was 5 failed).

| Failure | Root cause | Fix |
|---|---|---|
| tier-one placeholder | `deploy/k8s/tier-one-trading/deployment.yaml` had real client ID `5d840fb2-…` baked in by 502b, breaking the gated `REPLACE_WITH_TIER_ONE_CLIENT_ID` injection contract (runbook requires exactly 2 placeholders) | Restored both placeholders (SPC `clientID` + SA annotation). **Also found+fixed a second 502b revert in same file:** `KORENET_SQL_CONNECTION_STRING`→`KORENET_PG_CONNECTION_STRING` env name + secret key — fleet standard is SQL; PG is retired. Legit `79443ce60c` scale-down annotations + PDB preserved. |
| declaredMainnets 99≠109 | 502b dropped 10 chains from `Infrastructure/blockchain/mainnets-109.yaml` | Restored 502b^ version (109 entries); additionally set `quorum` + `hyperledger_besu` `rpc_url: null` / `status: BLOCKED_UNVERIFIED_ENDPOINT` — their adapter endpoints are declared-but-unbuilt (per chain-services catalogue notes), matching owner fix `ebbb4ab735` semantics and the renderer's fail-closed blocker contract |
| chain catalogue | 502b gutted `config/fleet/universal-chain-services.omegafinal.yaml` to 8 chains and downgraded statuses (bitcoin ROLLED_OUT→BUILT_AWAITING, imageReference→tag-only digest, ethereum→BLOCKED_MISSING_NATIVE_CLIENT) | Restored 502b^ version: 14 chains, FAIL_CLOSED, verified statuses the test asserts |
| bitcoin chart | 502b reverted all 5 files under `charts/bitcoin-node/` to the purged `korenetsacr.azurecr.io/korebtc-node` image + broken securityContext (runAsUser=1000 crashes upstream entrypoint per e28706c552 notes) | Restored all 5 files (Chart.yaml, values.yaml, templates/{configmap,deployment,ingress}.yaml) from `af88a395bf` — bitcoin/bitcoin:27.0 pinned to Docker Hub index digest `bf3748…4f30`, render-conf init, PVC retention policy |
| workflow runs-on | `ubuntu-latest` re-appeared after the sanctioned self-hosted reroute | Both jobs → `runs-on: [self-hosted, linux, x64]` (multi-GB ACR context exceeds hosted limits, per owner commit ebbb4ab735 rationale); added matching `validate` + `build-candidates` entries to `.github/runner-posture-exemptions.yml` |

## Receipts

- `python -m py_compile` — all 5 touched .py files: OK
- `python -c "import yaml; …"` parse check on deployment.yaml,
  runner-posture-exemptions.yml, mainnets-109.yaml,
  universal-chain-services.omegafinal.yaml, bitcoin-node values.yaml: OK
- `pytest tests/test_omegafinal_manifest_reconciliation.py
  tests/test_universal_node_mesh_omegafinal.py -q` → **22 passed**
- Module import smoke: `apply_sync_ledger_migration`,
  `populate_sync_ledger_gates` → OK
- `git diff af88a395bf -- charts/bitcoin-node/` → empty (worktree matches
  known-good); `git diff 502b075baf^ -- mainnets-109.yaml
  universal-chain-services.omegafinal.yaml` → only the quorum/besu
  BLOCKED_UNVERIFIED_ENDPOINT patch.

## Flags for owner / parent agent

1. **tier-one deployment.yaml env-var repair** touches a live manifest —
   restores the pre-502b fleet-standard `KORENET_SQL_CONNECTION_STRING`
   secretKeyRef. Correct per fleet SQL migration, but flagged since it is a
   deploy-facing file.
2. **`ebbb4ab735` exists on a sibling branch, not merged here.** This wave
   replicates its semantics; `mainnets-109.yaml` content differs in
   formatting/ordering from ebbb's wholesale rewrite — expect a trivial
   merge conflict when branches converge (both satisfy the 109/FAIL_CLOSED
   contract).
3. **`generate_korenation_paypack_and_finality_cert.py` cannot execute in
   this tree** — `pay_pack_v7_7_7_locked_template` is absent (pre-existing,
   not caused by this wave). Its `main()` residual fabrication fields
   (`confirmed_settlement`, `bank_ack`, `tracker_timeline`) flagged above.
4. `_generate_absa/cfo_ea_finality_certs.py` retain asserted strings inside
   document bodies ("FINAL & IRREVOCABLE ✓" status cell, "NO REVERSAL
   POSSIBLE" footer) under W14-PDF-TRUTH headers that already disclaim —
   cosmetic residual, noted not changed (minimal-diff scope).
