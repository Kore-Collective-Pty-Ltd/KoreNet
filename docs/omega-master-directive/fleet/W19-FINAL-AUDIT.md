# W19-FINAL-AUDIT — Closing Verification, 19-Wave Campaign

**Sweep timestamp:** 2026-11-25 ~22:40–23:10 SAST · **Branch:** `fix/omega-portal-img` · **HEAD at sweep:** `6533e4e88d` (moved twice during the audit — parallel session is actively committing; all numbers are disk-state at sweep time)
**Tooling:** `.w19tmp/` (compile_sweep + check_unwired_list reused verbatim from `.w14tmp/`, `fab_scan.py`/`fab_pass3.py` ported from `.w16tmp/`, `guard_census.py` new)
**Receipts:** `.w14tmp/compile_results.json` (overwritten by W19 run), `.w14tmp/unwired_check.json`, `.w19tmp/fab_scan.json`, `.w19tmp/fab_pass3.json`, `.w19tmp/suspect101.txt`, `.w19tmp/guard_census.json`

This is the measurement pass. Everything before it was remediation; nothing here asserts more than the disk shows.

---

## 1. Compile sweep — CLEAN

`compile()` over raw bytes, all tracked+untracked `*.py` in root + `Scripts/` + `korenet_infrastructure/` + `services/`:

| Metric | W16 | **W19 (final)** |
|---|---|---|
| Files compiled | 12,615 | **12,619** |
| Failures | 0 | **0** |

Zero `SyntaxError`/`SyntaxFailure`. Only pre-existing cosmetic `SyntaxWarning: invalid escape sequence` notices (`_generate_cluster_patches.py`, `Scripts/generate_triage_csv.py`). The W11 dedent bug, W12 mass-repair, W14 defect repairs and W16 double-injection audit all hold: the estate compiles end-to-end.

## 2. Guard coverage — STABLE at 95.8%

`.w14tmp/check_unwired_list.py` methodology re-run verbatim against `docs/omega-master-directive/fleet/W12-UNWIRED-MONEY-DISPATCHERS.txt`:

| Metric | W12 audit | W14 | W16 | **W19 (final)** |
|---|---|---|---|---|
| Listed | 1,046 | 1,046 | 1,046 | **1,046** |
| Wired (guard markers) | 198 | 986 | 1,002 | **1,002** |
| Unwired | ~848 → 60 | 60 | 44 | **44** |
| Missing files | — | — | 0 | **0** |

Coverage **1,002/1,046 = 95.8%** — unchanged since W15/W16. The residual 44 are the documented skip set: 11 `Scripts/` repair/watch/backfill utilities, 2 root ops scripts, 9 `korenet_infrastructure/` routers/middleware/config (non-dispatch or read-side per W15-VAULT-RELEASE), and `services/` test/read-side apps (`koreshadow`, `quest-console`, `quantum-v13-router`, `omega10/30` intelligence, `crm-portal` review/forms, `tier-one-trading` test, `banking-portal`/`fnb-agent-node`/`fnb-edge` tests, `korebank-ledger`/`korecustody`/`korefees`/`korepay`/`koretreasury` test_api). No new unwiring occurred during W17–W19.

**Repo-wide guard census** (`.w19tmp/guard_census.py`, scope = root + `Scripts/` + `korenet_infrastructure/` + `services/` + `tests/`, 13,412 `.py` files):

- **1,353 files** carry canonical guard markers; **1,616 files** match the W12 wired-regex; **17,862 marker occurrences** total.
- Breakdown: `_w12_defabricate` 4,959 · `_w12_post` 4,774 · `payment_idempotency` 3,729 · `PaymentGuard` 2,950 · `record_script_decision` 270 · `_w12_run` 358 · `_w12_guarded_run` 184 · `_w12_request` 350 · `_w12_grpc_call` 124 · `payment_post` 105 · `truth_wiring` 44 · `require_live_posture` 15.

## 3. Residual fabrication — final precision scan

`.w16tmp/fab_scan.py` + `fab_pass3.py` re-run verbatim on current disk (12,619 files scanned, test files excluded):

| Bucket | W16 | **W19** |
|---|---|---|
| detector_vocab | 5,530 | 5,731 |
| honest_adjacent | 482 | 489 |
| conditional | 108 | 101 |
| **claim_ctx sites** | **707 / 367 files** | **394 / 227 files** |
| nonclaim | 12,575 | 12,946 |

claim_ctx sites fell **707 → 394 (−44%)** across W17+W18. Pass-3 classification of the 394: honest_negated 111, enum_member 130, sql 19, map_vocab 12, pipeline_label 18, tuple_member 3 — leaving **101 suspect sites** (GENUINE? 83, get_default 7, kwarg_claim 10, print_report 1) in `.w19tmp/suspect101.txt`, all manually reviewed.

**Honest final estimate: ≈ 25–45 genuine residual sites across ≈ 20–30 files**, plus ~11 payload-instruction fields (`toState`/`targetStatus`/`apoTarget`/`apo_state_target` = `"SPENDABLE"`) that are request parameters rather than status claims — flagged for owner review, consistent with the W15-PAYLOAD-FIELDS precedent. Versus W16's ~200–260 estimate: W17-RESIDUAL-DEFAULTS/DICTS, W18-KWARG-CLAIMS/ASSID-FINAL/BOOL-CLAIMS and W17-UNLABELLED-REPORTS closed the bulk; what remains is concentrated and enumerable.

**Sample-verified examples:**

1. **GENUINE — unconditional bank-issued stamps.** `generate_absa_payment_documents_txt_zip.py:1586,1774`, `generate_fnb_payment_documents_txt_zip.py:1434,1616`, `generate_investec_payment_documents_txt_zip.py:879,1063`, `generate_standard_bank_payment_documents_txt_zip.py:1053,1241` — 8 sites print `*** OFFICIAL <BANK> BANK-ISSUED STAMP ***` unconditionally into generated payment documents. No evidence check upstream of the literal.
2. **GENUINE — hardcoded fabricated artifact IDs.** `Scripts/generate_finality_cert_52300_smith_philip_omega777.py:22` `"finality_hash": "ACCC-928b7513-a851-4dd7-b79b-23c25cdd297d"` and `Scripts/generate_tpm_3_5b_portal_settlement_pack.py:45` `"confirmation_code": "TPM-SSB-3.5B-ZAR-SETTLED-T0"` — minted finality/confirmation identifiers with no evidence derivation.
3. **GENUINE-ish — parser-minted credit status.** `services/inward-confirmation-ingestor/ici/parsers.py:186` sets `ack_status="CREDITED"` unconditionally for every well-formed MT910 (arguable: MT910 semantics imply credit advice, but no posting evidence is verified). Sibling `services/mt910-force-api/main.py:410` does the same token **correctly** — gated on `_GENUINE_CREDIT_SOURCES` + bankReference, i.e. evidence-derived.

**Verified benign contrasts (same scan, excluded classes confirmed live):** `enhanced_pdf_generator.py:377` `"✅ SPENDABLE"` renders only under `pipeline.spendable.qualified` evidence; `live_bank_adapters.py:330` `code="ACSC"` maps provider `_SETTLED` status; `korenet_infrastructure/sovereign/fourone7_vault_orchestrator.py:778` ACCC is inside a `"synthetic": True` seal payload with a fail-closed else-branch; `sovereign_stack_unified_orchestrator.py:1010` UPDATE…SETTLED is gated on atomic-settlement-id metadata + vault-balance coverage; ~15 SQL/migration status literals are data-bookkeeping; SWIFT letter-body "UNCONDITIONAL, IRREVOCABLE" terms and "previous version posted SETTLED" docstrings are narrative/vocabulary.

## 4. Test sweep

| Suite | Result |
|---|---|
| `pytest services/shared/ -q` | **151 passed, 0 failed** |
| `pytest korenet_infrastructure/fabric/ -q` | **15 passed, 0 failed** |
| `pytest tests/` scoped (emergency_payroll ×8, quest ×5, payroll ×24, payment(s) ×8, kcm ×12, crm/csob/za misc — 546 collected) | **~541 passed, 5 failed** — all 5 reproduced identically on immediate re-run → **stable, not W19 in-flight breakage** |

The 5 stable failures:

- `tests/test_payroll_finality_credit.py` ×3 — asserts `status == "SETTLED"`/`ok is True` against `payroll_finality_credit.py`, which W3/W17 deliberately made fail-closed (`UNCONFIRMED` without bank evidence). **Stale assertions encoding the old fabricated claim** — flagged identically in W16-SWEEP-FINAL §tests; still unfixed. Source behaviour is correct; the test needs the W16-documented update.
- `tests/test_payroll_live_rail_arming.py::test_arm_payroll_live_rail_skips_network` — `KeyError: 'envUpdates'`; `Scripts/arm_payroll_live_rail_v1.py` (mtime 2026-11-25 00:03, W11-era wiring) no longer returns that key; test file dates to 2026-09-24. Stale contract test.
- `tests/test_kcm1_frontend_bootstrap_contract.py::test_kcm1_manifest_is_digest_pinned_and_two_replica` — manifest `deploy/k8s/kcm1-frontend/deployment.yaml` gained `korenet.io/approved-replicas`/`scale-down-requires` annotations in committed wave-2 work (`79443ce60c`); test asserts exact metadata equality. Stale contract test.

**Out-of-scope note:** unscoped `pytest tests/` collection aborts on 3 unrelated errors — `test_globalpipelines_orchestrator.py`/`test_globalpipelines_core_rehearsal.py` (RuntimeError: "Pipeline Project OmegaFinal contract inventory binding drift") and `test_sovereign_transaction_blueprint.py` (ModuleNotFoundError). These are orchestration/blueprint surfaces, not payment-truth scope; flagged for owner awareness.

## 5. Repo state

`git status` at sweep: **~361 entries — 286 modified, ~71 untracked, 2 submodule-modified** (`.wt-pr2`, `_verify_main`). The count drifted 358→361 *during* the audit because the parallel session is committing live (HEAD moved to `6533e4e88d` mid-sweep).

**Parallel-session files — verified untouched by this audit and consistent with their documented ownership:**

- `KoreNet.API/appsettings.json` — still modified (uncommitted ABN-AMRO/CoreLedger work, ~1,241 diff lines).
- `services/shared/benjii_outbound.py`, `services/bank-core-gateway/gateway/app.py` — still modified (uncommitted parallel work).
- `services/fnb-edge/app.py`, `KoreNet.API/Controllers/InternationalRailsController.cs`, `Tools/runbook-executor/` — **now clean**; the parallel session committed them during the audit window (`a8d25b40c7`, `6533e4e88d`).
- 18 `packages.lock.json` files remain modified (parallel NuGet/PG→SQL port work).

Wave receipts `.w12tmp/`–`.w19tmp/` are intentionally untracked working artifacts.

## 6. Campaign arithmetic

**Scope:** 19 waves (W2 consolidated audit → W18 remediation → W19 this audit). ~20 primary remediation commits on `fix/omega-portal-img` between `94127719e7` (2026-11-24) and `510cdd0bf0`, plus parallel-session commits interleaved.

**Files touched** (numstat of primary wave commits; same files recur across waves so unique-file count is lower): W3 ~100 · W4 93 · W5 185 · W6 134 · W7 423 · W8 28 · W9 12 · W10 62 · W11 73 · W12 429 · W13 992 · W14 1,587 · W15 925 · W16 234 · W17 227 + 507 (UNLABELLED-REPORTS) · W18 48 + 165. **≈ 6,200 file-touches across ~19 commits.**

**Guard coverage:** 198 → 986 (W14) → 1,002/1,046 (95.8%, stable W15→W19) on the W12 dispatcher census; +36 class-A external-provider rails, +7 service-layer, ~20 connector `__init_subclass__` wraps, ~84 subprocess/grpcurl/kubectl boundary wirings, 23 in-process gRPC stubs, fabric client + `services/shared/payment_idempotency.py` canonical promotion. Repo-wide: 1,353 files / 17,862 guard-marker occurrences.

**Fabrication classes closed:** canned-success stub controllers (~26→501/real); dashboard/script truth gaps; bypass write paths (CSRB, paired-wallet, payroll promoter, vale webhook, korepay/koretreasury mark_settled); C# estate PaymentTruthGuards adoption (effectively complete for payment executors); durable truth stores + SettlementFactJournal; Python executor frontier (mass `execute_*` wiring incl. 983-file W13 bulk pass, syntax repair of 375+ scripts); PDF/artifact truth (972 PDF generators, `_w12_defabricate` upgrade); residual defaults/dicts (~287 sites); assign-indirection (~1,100 sites verdicted, class CLOSED); boolean/kwarg/SQL-DDL claims (~680+30+ sites); upstream fabricators (payroll_finality_credit, paypack tautologies, synthesized UETRs); 507 unlabelled operator-facing reports.

## 7. What remains (honest residual register)

1. **~25–45 genuine residual fabrication sites / ~20–30 files** (§3) — BANK-ISSUED stamps, fabricated artifact IDs, parser-minted CREDITED, SPENDABLE `.get()` defaults, ~11 SPENDABLE payload-target fields.
2. **5 stable test failures** (§4) — 3 stale payroll-finality assertions (correct fail-closed source), 2 stale contract tests (payroll live-rail arming, kcm1 manifest).
3. **3 out-of-scope collection errors** in `tests/` (globalpipelines binding drift, missing `transaction_blueprint` module).
4. **~44 documented unwired** W12-list files (non-dispatch/read-side — verified, correctly untouched).
5. **Owner-gated, unchanged all campaign:** deploy apply (omega-engine scale-control rollout + store mounts), 13 desk-less USETTL members + BIC drifts, agent-grant residuals, `KORENET_FABRIC_PG_DSN` tranche scan, nonexistent transports (HSBC Fedwire, force_lift real executor), authenticated evidence channel for InboundSignalProcessor, hardcoded PostgreSQL credentials flagged in W18 (`_global_release.py`, `_db_migration_fix.py`, `_seed_sync_tables.py`, `external_api_adapters.py`), `Untitled-1.py` + `generate_stanbic_pacs008_*` owner decisions, live `LEDGER_ACCEPTED` outcomeFacts consumer check.

## Verdict

The campaign's measurable objectives are met and stable: **the estate compiles (12,619/12,619), 95.8% of audited money dispatchers carry durable guards with zero missing files, residual assertive fabrication is reduced to an enumerable ~25–45 sites, and the payment-scoped test surface is green except 5 documented stale assertions.** The remaining work is adjudication, not discovery — every open item above has a named owner or a named next pass.
