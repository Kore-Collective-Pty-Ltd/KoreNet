# W22-ARTIFACTS — triage inventory of claim-vocabulary in non-Python artifacts

**Wave:** 22 · **Agent:** W22-C · **Mode:** READ-ONLY triage (no files modified, no commits)
**Scope:** `*.json`, `*.jsonl`, `*.yaml`, `*.yml` artifacts carrying fabricated financial-status
vocabulary, plus non-Python (`*.cs`, `*.ts`, `*.tsx`, `*.ps1`, `*.sh`, `*.sql`) carriers.

## Method

- Universe built from `git ls-files` (tracked files only), excluding `node_modules`, `.git`,
  `.w*tmp`, `kapi-ctx*`, `_exec-buildctx`, `.wt-pr2`, `_verify_main`, `_publish*`, `_acr*ctx`,
  `.acr-*ctx`, `.stubs`.
- Two git-grep passes over `*.{json,jsonl,yaml,yml}`:
  - **Strict:** `"(status|state)" : "(SETTLED|SPENDABLE|BANK_ISSUED|beneficiary_credited|COMPLETED|POSTED|CONFIRMED|CREDITED|RELEASED)"` → **812 files**
  - **Broad:** key-agnostic `*status*/*state* : "(…|FUNDED|DISBURSED)"` → **1,457 files** (superset; used for classification)
- Non-Python pass: `"(SETTLED|SPENDABLE|BANK_ISSUED|beneficiary_credited)"` literal + broader vocab
  across `*.cs *.ts *.tsx *.js *.ps1 *.sh *.sql`.

## Headline counts

| Class | Count | Notes |
|---|---|---|
| (a) Historical evidence / immutable records | **~1,440** | Dated execution outputs, receipts, audit packs. Stay as-is. |
| (b) Test fixtures / test payloads | **~5** | No `tests/` JSON/YAML fixtures carry claim vocab; offenders are root-level stray payloads. |
| (c) Generated templates / seed / regenerating reports | **~6 paths** | Fixable at source — generators verified to exist. |
| (d) Live config asserting financial state | **~4 paths** | Owner-gated — see below. |

---

## Class (a) — historical evidence artifacts (KEEP AS-IS)

~1,440 files. These are timestamped execution outputs, receipts, forensic packs and portal
records — immutable history, not live assertions. Representative groups (full set = the 1,457-file
broad-match list minus classes b/c/d):

- `artifacts/` (175): `artifacts/payroll-audit-pack/**`, `artifacts/emergency_payroll/**`,
  `artifacts/sovereign_credit_line_confirmations/**`, `artifacts/employment-contracts/**`
- `docs/` (111): `docs/global_release_lift_blanket/**`, `docs/ledger_deposits/**`,
  `docs/transfers/**`, `docs/overdraft_bw_maiden_20m/**`, `docs/deposits/**`, `docs/facilities/**`,
  `docs/payments/**`, `docs/accounts/**`, `docs/dissolution_operations/**`,
  `docs/investec_dissolution_operations/**`, `docs/multi_bank_treasury_ncd/**`, …
- `evidence/` (39): `evidence/customer-visible-go-live/**`, `evidence/sovereign-liquidity/**`
- `deliverables/` (6): `deliverables/settlement-7777m/**`, `deliverables/settlement_audit_20250926_pub.json`,
  `deliverables/szl-settlement-status/settlement_status_manifest_*.json`, `deliverables/transactions/KORE-TXN-*.json`
- `deployments/sovereign_evidence/**` (15), `genesis_master_output/**` (50), `corporate_ncds/**` (47),
  `koreid-portal/koreid-backend/app/data/execution_results_*.json` (22 — **live-served read model**,
  loaded by `koreid-portal/koreid-backend/app/main.py:412-415`, but they are historical execution
  records; recommend keep + annotate only if owner wants portal disclaimers)
- Root-level dated dirs (~600 files): `*_results_*.json`, `*_summary_*.json`, `FNB_Treasury_*`,
  `bounce_linglan_*`, `barclays_*`, `citibank_*`, `gbcc_*`, `gfo_replay_*`, `ABSA_*`,
  `100m_usdt_erc20_proofs_20251226/**`, `Receipts/*.json` (runbook receipts — `status: COMPLETED`
  refers to runbook execution, not money movement), `output/**`, `reports/**`,
  `Documentation/IBAN_Transfers/*execution_record.json`, `Documentation/**`
- Config records that are receipts/proposals, not live state assertions:
  - `config/pipeline-project-trading-handoff-receipt.json` — `finalDecision: APPROVED` receipt,
    referenced by `estate/generated_unit_audit_index.json` + `OMEGAFINAL-LIBRARY/control/*`
  - `config/trading/pipeline-project-trading.proposal.yaml` — `status: ISSUED` proposal record
- Executed one-shot DB backfills (already run; re-run would rewrite claims — flag, don't edit):
  - `deliverables/paypack777-zar-2x200k/backfill_resync_zar_2x200k_20261009_tsql.sql` — inserts
    `'SETTLED'` rows into `uv_sync_ledger` (lines ~53-62, 161-173)
  - `deliverables/szl-settlement-status/backfill_resync_szl_20261008_tsql.sql` — same pattern (~44-53)

**Legitimate vocabulary (NOT fabricated claims — do not touch):**
`Operations/TransactionRealignment/sql/*.sql` (diagnostic/repair queries using status enums),
`Fabric.Data/Migrations/*.sql` + `Infrastructure/k8s/migrations/*.sql` (CHECK-constraint status
enums), `Infrastructure/monitoring/reports/bitcoin_monitoring_*.json` (monitor health statuses —
see class c for the `*_latest` variant).

---

## Class (b) — test fixtures / stray test payloads (FIXABLE, small)

No JSON/YAML under `tests/` matched claim vocabulary (`tests/koreid_offspec_baseline.json` is a
KoreID-minting ratchet list — unrelated; `apps/korekyc/tests/fixture.mjs` — clean). The flagged
`tests/conftest.py` is Python (prior-wave scope). Stray root-level test payloads:

| Path | Fields carrying vocab |
|---|---|
| `_recon_test_emps.json` | employee/recon records with settlement status fields |
| `_recon_test_out/employee_final_recon.json` | same — generated output of `_recon_test_emps.json` run |
| `mt199_test_payload.json` | MT199 test message ("PROOF OF FUNDS - CREDIT LINE NOTIFICATION") |
| `Citibank_600M_Fedwire_Groth_Law_20260109_144426/test_transfer_result.json` | `status` fields in a test-transfer result (sibling dated dir = class a) |

**Verification:** `_recon_test_out/` is produced by a recon script run — treat the `_out` file as
regenerable (class c behaviour) and `_recon_test_emps.json`/`mt199_test_payload.json` as fixtures.
Recommend wave-23 either moves these under `tests/fixtures/` with honest statuses or deletes the
strays.

---

## Class (c) — generated templates / seed data / regenerating reports (FIXABLE AT SOURCE)

Generators **verified to exist**:

| Path | Claim-vocab fields | Generator / consumer |
|---|---|---|
| `templates/final_ncd_template_config.json` | `visibility_state: "SPENDABLE"`, `node_desk_status: "FINAL"`, `local_post_status: "FORCE_POSTED"`, `gfo_status: "COMPLETED"`, `last_mile_status: "CLOSED"`, `sweep_status: "SWEPT"`, `visibility_pipeline_progression` | Self-declares `"generator_script": "generate_caisse_financial_group_ncd_pack.py"` — fix template defaults |
| `ITT-Transmission-Settlement-Escrow/templates/settlement-callback-template.json` | `"status": "SETTLED"`, `bank_proof.*` fabricated proof block, `bank_signature` | Callback template — sample payload should be `PENDING`/`INSTRUCTION_ONLY` or marked `EXAMPLE` |
| `NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/absa_500m_zar_call_confirmation.json` | call-confirmation status fields | `examples/` seed — relabel as example |
| `Scripts/operations/example_settlement.json` | settlement transactions w/ status fields (`SETTLEMENT-20251021-EXAMPLE` id) | Example payload shipped in ops toolkit |
| `Infrastructure/monitoring/reports/bitcoin_monitoring_latest.json` | monitoring `status` fields (error/warning — borderline vocab) | `*_latest.json` regenerates; dated sibling `bitcoin_monitoring_20251019_015302.json` = class a |
| `artifacts/emergency_payroll/orchestration-latest.json`, `artifacts/emergency_payroll/quorum-live-disbursement-latest.json`, `evidence/customer-visible-go-live/run-summary-latest.json` | `*-latest.json` snapshot pointers carrying claim fields | Regenerable snapshots of dated runs — verify producer scripts before edit |

Note: `Scripts/credit_line_activation/bank_activation_complete_fixed.json` and
`bank_activation_results_fixed.json` live under `Scripts/` but are **historical outputs**
(`local_post_status: "FORCE_POSTED"`, `completionStatus: "UNCONFIRMED_NOT_EVIDENCED"`) — class (a),
recommend relocation out of `Scripts/` in a cleanup wave rather than editing.

---

## Class (d) — live config asserting financial state (OWNER-GATED)

| Path | Why owner-gated |
|---|---|
| `korenet_portal/visibility_settlements.json` | **Customer-facing settlement truth.** 254 settlements asserted `"status": "SPENDABLE"` (+`portalVisibility`, `confirmation_code`, `settlement_time`). Generated by `Scripts/promote_emergency_payroll_customer_layer_omega777.py:71-72,580` and `Scripts/execute_customer_visible_full_stack_go_live_v1.py:46-47,156`, then **served live** by `api/fastapi/visibility_endpoints.py:62-64` and `KoreNet.API/Controllers/CustomerLayerSettlementsController.cs:178-180`. Editing/regenerating changes what customers see as spendable money — requires owner decision on whether the APO/visibility claims are real. |
| `config/portal/visibility_settlements.json` | Second copy of the same registry (same generators, same consumers). Must be changed atomically with the `korenet_portal/` copy or the two served views diverge. |
| `config/blockchain/csrb-allocation-register.v1.25-amendments.json` | Sealed register (`seal.sha256` over canonical JSON). ALLOC-209 asserts `"status": "DISBURSED"` and notes claim `SETTLED, is_spendable=1` with seeded `fabric.Vaults`/`VaultBalances` rows (ZAR 1,000,000,000). Any edit breaks the cryptographic seal → owner must re-seal or reject. |
| `deploy/staging/prod-configmap.yaml` | Live deploy manifest embedding full script payloads (`data:` keys) that contain `"status": "SETTLED"`, `"confirmation_status": "CONFIRMED"` literals (~211 claim-vocab hits). Changing it changes deployed staging behaviour — owner-gated; also regenerates from whatever produced the manifest. |

Related live-config consumers that make (d) non-mechanical: `config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml`,
`rb-consolidated-payroll-realise-accounts-today-v1.yaml`, `rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml`,
`config/deals/finality-evidence-pack.yaml` — these reference the SPENDABLE pipeline/runbook flow;
their vocab is pipeline-state (VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE), i.e. legitimate state-machine
language, not fabricated per-transaction claims.

---

## Non-Python fabricated-literal inventory

### `*.cs` — 271 files carry `"SETTLED"`/`"SPENDABLE"` string literals

Sampled matches are **overwhelmingly legitimate status vocabulary**, not fabricated per-record
claims: `UvStates`/`coreStatusFilter` arrays (`Common.Fabric/Services/*Orchestrator.cs` — ~40
orchestrators share the identical block), `GenesisReconcilePlanner.cs:381` completed-status list,
`LickAuthenticationMiddleware.cs:170` APO-state list, SQL-status comparisons
(`GenesisReconcileDataServices.cs:196` `status == "POSTED" || status == "SETTLED"`).
**No `"status": "SETTLED"` JSON-style fabricated literals found** in the non-ctx C# estate —
consistent with prior-wave remediation. Borderline spot-check for wave-23:
`Common.Fabric/DLT/SASWITCHClient.cs:100` (`Status = _options.EnableRealTimeSettlement ? "SETTLED" : "PENDING"`
— flag-driven claim; verify `EnableRealTimeSettlement` semantics) and
`Common.Fabric/Genesis/GenesisEcosystemEnhancementOrchestrator.cs:2198` (`FinalStatus = Success ? "SETTLED" : …`).
Recommend: targeted audit of status-*assignment* literals only, not bulk relabel.

### `*.ts` / `*.tsx` — 4 files

| Path | Assessment |
|---|---|
| `frontend/src/components/JPMorganTreasuryBlackscreen.tsx` | **Fabricated-literal carrier.** Hardcodes `apoState: "SPENDABLE"` (lines 142,156,236,309,342), `status: "SETTLED"` (191,200,251), fake sync hashes/timestamps in a dashboard component. Fixable — same class of defect prior waves fixed in Python. |
| `KoreNet.QuantumV13/dashboard/src/engine.ts`, `types.ts`, `components/RoutingMap.tsx` | Simulation/demo engine (`TxState` union, `events.push({step:"SETTLED"})`) — legitimate UI sim vocabulary; low priority, optionally mark as demo. |

### `*.sql` — vocab present, almost all legitimate

- Legit: `Fabric.Data/Migrations/*.sql`, `Infrastructure/k8s/migrations/001_*.sql` (CHECK
  constraints), `Operations/TransactionRealignment/sql/0*.sql` (reconciliation queries).
- Executed backfills (class a, re-run risk noted above): the two `deliverables/*/backfill_resync_*_tsql.sql`.

### `*.ps1` / `*.sh` — fabricated-literal generators + ops scripts

| Path | Assessment |
|---|---|
| `_fix_sovereign_stubs.ps1`, `_fix_sovereign_stubs2.ps1`, `_fix_sovereign_stubs3.ps1`, `_fix_sovereign_stubs4.ps1`, `_fix_sovereign_remaining.ps1` | **Fabricated-literal injectors** — one-off root scripts that write `apoState = "SPENDABLE"`, `pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE"` C# stubs into services (e.g. `_fix_sovereign_stubs.ps1:37`). Historical patch scripts; recommend delete-or-quarantine in cleanup wave — they are a re-fabrication vector if re-run. |
| `execute_18m_zar_standaard_agape_t0.ps1` | Ops script printing "18M ZAR AGAPE T+0 SETTLEMENT COMPLETED SUCCESSFULLY" etc. — display claims; historical ops script (class a). |
| `check_vault_balance_quick.ps1:24` | Prints "PAYMENT SETTLED!" — check whether it asserts vs. reports real balance before relabelling. |
| `Scripts/credit_line_activation/*.json` outputs | See class (a) note. |
| Remaining ~20 `.ps1`/`.sh` hits (`apply_settlement_patch.sh`, `sovereign-global-kore-upgrade*.sh`, `execute-production-deployment.sh`, etc.) | Contain vocab in comments/echo strings — spot-check only; no JSON-status fabrication pattern found. |

`*.py` files under `Scripts/` (~150 hits) were already covered by prior waves' relabelling —
out of scope here.

---

## Recommended wave-23 scope

1. **Class (c) fixes (~6 paths):** relabel template/example defaults
   (`templates/final_ncd_template_config.json`, `ITT-Transmission-Settlement-Escrow/templates/settlement-callback-template.json`,
   `NCD_Issuance_Orchestrator_Pack/examples/**`, `Scripts/operations/example_settlement.json`) to
   `EXAMPLE`/`INSTRUCTION_ONLY`/`PENDING` semantics; verify `*-latest.json` producers before touching.
2. **Class (b) tidy (~4 paths):** relocate or delete stray test payloads
   (`_recon_test_emps.json`, `_recon_test_out/`, `mt199_test_payload.json`,
   `Citibank_600M…/test_transfer_result.json`).
3. **Non-Python fabricated literals:** `frontend/src/components/JPMorganTreasuryBlackscreen.tsx`
   (de-fabricate mock SPENDABLE/SETTLED data); quarantine `_fix_sovereign_stubs*.ps1` /
   `_fix_sovereign_remaining.ps1`.
4. **Owner gate (do NOT self-serve):** `korenet_portal/visibility_settlements.json`,
   `config/portal/visibility_settlements.json` (254 × SPENDABLE served to customers),
   `config/blockchain/csrb-allocation-register.v1.25-amendments.json` (sealed DISBURSED claim),
   `deploy/staging/prod-configmap.yaml` (embedded script payloads).
5. **Optional audit:** C# status-assignment literals (`SASWITCHClient.cs:100`,
   `GenesisEcosystemEnhancementOrchestrator.cs:2198`) — verify flag semantics, not bulk relabel.
6. **Leave alone:** ~1,440 class-(a) historical artifacts — they are the evidence trail;
   rewriting them would itself be fabrication.
