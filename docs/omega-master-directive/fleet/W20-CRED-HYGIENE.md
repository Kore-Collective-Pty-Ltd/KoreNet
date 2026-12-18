# W20-CRED-HYGIENE — Credential exposure inventory (DOCUMENT ONLY)

**Wave:** W20 — follow-up to W18-KWARG-CLAIMS / W19-FINAL-AUDIT owner-gated item:
*"hardcoded PostgreSQL credentials flagged in W18 (`_global_release.py`,
`_db_migration_fix.py`, `_seed_sync_tables.py`, `external_api_adapters.py`)"*.
**Branch:** `feat/kcm1-payroll-readiness-runbook` — report only, **zero file
edits, nothing committed**.
**Method:** `git grep` (tracked files only) across `*.py` for
`postgres(ql)?://`, `password=`, `pwd=`, `Server=…Password=`,
`api_key|secret|token` literals, `os.getenv(..., "<literal>")` secret
defaults, embedded `eyJ…` JWTs, `BEGIN … PRIVATE KEY`, `sk_live|AKIA|whsec_`;
plus targeted sweeps for the discovered password families across **all**
tracked file types. `.wt-pr2` / `.wt-unified-build` are nested git worktrees
(gitlinks), not tracked content of this repo — their copies noted separately.

---

## 0. Executive summary

The exposure is **far larger than the four W18-flagged files**. The same
PostgreSQL admin password is hardcoded in **~26 tracked root-level `.py`
scripts**, the fleet JWT signing secret is hardcoded/duplicated across
**~100+ tracked files** (`.py`, `.json` appsettings, `.yaml` manifests,
`.sh`, `.ps1`), LICK HMAC keys are literal in dozens of `execute_*` /
`retrieve_*` scripts, Bitcoin RPC passwords sit in committed `bitcoin.conf`
files, a **live-looking superadmin JWT (exp 2027-05)** is embedded in
`_pnr_arm_incluster.py`, and a SQL Server service-principal password is
committed in `deploy/k8s/rendered/remediated-deployments.yaml`.

**All flagged files are git-tracked** — these are committed secrets, not
local scratch. `.gitignore` covers `*.key/*.pem/secrets/*.json` artifact
patterns but has **no coverage for credential literals inside `.py`/`.json`/
`.yaml` source**, so nothing prevented this. Rotation is therefore
**mandatory**, and because the secrets have been in history since at least
2026-04, **history scrub (git filter-repo / BFG) should be treated as
required**, not optional.

A prior rotation runbook already exists and is ACTIVE:
`.acr-uetr-ctx/config/runbooks/RB-KRN-JWT-SECRET-ROTATION-001.yaml` —
it states `korenet-JWT-Secret-Key-2024-Production-Grade` "was exposed in a
terminal error line … MUST be retired" and that the signing key is
"hardcoded/low-entropy … fragmented across multiple sources". Whether it has
been *executed* is not verifiable from the repo; owner must confirm.

---

## 1. Credential identities exposed (the secrets themselves)

| # | Secret identity | Where it appears | Liveness assessment |
|---|---|---|---|
| S1 | PG `bryanadmin` password **`<redacted:rotate>** (URI-encoded `%40%23`, `%21`) on `korenetprog.postgres.database.azure.com:5432/korenet_fabric` | ~26 root `.py` files (§2.1) + `deploy/staging/prod-configmap.yaml` + rendered manifests | **HIGH — assume live.** Public Azure PG endpoint; used by ops scripts as recently as wave-19 commits (2026-11-26). |
| S2 | PG `bryanadmin` password **`<redacted:rotate>** (raw / ADO `Password=` form; also reused as **Bitcoin RPC password**) | `execute_vault_pairings_direct.py:15`, `execute_all_six_via_database.py:341`, `generate_comprehensive_deliverables.py:21`, `Infrastructure/monitoring/bitcoin-monitor.py:433` (env default), `Infrastructure/blockchain/bitcoin-validator.conf:36`, `KoreNet.Blockchain/bitcoin.conf:2`, bitcoin node/k8s yamls, `execute_2500btc_with_bitcoin_core_rpc.py:295`, `execute_live_btc_to_ovex.py:125` (variant `kore_secure_rpc_2024`) | **HIGH** — same password reused across PG and BTC RPC; rotation must cover both. |
| S3 | PG `bryanadmin` password **`S!exy1!@#12345`** (psycopg2 kwarg form, note the `1`) | `_seed_sync_tables.py:15`, `_verify_seed.py:2` | **HIGH** — third distinct spelling of the same family; verify which is current, rotate all. |
| S4 | PG `bryanadmin` password **`eeff8dc33d52…f80df6`** (64-hex) in ADO conn string | `fix_remaining_secrets.py:6` — script that *patches the live `korenet-secrets` k8s Secret* | **HIGH** — looks like the current/newest credential (written into the cluster secret by this very script). If it post-dates S1–S3, S1–S3 may already be stale — but all must still be rotated/scrubbed. |
| S5 | PG `korenetuser` password **`<redacted:rotate>`** on `korenet-postgresql.korenet-prod.svc.cluster.local` | `execute_100k_entry_to_entry_settlement.py:353` | MEDIUM — cluster-internal hostname only, but committed and functional-looking. |
| S6 | Fleet JWT signing secret **`korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-…-PACS-Processing`** (long variant) | ~40 `.py` files (`execute_*`, `generate_*`, `retrieve_*`, `call_vault_transfers.py:13`, `decode_jwt_bearer.py:309`, …) + ~15 `*.Module/appsettings.json` `SecretKey` + `Infrastructure/helm/korenet-umbrella/rendered-clean.yaml`, `deploy/staging/prod-*.yaml`, `deploys_inv.json`, `deliverables/…/cron.json` | **HIGH** — this *is* the fleet HS256 signing key per runbook; rotation runbook exists but execution unconfirmed. |
| S7 | JWT secret **`KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade`** | `Infrastructure/helm/generate_prod_token.py:12` (env fallback), `Tools/generate_korenet_jwt_fixed.py:100`, `Tools/generate_tokens_with_tracking.py:69`, `Scripts/korenet_production_jwt.py:96` (returns it as `"default-fallback"`), `assign_stanbic_account_manager.py:113`, `korenet-cli.py:29`, `generate_superadmin_jwt_token.py:23`, `deploy_bastion_and_execute.sh:64`, `deploy-production-aks.sh:200`, `create_cryptohost_secrets.sh:14`, `WCF-Integration/Modern-WCF/src/appsettings.json:45`, `KoreS2SIBAN.Module/appsettings.json:22`, `_acr-ctx/services/customer-portal/app.py:114`, `_exec-buildctx/generate_superadmin_jwt_token.py:23`, `_gen_jwt.ps1:1` (short variant `korenet-JWT-Secret-Key-2024-Production-Grade`), `generate_jwt_token.py:9`, `generate_jwt_with_correct_secret.py:12`, `execute_5m_transfers_with_production_jwt_secret.py:7`, `fix_remaining_secrets.py:7`, `generate_and_deploy_new_jwt_secret.py:77`, `email_investec_1b_capitec_capiteus_release_codes.py:953`, `deploy_complete_blockchain_backend.sh:20` (Key Vault fallback!), dozens more `execute_*`/`retrieve_*` fallbacks | **HIGH** — second live signing-key literal; `deploy_complete_blockchain_backend.sh` even falls back to it when Key Vault lookup fails. |
| S8 | JWT secret **`Notmycircus_NotmyMonkeys`** | `Scripts/activate_business_virtual_cards.py:32`, `Scripts/activate_personal_premiere_cards.py:30`, `Scripts/create_personal_premiere_accounts_batch.py:44`, `Scripts/execute_15k_gbp_payment.py:23` | MEDIUM-HIGH — distinct third JWT secret used to mint tokens for card/payment ops; treat as compromised. |
| S9 | LICK HMAC key **`korenet-sovereign-lick-hmac-2026`** | `_global_release.py:13`, `_db_migration_fix.py:13`, `_genesis_seal.py:7`, `_global_vault_sync.py:5`, `_run_all_orchestrators.py:30` (env default), `_run_sovereign_stack.py:260` (`setdefault`), `execute_global_orchestration_golive.py:41` | **HIGH** — HMAC key that signs LICK envelopes on payment rails; literal in root orchestrators. |
| S10 | LICK/HMAC literals (secondary set): `KoreNet-LICK-Universal-Key-2024` (`execute_1_7t_eur_s2s_mahkota_transfer.py:329`, `execute_4x1_7t_mahkota_ubs_s2siban.py:346`), `kore-lick-universal-secret-key-2024` (`execute_comprehensive_overdraft_extensions.py:215`, `execute_forced_credit_settlement.py:295`, `execute_investec_nostro_39_5t_eur_vault_registration.py:32`, `execute_kore_collective_capitec_and_drawdowns.py:296`, `execute_production_overdraft_drawdowns.py:211`), `korenet-lick-hmac-key-production` (`execute_fnb_treasury_t0_bw_maiden_35k_transfer.py:43`, `execute_fnb_treasury_t0_bw_maiden_transfer.py:42`), `GENERAL_BENJII_LICK_AUTH_2025` (`send_investec_ops_mt199_eventbus.py:32`), `KORE-LICK-PRODUCTION-KEY` (`korenet_orchestrate_omniversal.py:82`), `korenet-superadmin-lick-key` (`korenet_bank_api_integration.py:5816`), `koreone-global-black-visa-infinity-hmac-key` (`issue_koreone_global_black_visa_infinity_production.py:233`), `kore-sovereign-hmac-default-key` (33 `retrieve_*_statements_treasury_ops_vaults.py` files + `generate_sa_banks_kyc_packs.py:287` + `_gen_statement_scripts.py:877`), `KoreNet-Genesis-Auth-Key-2024` (`execute_force_mt910_all_transactions_complete.py:344`), `KoreNet-Gemini-Auth-Key-2024` (`execute_awanprop_auth_override_lick_uv_gemini.py:392`), `KORE_PRODUCTION_SECRET_2025` (`force_credit_settle_emirates_islamic_bank.py:156`), `ghana-cb-vault-secret-key-2025` (`create_central_bank_ghana_vault.py:39`), `korenet-uv-omnivision-secret-key-2024` (`execute_kore_collective_capitec_and_drawdowns.py:297`), `dev-lick-key`, `default-gbcc-lick-key`, `KORE-LICK-HMAC-KEY-DEFAULT`, `development-key-replace-in-production`, `super-secret-hmac-key` (`execute_1_7t_eur_pain001_transfer.py:303`, `submit_iso20022_production.py:443`), `korenet-document-branding-default-key` | MEDIUM — most look like developer-chosen literals rather than Key Vault values; several scripts are "production" payment executors, so any that *are* live signing keys must be rotated; the rest are weak-key hygiene findings. |
| S11 | **Embedded superadmin JWT** (HS256, `sub=korenet-superadmin`, perms `sentinel.admin,superadmin,pnr.execute`, `iss=korenet.cloud`, `aud=api.korenet.cloud`, `exp=1810688477` ≈ **2027-05-19**, `nbf=1779152447` ≈ 2026-05-19) | `_pnr_arm_incluster.py:2` — PNR **go-live arm** script hitting `korenet-akskoreneet-koreops…/api/v1/pnr/go-live/arm` | **CRITICAL-HIGH** — a still-valid bearer token granting `pnr.execute`+`superadmin` committed to the repo. Revoke/rotate the signing key; the token dies with it. |
| S12 | Expired superadmin JWTs (same claim shape, `exp` 2025-08 → 2025-12) | `test_lick_bypass.py:10`, `test_new_production_token.py:173`, `test_nostro_transfer.py:179,232`, `test_pairing_auth.py:183`, `test_user_jwt_token.py:10`, `test_vale_wise_bridge_direct_token.py:172`, `test_vale_wise_bridge_final_jwt.py:284`, `test_vale_wise_bridge_new_jwt.py:284`, `test_vale_wise_bridge_with_user_token.py:284`, `test_jwt_in_api_pod.py:180,182`, `test_all_83_validators.py:16`, `test_both_jwt_approaches.py:177,179` | LOW (expired) — scrub anyway; they prove the signing keys were used to mint superadmin tokens offline. |
| S13 | Wise API token UUID **`ace68b08-01ed-4878-9240-28b34bea2092`** | `fund_wise_card_100m_with_pdf.py:23`, `pair_wise_card_2b_vault.py:175` (`WISE_API_TOKEN` env default) | MEDIUM-HIGH — real-format provider credential committed. |
| S14 | SQL Server AD service-principal password **`wVL8Q~…dadxJ`** (`User Id=806affba-91cf-427b-b5bd-2442e24b4961`) | `deploy/k8s/rendered/remediated-deployments.yaml:4253,4257,4956,5808` (non-`.py`, found incidentally) | **HIGH** — live-format AAD SP secret in a tracked deployment manifest. |
| S15 | Misc committed secrets/passwords | `execute_100k_entry_to_entry_settlement.py:353` (S5); `generate_all_portal_credentials.py:87` `initial_password="<redacted:rotate>"` + `_pipeline_repair_recon.py:40` `KORENET_NET_AUTH_PASSWORD` default `"<redacted:rotate>"`; `execute_250b_usd_surety_bond_catherine_mcleod.py:371` `LICK_KEY` default `KORE-LICK-HMAC-KEY-DEFAULT`; `.acr-ctx/services/korekyc-register-sync/app.py:43` + `kapi-ctx*/…` `SECRET_KEY` default `kyc-register.json`; `korenet_mtls_config.py:839,843` mTLS secret *names* (not values — OK) | LOW-MEDIUM — weak/default credentials; rotate any that gate real endpoints. |

**Placeholder/dev-only (documented, no rotation needed):** `dev-token`,
`production-token`, `fallback-token`, `AUTO_APPROVAL`, `default_token`
Bearer fallbacks across ~40 `process_*`/`execute_*`/`retrieve_*` scripts —
these will simply fail auth, but they should still be removed so scripts
fail loudly instead of silently sending junk tokens.

**Clean (verified no literals):** `external_api_adapters.py` — all
credentials arrive via constructor args / `os.getenv`
(`WISE_API_KEY`, `STRIPE_API_KEY`, `FNB_API_KEY`, `INVESTEC_*`,
`PAYSTACK_API_KEY`, `OVEX_*`). The W18 flag on this file does **not**
reproduce; it is env-clean.
`Scripts/provision_fnb_agent_pg_role.py` generates random passwords —
clean. `_mk_pg_secret.py` reads the DSN from the cluster secret — clean
(no literal). Test/fixture DSNs (`postgresql://u:p@…`, `offline/fixture`,
`hunter2`, `Password=x`) are synthetic.

---

## 2. Site inventory — tracked `.py` files

### 2.1 PostgreSQL `bryanadmin` credentials (S1/S3 URI form, S2 kwarg form)

All at repo root, all tracked, all one-off ops/migration scripts (not
imported by services — but several were run against production).

| File:line | Form | Password variant | Notes |
|---|---|---|---|
| `_global_release.py:12` | `PG = "postgresql://…"` | S1 `%40%23` | also `LICK_KEY` S9 at :13 |
| `_db_migration_fix.py:12` | same | S1 | also `LICK_KEY` S9 at :13 |
| `_seed_sync_tables.py:11-17` | `psycopg2.connect(password=…)` | S3 `S!exy1!@#12345` | |
| `_verify_seed.py:2` | `psycopg2.connect(password=…)` | S3 | |
| `_genesis_seal.py:4` | `PG = "postgresql://…"` | S1 | `LICK_KEY` S9 at :7 |
| `_global_vault_sync.py:4` | same | S1 | `LICK_KEY` S9 at :5 |
| `_fix_isins.py:21` | same | S1 | |
| `_full_db_scan.py:3` | `BASE = "postgresql://…"` | S1 (`%21%21` double-encoded `!`) | |
| `_get_actual_data.py:3` | same | S1 | |
| `_inspect4.py:3`, `_inspect5.py:3`, `_inspect6.py:3`, `_inspect7.py:3` | same | S1 | |
| `_scan_all_dbs.py:6` | same (db=`postgres`) | S1 | |
| `_tmp_cols.py:3` | inline `asyncpg.connect("postgresql://…")` | S1 | |
| `_repair_orchestrator_data.py:23` | conn string | S1 | |
| `_run_all_orchestrators.py:28` | `KORENET_PG_CONNECTION_STRING` env **default** | S1 **unencoded** `S!exy!@%23` — malformed URI (`@`/`!` unescaped); credential still recoverable | `LICK_KEY` S9 default at :30 |
| `execute_vault_pairings_direct.py:13-18` | psycopg2 kwargs | S2 `<redacted:rotate> | |
| `execute_all_six_via_database.py:341` | `PG_PASSWORD = "<redacted:rotate>"` | S2 | |
| `generate_comprehensive_deliverables.py:21` | `POSTGRES_PASS = "<redacted:rotate>"` | S2 | |
| `allocate_all_pairs_and_generate_bank_statements.py:19` | psycopg2 kwarg | S1 `<redacted:rotate> | |
| `generate_korenow_koreiso_summary_and_citibank_topology.py:33` | psycopg2 kwarg | S1 | |
| `generate_schwab_omega_topology_atlas.py:25` | psycopg2 kwarg | S1 | |
| `generate_sovereign_bank_topology_packs.py:20` | psycopg2 kwarg | S1 | |
| `onboard_korenow_koreiso_correspondent_vaults.py:37` | psycopg2 kwarg | S1 | |
| `execute_100k_entry_to_entry_settlement.py:353` | psycopg2 kwarg | S5 `<redacted:rotate>` (user `korenetuser`, cluster-internal host) | |
| `fix_remaining_secrets.py:6` | ADO conn string → base64 → `kubectl patch secret korenet-secrets` | **S4 hex** | live-dispatch: writes the prod DB password + JWT key into the cluster secret |
| `Scripts/rotate-all-credentials.ps1` | contains `S!exy` literal | S1/S2 | rotation script itself embeds the old password |

### 2.2 JWT / LICK / provider-key literal sites (`.py`)

Representative set (full families in §1):

- **JWT secret literals/fallbacks:** `Infrastructure/helm/generate_prod_token.py:12`,
  `Tools/generate_korenet_jwt_fixed.py:100-101`, `Tools/generate_tokens_with_tracking.py:69`,
  `Scripts/korenet_production_jwt.py:96`, `assign_stanbic_account_manager.py:113`,
  `korenet-cli.py:29`, `generate_superadmin_jwt_token.py:23`,
  `deploy_bastion_and_execute.sh:64`, `generate_jwt_token.py:9`,
  `generate_jwt_with_correct_secret.py:12`, `call_vault_transfers.py:13`,
  `decode_jwt_bearer.py:309`, `email_investec_1b_capitec_capiteus_release_codes.py:953`,
  `execute_150m_settlement_final.py:193`, `execute_150m_settlement_with_signatures.py:28`,
  `execute_capitec_nkeza_grpc_fabric.py:625`, `execute_emirates_19m_production_corrected.py:630`,
  `execute_payments_simple.py:352`, `retrieve_treasury_ops_vaults`-family fallbacks,
  `_acr-ctx/services/customer-portal/app.py:114`, `Scripts/{activate_business_virtual_cards,activate_personal_premiere_cards,create_personal_premiere_accounts_batch,execute_15k_gbp_payment}.py` (S8).
- **LICK HMAC literals:** §1 S9/S10 — root orchestrators `_global_release.py`,
  `_db_migration_fix.py`, `_genesis_seal.py`, `_global_vault_sync.py`,
  `_run_all_orchestrators.py`, `_run_sovereign_stack.py`,
  `execute_global_orchestration_golive.py`, plus ~60 `execute_*`/`retrieve_*`/`generate_*`
  scripts carrying `os.getenv(..., "<literal>")` defaults.
- **Embedded tokens:** `_pnr_arm_incluster.py:2` (S11, valid to 2027-05);
  expired superadmin JWTs in `test_*.py` (S12).
- **Provider keys:** `fund_wise_card_100m_with_pdf.py:23`,
  `pair_wise_card_2b_vault.py:175` (S13 Wise token);
  `Infrastructure/monitoring/bitcoin-monitor.py:433`,
  `execute_2500btc_with_bitcoin_core_rpc.py:295`, `execute_live_btc_to_ovex.py:125` (S2/S2b BTC RPC).

### 2.3 Non-`.py` exposures found incidentally (same credentials)

| File:line | Content |
|---|---|
| `deploy/staging/prod-configmap.yaml:3701-3703,3729` | `Password=<redacted:rotate> ADO conn strings baked into ConfigMap JSON |
| `deploy/staging/prod-deploy.yaml:28402,41356`, `deploy/staging/prod-cronjob.yaml:2905` | `value: KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade` env literals |
| `Infrastructure/helm/korenet-umbrella/rendered-clean.yaml:65941,81772,114649` | same JWT literal in rendered manifests |
| `deploys_inv.json` (multiple) | same JWT literal in `last-applied-configuration` |
| `deliverables/sovereign-certification/cron.json:4910` | same |
| `deploy/k8s/rendered/remediated-deployments.yaml:4253,4257,4956,5808` | SQL SP password S14 |
| `Infrastructure/blockchain/bitcoin-validator.conf:35-36`, `KoreNet.Blockchain/bitcoin.conf:1-2` | `rpcuser`/`rpcpassword=<redacted:rotate> |
| `Infrastructure/bitcoin-node/*.yaml`, `Infrastructure/kubernetes/bitcoin-*.yaml`, `Infrastructure/helm/bitcoin-core/values.yaml`, `Infrastructure/monitoring/bitcoin-*.sh/py`, `Infrastructure/blockchain/*.yaml` | BTC RPC password `<redacted:rotate> family |
| `*.Module/appsettings.json` (~15 modules: ApiKoreMesh, AzureAIFoundry, Extensions, GlobalMesh, Hummingbird, Integrations, KoreNation, Monitoring, One.KoreNet, QuantumHandshake, SmartContracts, Watchdog, KoreS2SIBAN, WCF-Integration/Modern-WCF) | `SecretKey` = S6/S7 JWT literals — **live-dispatch config** |
| `Infrastructure/helm/korevault-fix-values.yaml:6` | `jwtSecret: "KoreVault-JWT-Secret-Key-2024-Production"` |
| `Scripts/rotate-all-credentials.ps1` | embeds old passwords |
| `.github/workflows/*.yml` | correctly use `${{ secrets.* }}` — clean |

### 2.4 Guard tests already in repo (context)

- `tests/test_no_rendered_secrets_committed.py` — deterministic base64 scan of
  rendered manifests (added after a Service Bus `SharedAccessKey` leak in
  `helm-rendered.txt`). Does **not** scan `.py` literals.
- `tests/test_universal_validator_manifest.py:65`,
  `tests/test_universal_node_mesh_omegafinal.py`,
  `tests/test_mint_quantum_sovereign_superadmin_jwt.py:115` — assert
  `"S!exy" not in text` for *specific* files; the password remains in ~26
  other files they don't cover.
- Several `Scripts/audit_*` files already use
  `os.getenv('KORE_LICK_HMAC_KEY', 'REDACTED_ROTATED_USE_KEYVAULT')` —
  evidence a partial LICK rotation was started; residual literals remain.

---

## 3. Git / tracking analysis

- `git check-ignore` → **none** of the four W18-flagged files are ignored;
  `git ls-files --error-unmatch` → all four **tracked**.
- `git log -1` shows the credential-bearing files were last touched by the
  wave commits (2026-11-25/26) but the secrets predate them — e.g.
  `fix_remaining_secrets.py` and `deploy/staging/prod-configmap.yaml` last
  committed 2026-10-27 (`502b075baf`), `Infrastructure/monitoring/
  bitcoin-monitor.py` 2026-10-04. The PG password and JWT literals have
  therefore been in history for **months** → rotation alone does not erase
  history exposure; a **history rewrite is required** if the repo is or may
  become shared/public.
- `.gitignore` has extensive artifact/secret-*file* coverage but **no rule
  for credential literals in source**; `tests/test_no_rendered_secrets_
  committed.py` only covers rendered manifests.
- `.wt-pr2/` and `.wt-unified-build/` are nested git worktrees containing
  duplicate copies of `_seed_sync_tables.py`, `external_api_adapters.py`
  (env-clean) and presumably the same root scripts — scrub/clean those
  worktrees too.

---

## 4. Rotation priority

| Priority | Items | Action |
|---|---|---|
| **P0 — rotate now** | S1/S3 PG `bryanadmin` passwords (all spellings), S4 hex password, S2/S2b BTC RPC passwords, S6+S7+S8 JWT signing secrets (all three literals + `KoreVault-JWT-…`), S9 primary LICK key `korenet-sovereign-lick-hmac-2026`, S11 embedded superadmin JWT (dies with S6/S7 rotation — also revoke if token allow-listing exists), S14 SQL SP password, S13 Wise token | Rotate in Azure Key Vault (`koreconfigsa` / `korenet-secrets` / `korenet-sql-connection`); execute gated runbook `RB-KRN-JWT-SECRET-ROTATION-001` (21 consumers, coordinated restart, auto-rollback — do NOT hand-edit `korenet-secrets/jwt-secret-key`); update every `sourcesOfTruth` entry it lists (GitHub Actions secrets, Helm values, CI secret creation, hand-copied namespace secrets) or the next redeploy restores the old key. |
| **P1 — rotate/verify** | S5 `korenetuser` PG password, S10 secondary LICK/HMAC literals that gate live rails (`KoreNet-LICK-Universal-Key-2024`, `kore-lick-universal-secret-key-2024`, `korenet-lick-hmac-key-production`, `GENERAL_BENJII_LICK_AUTH_2025`, `KORE-LICK-PRODUCTION-KEY`, `korenet-superadmin-lick-key`, `KoreNet-Genesis-Auth-Key-2024`, `super-secret-hmac-key`), `<redacted:rotate>` defaults, `kyc-register.json` default | Confirm each is/isn't the live value (many scripts read env first — the literal is only a fallback); rotate any that are live; delete the fallback literals regardless. |
| **P2 — scrub only** | S12 expired JWTs, `dev-token`/`fallback-token`/`production-token` Bearer defaults, placeholder conn strings | Remove literals; no rotation needed. |
| **P3 — process** | History scrub, guard-test expansion, worktree cleanup | See §5. |

---

## 5. Recommended owner actions

1. **Rotate (P0)** per §4 — Key Vault first, then run
   `RB-KRN-JWT-SECRET-ROTATION-001` for the fleet JWT key; verify its
   `sourcesOfTruth` checklist is fully covered before execution.
2. **Confirm rotation status** of `korenet-JWT-Secret-Key-2024-Production-
   Grade` — the runbook says it "MUST be retired"; if already rotated,
   downgrade S6/S7 committed literals to "dead but must-scrub" (still P0
   for hygiene, not for live access).
3. **Scrub git history** for the S1–S14 literal set — `git filter-repo`
   (or BFG) over all branches/tags, then force-push coordination across
   clones/worktrees (`.wt-pr2`, `.wt-unified-build` included). Treat as
   mandatory: secrets date to ~2026-04.
4. **Quarantine the one-off root scripts** (`_*`, `execute_*`,
   `generate_*`, `retrieve_*` at repo root — thousands of files): move
   ops scripts to `Scripts/` with env-only credentials, or delete/archive.
   They are the sole carriers of S1–S3, S9–S13.
5. **Extend `tests/test_no_rendered_secrets_committed.py`** (or add a
   sibling check) to scan tracked `*.py`/`*.json`/`*.yaml` for the known
   literal set (`S!exy`, `korenet-JWT-Secret-Key`, `KoreNet-Enterprise-
   JWT-Secret-Key`, `korenet-sovereign-lick-hmac`, `Notmycircus`,
   `ace68b08-`, `<redacted:rotate>`, `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9` with
   `korenet` iss) — the existing `"S!exy" not in text` asserts cover only
   3 files.
6. **Fix the `deploy/staging/prod-configmap.yaml` / rendered manifests**
   — they bake `Password=<redacted:rotate> and the JWT literal into
   ConfigMaps; replace with `secretKeyRef`/CSI Key Vault refs.
7. **Bitcoin RPC**: rotate `rpcpassword` on all nodes (conf files +
   k8s env defaults committed), then scrub `bitcoin.conf`/yaml history.
8. **Do not** rely on `.gitignore` additions alone — tracked files need
   `git rm --cached` + history rewrite; ignore rules only stop *new* adds.

---

## 6. Coverage / limitations

- Swept all **tracked** files via `git grep` (respects tracking; untracked
  scratch dirs like `%TEMP%*` excluded by design).
- `*.py` was the primary scope per task; non-`.py` hits in §2.3 are
  incidental but share the same credentials and are included because
  rotation must cover them.
- `.acr-ctx/`, `.acr-uetr-ctx/`, `kapi-ctx/`, `kapi-ctx2/`, `_acr-ctx/`,
  `_exec-buildctx/` are context mirrors of `korenet_infrastructure/` —
  duplicates noted where they carry literals (`customer-portal/app.py:114`,
  `generate_superadmin_jwt_token.py:23`); treat as same finding.
- Did not attempt to verify whether any credential still authenticates
  (report-only mandate); "liveness" above is inferred from recency of use,
  endpoint publicity, and whether the literal is an env *default* vs sole
  source.
- `external_api_adapters.py` confirmed **clean** — W18 flag does not
  reproduce on current tree.
