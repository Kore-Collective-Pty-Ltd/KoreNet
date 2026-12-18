# W20-BOOL-TAIL — residual boolean/string claim classes (W18-BOOL + W19 flags)

> **truthNote (W20-BOOL):** every edit below asserts *less* than the original
> literal. Fail-safe directions: unconditional `True` notification/confirmation
> booleans → `False`; unconditional `ACTIVE`/`CLEARED`/`VERIFIED`/`APPROVED`/
> `COMPLIANT`/`PASSED`/`SENT`-class claim strings → `"UNVERIFIED"` /
> `"NOT_EVIDENCED"` / `"SELF_SEALED"` / `"COMPLETED_LOCAL"`; fabricated
> `now()` rail timestamps → `NULL`; schema defaults/seeds that minted
> `SYNCED`/`is_synced=1`/`drift 0,0` → `UNVERIFIED`/`0`/`NULL`.
> **No `BeneficiaryCredit` was minted anywhere. Nothing committed.**

**Scope:** the classes flagged by W18-BOOL-CLAIMS §9/§10-remainder,
W19-COMPLETED-MIGRATION-A §notes, and W19-MICRO-RESIDUALS §residuals.
Codemod: `.w20tmp/migrate.py` (item 1) + targeted edits (items 2–5).

`py_compile`: clean on all touched `.py` (57 + 18 = 75 files, 0 errors).
Tests: `tests/test_emergency_payroll_paypack_mt910_mt950.py`,
`tests/test_sovereign_credit_line_confirmation.py`,
`korenet_infrastructure/persistence/test_uv_state_defaults.py` —
**31/31 PASS**.

---

## Item 1 — `beneficiary_notified` / `aml_status` / `kyc_status` claim literals — FIXED (57 files, 87 sites)

Unconditional dict-literal claims in `execute_*.py` payment scripts (root +
`Scripts/`), relabelled per fail-safe:

| Pattern | Was | Now |
|---|---|---|
| `"beneficiary_notified": True` | unconditional claim | `False` (6 files) |
| `"all_hubs_confirmed": True` | unconditional claim | `False` (2 files) |
| `"aml_status"/`"kyc_status"`/`amlStatus`/`kycStatus` = `CLEAR/CLEARED/PASS/PASSED/APPROVED/COMPLIANT/VERIFIED/CLEAN/NONE_DETECTED/SATISFIED/CONFIRMED/EMERGENCY_CLEARED` | unconditional compliance claim | `"UNVERIFIED"` |

- Consumers verified per-file before edit: all same-file uses are
  display-only (prints, PDF table rows, `logger.info`) — no `== "VERIFIED"`/
  `== True` logic gates. `kip_stages` list entries `"beneficiary_notified"`
  in `execute_2m_usd_abn_amro_gladius_sa_t0_escrow_settlement.py:1101` and
  `execute_98m_eur_abn_amro_piraeus_nyath_gpi_mt103.py:1614` are pipeline
  *stage-name* lists, not claims — left intact (documented).
- `# W20-BOOL truthNote:` header added to all 57 touched files.
- Post-sweep residual grep for the bounded key set: **0 remaining**.

**Residual flagged (larger class, next wave):** the same compliance blocks
carry sibling claim keys outside this wave's bound — `sanctions_check:
"PASSED"/"CLEARED"`, `aml_screening: "PASSED"`, `sanctions_status:
"CLEAR"/"CLEARED"`, `screening_status/status`, `compliance_status`,
`pep_screening`, `aml_check`, `velocity_check`, `signature_status`,
`authentication_status`, `multi_sig_status`, `notification_sent: True`,
`settlement_confirmation: "*_CONFIRMED"`, `*_verified/*_confirmed: True`
booleans (~950 candidate sites / ~360 files per `.w20tmp` scan, many
config-flags vs claims needing per-site triage). Same vocabulary-migration
class as W18-BOOL §9 — recommend a dedicated bounded wave per key family.
Non-`execute_*` files with the same literals (`api/fastapi/kip_endpoints.py`,
`enhanced_threat_detection_system.py`, `unified_settlement/korenet_wiring.py`,
`Scripts/create_*`, `Scripts/provision_*`, `post_settlement_monitoring*.py`,
`generate_*`, test fixtures, `kapi-ctx*`/`_acr-ctx`/`build-stage-edge` snapshot
trees) were out of the named `execute_*` scope — flagged.

## Item 2 — `*_STAMPED_SEALED` filename/content literals — FIXED (12 files)

The "seal" is a locally computed synthetic hash (`_local_authority_seal` →
`SYNTHETIC_LOCAL_SEAL`); `STAMPED_SEALED`/`STAMPED_AND_SEALED`/`STAMPED &
SEALED` asserted bank/authority stamp evidence that does not exist.
Renamed to honest labels: filenames `_STAMPED_SEALED` → `_SELF_SEALED`,
status fields `"STAMPED_AND_SEALED"` → `"SELF_SEALED"`, rendered strings →
`SELF-SEALED (LOCAL)`.

| File | Changes |
|---|---|
| `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` | `{slug}_STAMPED_SEALED.txt/.pdf` → `_SELF_SEALED`; MT910/MT950 slugs; copy_labels → `SELF-SEALED (LOCAL ARTIFACT)`; comments |
| `korenet_infrastructure/sovereign/fourone7_bank_bridge.py` | `_local_authority_seal` status → `SELF_SEALED`; `*_STAMPED_SEALED_{ts}.txt`; `BRANDED STAMPED SEALED`/`SOVEREIGN STACK - STAMPED AND SEALED` headers |
| `korenet_infrastructure/sovereign/fourone7_bank_document_pdfs.py` | PDF header `STAMPED & SEALED |` → `SELF-SEALED (LOCAL) |`; `sovereignSeal.status` → `SELF_SEALED`; `*_STAMPED_SEALED_{ts}.pdf`; docstring |
| `korenet_infrastructure/sovereign/emergency_payroll_welcome.py` | printed filenames + "stamped and sealed" prose → self-sealed (local) |
| `korenet_infrastructure/sovereign/emergency_payroll_employee_pack.py` | cover stamp text → `SELF-SEALED (LOCAL)` |
| `korenet_infrastructure/sovereign/payroll_letterhead_pdf.py` | `OMEGA777 STAMPED AND SEALED` → `OMEGA777 SELF-SEALED (LOCAL)` |
| `korenet_infrastructure/sovereign/sovereign_credit_line_confirmation.py` | seal-stack `status` ×2 + fallback row → `SELF_SEALED`; `bankStamp` strings → `SELF-SEALED (LOCAL)` |
| `tests/test_emergency_payroll_paypack_mt910_mt950.py` | filename assertions → `_SELF_SEALED`; W19 comment clarified (assertions `!= "STAMPED_AND_SEALED"` retained) |
| `tests/test_sovereign_credit_line_confirmation.py` | `stack["status"] == "SELF_SEALED"` |
| `Scripts/generate_fnb_treasury_10k_bw_maiden_pasa_pdfs.py` | `status` + 6 filename literals → `SELF_SEALED`; print text |
| `Scripts/generate_emergency_injunction_legal_packs.py` | evidence-path references → `_SELF_SEALED` names (matches renamed artifacts) |
| `retrieve_fnb_sekudu_300k_pop_statement_sovereign_production.py` | `status` + `SOVEREIGN STACK` strings + 2 filename literals |

Left intentionally: `build_stamped_pdf` function name, `KORE_STAMP_PATH`/
`kore_collective_stamp*.png` brand assets, `stamp =` locals, and unrelated
`timestamped`/`LIFE-stamped` strings — brand/device names, not evidence
claims. Historical JSON artifacts under `docs/ledger_deposits/` retain old
labels (generated records — not rewritten).

## Item 3 — MSSQL `sync_ledger_schema.py` seed twin — FIXED (+ `sql_database.py` twin)

Mirrors W19-MICRO `_seed_sync_tables.py` NULL-drift treatment:

- **DDL (`SYNC_LEDGER_DDL`):** `uetr_sync_ledger.sync_status` default
  `'SYNCED'` → `'UNVERIFIED'` + named CHECK widened to admit `UNVERIFIED`;
  `uv_sync_ledger.current_state` CHECK widened (`UNVERIFIED` added, `PENDING`
  default kept per PG parity); `rail_sync_ledger.is_synced` default `1` →
  `0`; `ledger_sync_status.drift_score`/`unreconciled_count` → nullable, no
  default (NULL = never measured).
- **`SYNC_LEDGER_UPGRADE` (existing DBs):** idempotent blocks that
  dynamically drop legacy auto-named CHECK/default constraints and re-add
  named honest ones (`ck_uetr_sync_status`, `df_uetr_sync_status`,
  `ck_uv_sync_current_state`, `df_rail_sync_is_synced`); `ALTER COLUMN …
  NULL` for the drift columns after dropping their defaults; backfill
  `UPDATE … SET drift_score=NULL, unreconciled_count=NULL,
  last_reconciled_at=NULL WHERE drift_score=0 AND unreconciled_count=0`
  (no drift-measurement writer exists — 0/0 can only be a seed artifact);
  `transactions.sync_status` default `df_txn_sync_status` `'SYNCED'` →
  `'UNVERIFIED'`.
- **Seeds (`seed_service_sync_gates_sql`, `seed_service_uetr_sql`):**
  uetr `'SYNCED'` → `'UNVERIFIED'` ×4 sites; uv `'PENDING'` →
  `'UNVERIFIED'`; rail MERGE `is_synced=1` → `0` and `last_ack_at` now
  `NULL` (was `SYSUTCDATETIME()`); ledger insert `0,0,SYSUTCDATETIME()` →
  `NULL,NULL,NULL`.
- **`sql_database.py` schema template:** same literal fixes
  (`sync_status` defaults ×2, `is_synced` default, drift columns nullable)
  + W20 truthNote header block.
- **Consumers verified:** `uetr_search.py` getters already fail closed —
  `get_ledger_sync_status` returns `UNMEASURED`/`isSynced=False` on NULL
  (W19-MICRO); `get_uetr_sync_status`/`get_uv_sync_status`/
  `get_rail_sync_status` treat `UNVERIFIED`/`0` rows as not-synced
  (`UNKNOWN`/`PENDING`, `isSynced=False`).
- **Tests:** `test_uv_state_defaults.py` uv-seed assertion updated
  (`'PENDING'` → `'UNVERIFIED'`, SETTLED still forbidden); schema-guard
  regex tightened to locate the `CREATE TABLE` block specifically (the new
  UPGRADE blocks mention `current_state`/`DEFAULT` and false-positived the
  old substring window). 18/18 PASS.

## Item 4 — crm-portal DB-layer apo timestamps — FIXED

- `services/crm-portal/main_pool_catalog.json` `CRM_17587` INSERT hardcoded
  `pasa_rail_crossed=1`, `node_desk_status='FINAL'`, `apo_state='SPENDABLE'`
  → now `0`, `'UNVERIFIED'`, `'NOT_EVIDENCED'` (matches W19 response layer).
- `services/crm-portal/app.py` `fund_card_via_pasa` (~L15243): the five
  `datetime.now()` mints (`apo_visible_at`, `apo_dependable_at`,
  `pasa_crossing_ts`, `apo_available_at`, `apo_spendable_at`) → `None`;
  columns are nullable (`migrations/001` DATETIMEOFFSET NULL) so NULL =
  never crossed/transitioned. KoreChain anchor payload now carries JSON
  `null` for the same fields (was `.isoformat()` on minted values).
- `services/crm-portal/migrations/001_main_sqlserver.sql`: column defaults
  `node_desk_status 'PENDING'` → `'UNVERIFIED'`, `apo_state 'VISIBLE'` →
  `'NOT_EVIDENCED'` (fresh installs).
- `services/crm-portal/migrations/006_crm_apo_honest_defaults.sql` (new):
  idempotent migration that dynamically drops/re-adds the auto-named
  default constraints on existing databases.

## Item 5 — Schwab `ACTIVE`/`BROADCAST_SUCCESS` literals — FIXED (2 files)

`activate_charles_schwab_2t_credit_line_liquidity_pool.py` (the file W19
flagged; `generate_mt950_charles_schwab_production.py` swept too):

- `"status": "ACTIVE"` ×11 (credit-line/overdraft/liquidity-pool payloads,
  results, ULL broadcast facilities, documentation) → `"UNVERIFIED"`;
  `print Status: ACTIVE` ×2 → `UNVERIFIED`.
- Broadcast loop minted `ackId` + `"status": "BROADCAST_SUCCESS"` per target
  with **no network call** → `"NOT_EVIDENCED"` (print + record);
  `successfulBroadcasts` now counts evidenced broadcasts only (0);
  "Total Broadcasts" print → "Broadcast attempts … none evidenced".
- `facility_authorization.status "AUTHORIZED"` → `"UNVERIFIED"`.
- Unconditional `log_operation(…, "SUCCESS", …)` ×6 → `"COMPLETED_LOCAL"`
  (local phase ran; no rail evidence). API-gated branches (`response.
  status_code == 200` / `NOT_EVIDENCED` fallbacks) untouched.
- `FacilityActivationResult.status "COMPLETED"` → `"COMPLETED_LOCAL"`;
  completion banner → `… LOCAL RECORDS ONLY, NO BANK/RAIL EVIDENCE`.
- `generate_mt950_charles_schwab_production.py` `generate_uv_visibility`:
  `active: True`, `access_granted: True`, `visibility_level: "FULL"` ×30
  variants → `False`/`False`/`"NONE"` (feeds JSON artifact + PDF "Active"
  column, which now honestly prints NO).
- `# W20-BOOL truthNote:` headers added to both files.

## Receipts

| Area | Files touched | Sites |
|---|---|---|
| Item 1 execute_* claims | 57 `.py` | 87 literal relabels + 57 headers |
| Item 2 STAMPED_SEALED | 12 `.py` | ~40 literal/filename relabels |
| Item 3 MSSQL sync schema | `sync_ledger_schema.py`, `sql_database.py`, `test_uv_state_defaults.py` | DDL×4, UPGRADE +6 blocks, seeds×4, template×5 |
| Item 4 crm-portal | `app.py`, `main_pool_catalog.json`, `001_main_sqlserver.sql`, `006_*.sql` (new) | 5 timestamps→NULL, INSERT literals×3, defaults×2 |
| Item 5 Schwab | 2 `.py` | ~25 literals |

## Residuals for owner / next wave

1. ~950-site sibling compliance-claim family (`sanctions_check`,
   `aml_screening`, `pep_*`, `*_verified/*_confirmed` booleans,
   `notification_sent`, `*_CONFIRMED` strings, `signature/authentication/
   multi_sig/verification_status` keys) across ~360 `execute_*.py` files —
   needs per-key-family bounded waves (config flags vs claims triage).
2. Same claim literals in non-`execute_*` files (API endpoints, infra
   modules, `unified_settlement`, `Scripts/create_*`, `generate_*`, test
   fixtures) — out of named scope.
3. `kapi-ctx*`/`_acr-ctx`/`build-stage-edge`/`.tmp*` snapshot trees contain
   copies of pre-fix files — build contexts, not live source; owner to
   confirm they regenerate.
4. `services/crm-portal` catalog is authored offline; `tools/port_*.py`
   regenerators must not overwrite the `CRM_17587` honest literals.
5. `seed_service_uetr_sql` callers (`Scripts/repair_gfo36_uetr.py`,
   `Scripts/citibank/seed_citibank_pacs008_sync_gates.py`) now seed
   `UNVERIFIED` rows — intended fail-closed; operators re-running repairs
   should be aware gate rows no longer read SYNCED.
