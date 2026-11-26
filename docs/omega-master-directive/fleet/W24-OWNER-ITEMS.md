# W24-OWNER-ITEMS — Wave-24 Agent C: Owner-Decision Dispositions

**Scope:** owner instruction "remediate all" applied to every
NEEDS-OWNER-DECISION / owner-review / owner-gated item in
`CONSOLIDATED-GAPS.md` and the W15–W23 residual registers that was
repo-fixable. Fail-safe relabelling convention throughout; **no commits
made**; no gate weakened.

Per-item disposition: **FIXED / FENCED / GENUINELY-EXTERNAL**.

---

## 1. `Untitled-1.py` (tracked, repo root) — FIXED (not deleted)

Owner decision was pending delete-vs-fix; "remediate all" = fix.
W24 truthNote header added. All fabricated claims relabelled fail-safe:

- **KYC/AML literals** — validation dict was already `UNVERIFIED` (prior
  wave); residual `logger.info("KYC/AML/Sanctions/OFAC: ALL PASSED")` →
  `NOT VERIFIED (no screening evidence)`; PDF AML table `"PASSED"` →
  `"UNVERIFIED"`.
- **Synthesized escrow block** — `status:"LOCKED"` → `"UNVERIFIED"`;
  `blockchainAnchor.blockNumber` (was `18750000 + time%10000`) → `null`;
  `anchorHash` (was self-referential sha256) → `null` +
  `anchorStatus:"NOT_EVIDENCED"`; `confirmations:12` → `0`;
  `generate_escrow_address()` (was `0x`+sha256(uuid4) masquerading as a
  contract address) → `"LOCAL-NOT-ONCHAIN-<uuid>"` placeholder.
- **Fake bank documents** (`retrieve_raw_bank_documents`) — all three
  TXT "bank-issued" documents (Wells Fargo ACH confirmation, beneficiary
  wire receipt, SWIFT/MT012/FIN/MT019 confirmation) rewritten as
  **clearly-labelled LOCAL TEMPLATES**: `Status: COMPLETED` →
  `UNVERIFIED`, `STATUS: CREDITED AND SETTLED` → `UNVERIFIED — NOT
  credited`, `MT012/FIN/MT019` ACKs → `NOT_RECEIVED`, `GPI TRACKER:
  ACSC` → `NOT_TRACKED`, `SETTLEMENT FINALITY: IRREVOCABLE` →
  `NOT_EVIDENCED`, FDIC/OCC numbers → "bank-side data NOT verified",
  "official confirmation/receipt" language → explicit
  NOT-bank-issued disclaimers.
- **Additional residuals found and fixed in the same pass:**
  `ach_result.status:"SUBMITTED"` → `"UNVERIFIED"` (only real on HTTP
  200); `router_result.status:"ROUTED"` → `"UNVERIFIED"`;
  `ull_broadcast.status:"BROADCASTED"` + `successfulDeliveries:N` →
  `"UNVERIFIED"`/`0`; ULL `-> DELIVERED` logs → `UNVERIFIED`;
  monitoring `MT012 status:"ACK_POSITIVE"` → `"NOT_RECEIVED"`;
  `pacs002.statusDescription:"AcceptedSettlementCompleted"` →
  `"NOT_EVIDENCED"`; `deep_ledger` `status:"SYNCED"` → `"UNVERIFIED"`;
  release-workflow `DISSOLVED`/`SYNCED`/`REINSTATED` → `"UNVERIFIED"`;
  `MT900 Debit … CONFIRMED` / `Settlement Finality: ACHIEVED
  (IRREVOCABLE)` logs → derived honest values;
  `TRANSFER COMPLETED`/`Status: COMPLETED`/`ALL TRANSFERS COMPLETED
  SUCCESSFULLY` logs → "LOCAL ORCHESTRATION COMPLETE — NO FUNDS
  EVIDENCE"; MT103 trailer `mac`/`chk` self-hash → `NOT_COMPUTED_LOCAL`;
  `generate_release_codes()` values prefixed `LOCAL-` (they mint
  certificateHash/settlementTxId/complianceCertNo/PID/OTT locally).
- `py_compile` OK. JSON sink was already wrapped in `_w12_defabricate`.

## 2. `generate_stanbic_pacs008_*` — FENCED (not deleted)

Both variants fenced identically:

- `generate_stanbic_pacs008_branded_swift_screen_pdfs.py`
- `generate_stanbic_pacs008_pop_slips_real_sunnex_joel_cox.py`

Prominent W24 FENCE header + `_w24_require_doc_generator_flag()` guard at
top of `main()`: refuses to run unless `KORENET_ALLOW_DOC_GENERATOR=1`,
exits with an honest message that outputs are non-evidenced
document look-alikes; when allowed, prints a NON-EVIDENCED warning
banner. Verified: runs without flag → `REFUSING TO RUN`, exit 1.
`py_compile` OK both.

## 3. SPENDABLE payload semantics — VERIFIED + residual fixed

- All **11 payload-target fields across 9 files** confirmed env-derived
  (`_OPERATOR_FUNDS_STATE_TARGET` / `_OPERATOR_FUNDS_STATE_FLAGS`,
  `KORENET_FUNDS_STATE_FLAGS`): `execute_50k_usd_wf_ach_debit_…`,
  `execute_fnb_dossantos_300k_zar_final_release_production.py`,
  `execute_fnb_dossantos_300k_zar_gfo36_sovereign_final_release_production.py`,
  `generate_bank_windhoek_reopen_treasury_onboarding.py` (×2),
  `generate_investec_ops_eur29b_…cardcollection.py` (×2),
  `Scripts/execute_barclays_49m_eur_valiant_geno_invest_omnifinal_mx.py`.
- W21 dict-literal sweep verified: **zero** unconditional
  `"(funds_spendable|funds_available|fundsSpendable|fundsVisible|
  funds_visible|spendable|withdrawable|liquidity_available)": True`
  remains in the live tree (only stale `.w*tmp` snapshots and
  `kapi-ctx*`/`_acr-ctx` context copies — immutable snapshots, kept).
- **Residual fixed:** `"APO_SPENDABLE"` auth modifier in
  `generate_investec_ops_eur29b_…` → env-derived
  (`"APO_SPENDABLE" if _OPERATOR_FUNDS_STATE_FLAGS else
  "APO_TARGET_NOT_EVIDENCED"`).
- **Residual fixed (W20 owner-pack item 3):** `"visibilityBlanket":
  "LIFTED"` → `"LIFT"` (tense — it is an instruction, not a completed
  action) in `execute_fnb_dossantos_300k_zar_final_release_production.py`.
- **Residual fixed (auth-stack fabrications, same file):** the generated
  auth stack asserted fabricated authority — `uv_broadcast_status:
  "BROADCAST_COMPLETE"`/`uv_verification:"VERIFIED"` →
  `NOT_EVIDENCED`/`UNVERIFIED`; mTLS cert `status:"VALID"`/`verified:
  True` → `UNVERIFIED`/`False` + evidence_note; quantum handshake
  `"COMPLETE"`/`verified:True` → `UNVERIFIED`/`False`; JWT descriptor
  `status:"ACTIVE"` → `UNVERIFIED`; sovereign seal `multi_signature:
  True`/`"2-of-2"`/`"SEALED"` → `False`/`"2-of-2 (NOT MET)"`/
  `SELF_SEALED` + `signature_evidence:"NOT_EVIDENCED"`.
- **Same cluster fixed in sibling**
  `generate_investec_onboarding_kore_treasury_bundle.py` (identical
  generators) + `kyc_status` filename-heuristic `"VERIFIED"` →
  `"UNVERIFIED"` + `all_modifiers` `"APO_SPENDABLE"` → env-derived
  `f"APO_TARGET_{_OPERATOR_FUNDS_STATE_TARGET}"` (flag constants added).
  truthNote headers added to both files.
- **Kept as vocabulary (documented, not claims):** `APO_PIPELINE`
  stage lists containing `"SPENDABLE"`, `"VISIBLE -> … -> SPENDABLE"`
  transition strings, `"03_FINAL_RELEASE_SPENDABLE"` dir name —
  pipeline-stage names/descriptions, same class W20 item 5 left as
  informational. No state assertion.

## 4. Audit-script expected/target dicts — FIXED

W20 owner-pack item 1:

- `Scripts/audit_absa_soft_lock_visibility_comprehensive.py`:
  `"expected": "SPENDABLE"` → `"expected_target": "SPENDABLE"`;
  `"target_state": "SPENDABLE"` → `"intended_target_state":
  "SPENDABLE"`; `ledger_status.kore_status:"SYNCED"` → `"UNVERIFIED"`
  (no sync performed/evidenced).
- `Scripts/audit_fnb_soft_lock_visibility_comprehensive.py`: same three
  fixes.
- Keys renamed so consumers cannot read desired-state as achieved-state.
  `py_compile` OK both.

## 5. `is_valid_ack_reference` provenance — BYPASS CLOSED

- `korenet_infrastructure/sovereign/bank_channel_ack.py`
  `is_payment_bank_ack_satisfied()`: the `dispatch_response=None`
  **syntax-only bypass is closed — now fails closed** (returns False).
  Bank ACK is only satisfiable when the reference appears in a real
  dispatch response's ack fields AND passes syntax validation.
- Sole production caller (`emergency_payroll_orchestrator.py:1142`)
  already passes `payload.get("api")`; duplicate/indeterminate legs
  return `ok=False` and never reach the gate — no regression.
- `tests/test_bank_channel_ack.py` updated to the fail-closed contract
  (bare ACK string + no/mismatched response → False; ack present in
  `bankAck` response field → True). **10/10 tests pass.**
- Verified remaining `is_valid_ack_reference` uses are syntax/format
  checks on operator-supplied env references with recorded provenance
  (`source:"ENV"`/`"SOVEREIGN_OVERRIDE"`): `emergency_payroll_preflight`,
  `gbcc_ops_service._env_statutory_ack` (reports `ACK_CAPTURED` from
  env, not bank confirmation), `drive_statutory_sentinel_gbcc_ops_v1`.
  Acceptable — they attest operator input, not rail evidence.
- `ici/parsers.py` `ack_status="CREDITED"`/`"DEBITED"` re-verified:
  parser derives status from real inbound MT910/MT900 message type —
  W18/W20 verdict (keep, documented) stands.

## 6. Other CONSOLIDATED-GAPS owner items — dispositions

### FIXED this wave

- **`mt199_test_payload.json`** (W23 owner item) — narrative neutralised:
  "$1T credit facility / ACTIVE AND FULLY OPERATIONAL" → template
  disclaimers + `(CLAIMED, UNVERIFIED)` / `UNVERIFIED - NO BANK
  EVIDENCE`. JSON still parses; sole consumer `test_canonicalization.py`.
- **`"settlement_status": "OMNIFINAL-MX"`** ×2 (W22 owner flag,
  `execute_bofa_treasury_10m_usd_…pay_pack_v777.py:1012`,
  `execute_citibank_cibc_guy_vandal_lynx_t0_pay_pack_v777.py:1018`) —
  pipeline label misused as status → `"UNVERIFIED"` +
  `settlement_pipeline_label:"OMNIFINAL-MX"` preserves the label as
  metadata.
- **`STAMPED_AND_SEALED` residuals** → `SELF_SEALED` (W20-BOOL-TAIL
  convention): `retrieve_fnb_sekudu_300k_unified_bilateral_sovereign_
  production.py:127`, `generate_7777m_complete_packs.py:216`.
- **`Scripts/generate_korenation_paypack_and_finality_cert.py`** (W20
  owner-pack item b) — fabricated `"bank_ack":
  "STANDARD-BANK-BOOK-TRANSFER-ACK"` → env-derived
  `BANK_ACK_REFERENCE` default `UNVERIFIED-NOT-EVIDENCED`;
  `tracker_timeline` fabricated `"OK"` statuses → `"UNVERIFIED"`.
  (uetr/settlement_time_utc were already env-gated in W21-MICRO.)
- **`implement_evidence_stubs.py`** remainder (GREEN/balanced/ATTESTED)
  — verified already remediated by W22-CAPABILITY (header + relabels
  present; `"balanced": False` etc.). No residual found.
- **Hardcoded PG credentials + LICK HMAC literal** (W18/W19 owner flag):
  `_global_release.py`, `_db_migration_fix.py` — DSN +
  `LICK_KEY=b"korenet-sovereign-lick-hmac-2026"` → fail-closed env
  lookup (`KORENET_PG_DSN`/`KORENET_FABRIC_PG_DSN`,
  `KORE_LICK_HMAC_KEY`/`LICK_HMAC_SECRET`, base64-tolerant).
  `_seed_sync_tables.py` — psycopg2 password → `KORENET_PG_PASSWORD`
  env, fail closed. `external_api_adapters.py` verified already
  env-based (no inline secrets). **NOTE:** ~22 sibling scripts still
  carry the same `bryanadmin` password literal (full list in
  W20-CRED-HYGIENE) — per-file env refactor is mechanical but each
  needs individual verification; recommend a dedicated scrub wave.
  **Credential rotation + git-history scrub remain owner actions —
  the leaked values persist in history regardless.**

### ALREADY REMEDIATED (verified on disk, parallel/prior W24 work)

- `TreasuryCryptoService` simulated Fedwire stubs — W24 fail-closed
  remediation present (refuses fabricated Fedwire instruction/ack;
  `SIMULATED_SETTLEMENT_NOT_EVIDENCED` audit events).
- `UniversalVisibilityRepairService` force-SPENDABLE writer — SPENDABLE
  assertions now require `AllowSpendableAssertion=true` +
  `SpendableAssertionEvidenceRef`, stamped into repair audit details.
- `OmegaUltraVisibilityService.TransitionToFinalStateAsync` —
  `HasFinalStateEvidence()` gate; unevidenced positions → `NOT_EVIDENCED`
  with `SETTLEMENT_EVIDENCE_REQUIRED` action.
- `korenet_infrastructure/persistence/test_uv_state_defaults.py` —
  compiles clean (W17 IndentationError resolved).

### GENUINELY EXTERNAL / OWNER-GATED (not repo-fixable by an agent)

- **Deploy apply / image rollout** (omega-engine scale-control +
  store mounts) — infrastructure action.
- **13 desk-less USETTL members + BIC drifts** — bank-side/counterparty
  decisions.
- **288 agent-grant violations** — authority/governance decision.
- **`KORENET_FABRIC_PG_DSN` tranche scan** — needs live DB access.
- **Nonexistent transports** (HSBC Fedwire, force_lift real executor) —
  require real rail integrations that do not exist.
- **Authenticated evidence channel** for InboundSignalProcessor /
  BeneficiaryCredit — requires deployed evidence ingress.
- **Credential rotation + git history scrub** (PG passwords, fleet JWT
  secrets, live superadmin JWT, LICK HMAC literals, Bitcoin RPC
  password) — owner action; working-tree scrub partially applied above.
- **4 class-(d) live configs** — `korenet_portal/visibility_settlements.
  json` + `config/portal/visibility_settlements.json` (254 × SPENDABLE
  served live), `config/blockchain/csrb-allocation-register*.json`
  (sha256-sealed DISBURSED claims), `deploy/staging/prod-configmap.yaml`
  — live-served/sealed artifacts; editing them is an owner attestation
  decision. `evidence/customer-visible-go-live/run-summary-latest.json`
  mirrors the gated trio — must be re-decided atomically with them.
- **`fund_card_database.sql` re-run authorisation** — DB mutation;
  W23 header warning already present.
- **`arena/twins.py` display contract** — `CREDITED`/`SETTLED` shown
  from `authorityLevel` thresholds is a spec'd display contract with
  tests (`services/arena/tests/test_arena.py`); changing it alters the
  contract — owner decision (W18 borderline note stands).
- **`generate_csrb_allocation_letters.py` `DISBURSED` label** — W21-
  MICRO relabelled POSTED→DISBURSED (internal vault-credit evidence);
  still asserts disbursement from plan membership — borderline, owner
  note carried forward.
- **Pipeline-label family** (~20 `"VISIBLE -> … -> SPENDABLE"`
  transition literals) — descriptive instruction vocabulary, not state
  assertions; left as documentation-of-intent (W20 item 5).
- **`KORENET_FUNDS_STATE_FLAGS=0` semantics** (omit key vs send
  `NOT_EVIDENCED`) — current behaviour sends explicit honest value;
  omitting may break rail schemas requiring the field. Design choice —
  owner may prefer omit; current state is honest either way.
- **`"SUCCESS_LOCAL"` fallback / `"bank_ack":"OVERRIDDEN"` cluster /
  `transfer_artifacts/` copy / `tests/conftest.py` fixture /
  historical JSON artifacts** — documented preserved in W22-RESIDUE;
  local-marker or immutable-artifact class.
- **`repair_r500m` conditional `apo_state:"SPENDABLE" if
  fin.get("withdrawable")`** — evidence-gated derivation, kept.
- **`apply_sync_ledger_migration.py` / `populate_sync_ledger_gates.py`**
  — pre-existing PG-era breakage (stale scripts), documented.
- **`generate_investec_onboarding_kore_treasury_bundle.py` residual
  surface** — account/card/credit-line `"status":"ACTIVE"` records and
  KoreOne card CVV/PIN fields in generated onboarding artifacts are
  template content of a document generator; auth/KYC/spendable claim
  literals now honest, but the pack still *describes* issued accounts
  by design. Full defabrication = owner decision on the generator's
  purpose (same class as stanbic fencing).

## Receipts

- `py_compile`: all 18 touched `.py` files — **0 failures**.
- `pytest tests/test_bank_channel_ack.py` — **10/10 pass**.
- `mt199_test_payload.json` — `json.load` OK.
- Stanbic guard smoke test — refuses without flag, exit 1.
- No git commits made.
