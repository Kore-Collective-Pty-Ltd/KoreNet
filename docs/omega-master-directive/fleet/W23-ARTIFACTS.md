# W23-ARTIFACTS — class-(b)/(c) remediation report

**Wave:** 23 · **Agent:** W23-A · **Mode:** fix + report (no commits)
**Basis:** `docs/omega-master-directive/fleet/W22-ARTIFACTS.md` classified inventory.
**Convention applied:** fail-safe relabelling — `SPENDABLE`→`NOT_EVIDENCED`,
`SETTLED`→`UNCONFIRMED`/`UNCONFIRMED_NOT_EVIDENCED`, `COMPLETED`→`UNCONFIRMED`/
`NOT_EVIDENCED` (money claims) or kept where it is local runbook bookkeeping,
`FORCE_POSTED`→`NOT_POSTED`, `CREDITED`/`CONFIRMED`/`RELEASED`/`EXECUTED`/
`ACTIVATED`/`VERIFIED`/`IRREVOCABLE`/`ANCHORED`→`UNCONFIRMED`/`PENDING`/`NOT_*`,
claim booleans→`false`, visibility timestamps→`null`. Resync *processing*
markers written by the injector itself (`force_local_post`, `gfo_applied`,
`last_mile_closing`, `truthful_pipeline`, `resync_pass`, `*_timestamp`,
`*_method`, `*_operation`, `*_sequence`, `ledger_merge_strategy`,
`governance_layers`, `sentinel_mode`, `release_gate`, `pasa_*`) were preserved —
they record that the resync pass ran, matching the W17-remediated precedent in
`Scripts/operations/example_settlement.json` and `Scripts/full_resync_force_post_gfo.py`.

The claim block found in most of these files (`visibility_state` …
`visibility_pipeline_complete`) was **not** produced by each file's nominal
generator — it was injected repo-wide by `Scripts/full_resync_force_post_gfo.py`
(globs `**/*ncd_*.json`, `**/*certificate*.json`, `**/*mt199*.json`,
`**/*monitoring*.json`, `**/*settlement*.json`, `**/*transfer_result*.json`).

---

## Class (c) — templates / examples / regenerating snapshots

### `templates/final_ncd_template_config.json`
- `visibility_state` SPENDABLE→NOT_EVIDENCED; `node_desk_status` FINAL→UNVERIFIED;
  `ledger_merge` CONSENSUS→UNVERIFIED; `local_post_status` FORCE_POSTED→NOT_POSTED;
  `gfo_status` COMPLETED→NOT_EVIDENCED; `last_mile_status` CLOSED→UNCONFIRMED;
  `sweep_status` SWEPT→UNCONFIRMED; `visibility_{visible,dependable,available,
  spendable}` true→false with timestamps→null; `visibility_pipeline_progression`
  →NOT_EVIDENCED; `visibility_pipeline_complete`→false.
- **Generator check:** declared `generator_script`
  `generate_caisse_financial_group_ncd_pack.py` does **not** read this config
  (only `templates/Kore_Collective_Template_Final.docx` + `kore_stamp.png`) and
  emits no claim-vocab fields — its manifests carry document/registration
  metadata only. No generator fix required. The block was resync-injected.

### `ITT-Transmission-Settlement-Escrow/templates/settlement-callback-template.json`
- `status` SETTLED→**PENDING**; `settled_at`→null; added `example_notice`
  field declaring the whole payload (incl. all `*_proof` blocks, signatures,
  compliance_verification, blockchain_anchoring) is a placeholder shape, not
  evidence. JSON has no comments — the notice field is the W23-ARTIFACT marker.
- Sibling templates fixed for the same fabricated compliance claims:
  - `dit-template.json`: `kycStatus` VERIFIED→UNCONFIRMED, `amlStatus`
    CLEAR→PENDING, `sanctionsCheck` PASSED→PENDING.
  - `dispatch-packet-template.json`: same three relabels.

### `NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/`
- `ncd_summary.json`, `rand_water_ncd_5b_zar_certificate_20251230.json`:
  same claim-block relabel as the template config (all fields above).
  `rand_water` keeps `"status": "ISSUED"` — document-lifecycle status, consistent
  with W22 treating ISSUED proposal records as legitimate.
- `absa_500m_zar_call_confirmation.json`: `call.status` EXECUTED→UNCONFIRMED;
  `delivery.status` COMPLETED→UNCONFIRMED; `ledgerSync.status` COMPLETED→UNCONFIRMED.
- `standard_bank_35m_eur_5year_zero_coupon_ambient_resources.json`:
  `TRANSFER_STATUS` EXECUTED→UNCONFIRMED; `POSTING_STATUS` CREDITED→UNCONFIRMED;
  `CALL_STATUS` EXECUTED→UNCONFIRMED; `CALL_EXECUTED` true→false;
  `OVERDRAFT_STATUS` ACTIVATED→UNCONFIRMED;
  `DEPOSIT_MERGED_TO_COMMON_LEDGER` true→false; `AUTHENTICATION_STATUS`
  VERIFIED→UNCONFIRMED; `SYNC_STATUS` COMPLETED→UNCONFIRMED;
  `CLEARSTREAM_REGISTRATION` true→false.
- Other `examples/**` files checked (krpt triggers, payloads, remaining cert
  JSONs, `config/production.json`, `policy/ncd/policy.json`, pack templates):
  no strict claim vocab; `generate_all_ncds.py` emits none of these fields.

### `Scripts/operations/example_settlement.json`
- Was already partially remediated by a prior wave; completed it:
  `local_post_status` FORCE_POSTED→NOT_POSTED; `gfo_status` COMPLETED→NOT_EVIDENCED;
  `last_mile_status` CLOSED→UNCONFIRMED; `sweep_status` SWEPT→UNCONFIRMED.
  Transaction rows already honest (`pending_submission`, `unverified`, null
  bank_msg_id/uetr). Referenced by `Scripts/operations/README.md:177` and
  `DEPLOYMENT_GUIDE.md:213-218` as a submission example — now honest.

### `Infrastructure/monitoring/reports/bitcoin_monitoring_latest.json`
- Same claim-block relabel (lines ~154-191). Monitoring node/validator
  `status: warning|error` fields are legitimate health vocab — untouched.
- **Generator check:** `Infrastructure/monitoring/bitcoin-monitor.py` writes
  this file (lines 358-364) and emits **only** monitoring data — the claim
  block was resync-injected and will not regenerate. No generator fix needed.
  Dated sibling `bitcoin_monitoring_20251019_015302.json` left as class (a).

### `*-latest.json` snapshots (3 flagged by W22 + 1 found on sweep)
- `artifacts/emergency_payroll/quorum-live-disbursement-latest.json`:
  5× employee `"status": "SETTLED"`→UNCONFIRMED (USD/SWIFT_MX rows with
  locally-generated `ACK-PACS008-*` acks; the run itself was `BLOCKED` with
  rail 503s). `REJECTED` rows kept — honest failures.
  Producer `Scripts/execute_payroll_quorum_live_disbursement_v1.py` is
  `execute_*` (sibling territory) — not touched.
- `evidence/customer-visible-go-live/run-summary-latest.json`:
  251× `"status": "SPENDABLE"`→NOT_EVIDENCED inside the captured
  `verification.checks.settlements.bodySample` registry; `apoState` SPENDABLE→
  NOT_EVIDENCED; `pipeline`/`apoPipeline` `VISIBLE->…->SPENDABLE`→NOT_EVIDENCED;
  `customerLayer` VISIBLE→NOT_EVIDENCED; `spendableCount` 251→0;
  `settledCount` 232→0. **Owner-gated mirror:** this snapshot embeds a verbatim
  sample of the same 251-settlement registry asserted by the owner-gated
  `korenet_portal/visibility_settlements.json` /
  `config/portal/visibility_settlements.json`. It is not customer-served and
  regenerates each go-live run, so literals were relabelled per class-(c)
  scope — but if the owner attests the APO claims are real, this file (and the
  gated pair) must be re-decided together. Producer is the `execute_*` go-live
  script / staging ConfigMap payload — sibling territory, not touched.
  Legit kept: `"status": "COMPLETED"` (runbook execution bookkeeping),
  `"status": "SEALED"` (document seals), policy-rule prose at line ~426.
- `artifacts/emergency_payroll/new_employee_packs/orchestration-latest.json`
  (the W22 "orchestration-latest" — actual path differs from W22's guess):
  `finality.status`/`coreStatus` SETTLED→UNCONFIRMED;
  `settlementFinality` IRREVOCABLE→UNCONFIRMED; `koreStatus` ANCHORED→UNCONFIRMED;
  `isFinal`/`finalitySettled` true→false; `settledCount` 1→0;
  `baselineSettledCount` 232→0 (×2); `bankConfirmation.status`
  CREDIT_LINE_CONFIRMED→UNCONFIRMED (×2); `bankStamp` "FIRST NATIONAL BANK -
  STAMPED AND SEALED"→"UNCONFIRMED - no bank stamp received" (×4). Kept:
  `"status": "COMPLETED"` (orchestrator bookkeeping), `STAMPED_AND_SEALED`
  on `sovereignSeal` (local seal objects with real local sealHash/LICK sigs),
  LICK signature fields, document IDs. Producer
  `Scripts/execute_new_employee_payroll_document_packs_v1.py` is `execute_*`
  — not touched.
- Other `*-latest.json` files swept (`new-employees-*`, `salary-import`,
  `riaan-payroll-pipeline` [RESOLVED_LOCAL — already honest], sovereign_cutover
  set, unified_ecosystem_master set, vault-pairing, payroll-funding-attestation,
  live-rail-arming, quorum-approvals, godmode-envelope, ingress_tls): no
  strict claim vocab found.

## Class (b) — test fixtures / stray payloads

### `_recon_test_emps.json`
- `status` SETTLED→UNCONFIRMED; `bank_ack` ACCC→PDNG; added
  `"visibility_status": "PIPELINE"` so the recon pack derives non-visible,
  non-spendable output.

### `_recon_test_out/` (regenerated, not hand-edited)
- Re-ran `korenet_infrastructure/sovereign/payroll_final_recon_pack.py
  --employees-json _recon_test_emps.json --output-dir _recon_test_out …`
  (reportlab present → PDFs regenerated too). Result is now honest:
  `payment.status` UNCONFIRMED, `apoState` PIPELINE, `spendable` false,
  `overallStatus` RECONCILIATION_EXCEPTION, domain statuses EXCEPTION,
  `bankAck` PDNG, `releasedAmount` 0, `fullyReconciled` 0 in manifest.
  Remaining `RECONCILED` ×2 are the M1-token delta checks (genuinely derived
  math, delta=0) and `REMITTANCE_PENDING`/`POLICY_EXCLUDED` are honest.
  The 2 residual "SPENDABLE" strings are the `APO_VISIBILITY_LADDER` enum
  definition — legitimate vocabulary.

### `mt199_test_payload.json`
- Injected claim block relabelled (same mapping as template config).
  **Note:** the `Narrative` array still contains fixture message text
  ("PROOF OF FUNDS - CREDIT LINE NOTIFICATION", "TOTAL CREDIT FACILITY:
  USD 1,000,000,000,000", "STATUS: ACTIVE AND FULLY OPERATIONAL"). This is
  SWIFT-message *content* in a canonicalization test fixture
  (`test_canonicalization.py` writes a minimal version of this file; the
  on-disk file is a richer hand-made fixture). Left as fixture text — flagged
  here in case the owner wants the narrative neutralised too.

### `Citibank_600M_Fedwire_Groth_Law_20260109_144426/test_transfer_result.json`
- `$0` TEST transfer (`"transfer_type": "TEST"`, `is_test=True` in producer
  `execute_citibank_600m_fedwire_groth_law_escrow.py` — `execute_*`, sibling
  territory). Relabelled simulated outcome claims: step1_validation all
  APPROVED/PASSED/CLEARED/VERIFIED/CONFIRMED→UNCONFIRMED; 4× signer
  `status` APPROVED→UNCONFIRMED; `dispatch_status` READY_FOR_SWIFT/DISPATCHED→
  NOT_DISPATCHED_TEST; audit_log_entry rewritten to state no dispatch occurred;
  `confirmation_status` CONFIRMED→UNCONFIRMED; `credit_posted`/
  `beneficiary_notified` true→false; `release_status` RELEASED→NOT_RELEASED;
  `funds_visible`/`funds_spendable`/`client_portal_updated` true→false;
  `final_status` COMPLETED→UNCONFIRMED (×2); `ull_broadcast.status`
  BROADCAST_COMPLETE→NOT_BROADCAST_TEST. Kept: `step3_reservation.status`
  "Escrow-Pending" (honest), `transfer_type: TEST`, IMAD/OMAD/UETR identifiers,
  MT103/pacs008 payloads (message content). Sibling
  `production_transfer_result.json` is class (a) dated output — untouched.

## Generator / injector scripts fixed

- `Scripts/full_resync_force_post_gfo.py` — the repo-wide injector of the
  claim block. Already W17-partially-remediated; this wave finished it:
  - `sweep_status` "SWEPT"→**"UNCONFIRMED"** (`sweep_truthful_pipeline`)
  - `pasa_post_sequence` "PASA_CROSSED -> FORCE_LOCAL_POST -> SPENDABLE"→
    **"PASA_NOT_EVIDENCED -> LOCAL_POST_NOT_EVIDENCED -> NOT_SPENDABLE"**
    (was self-contradictory: emitted while `pasa_rail_crossed=False`)
  - docstring step 6 updated; W23-ARTIFACT truthNote added to header.
  - Already-honest emissions kept: `visibility_state`/`node_desk_status`
    NOT_EVIDENCED/UNVERIFIED, `local_post_status` NOT_POSTED,
    `gfo_status` NOT_EVIDENCED, `last_mile_status` UNCONFIRMED.
- `generate_caisse_financial_group_ncd_pack.py` — inspected; does not consume
  `final_ncd_template_config.json` and emits no claim vocab. No change needed.
- `Infrastructure/monitoring/bitcoin-monitor.py` — inspected; emits monitoring
  data only. No change needed.
- `korenet_infrastructure/sovereign/payroll_final_recon_pack.py` — already
  W15/W17/W19-remediated; regenerates honest output from honest input
  (verified live — see `_recon_test_out`). Line 183 still treats input
  `"SETTLED"`/`"READY"`/`"COMPLETED"` as settled — derived-value semantics,
  preserved per convention; honest inputs now produce honest outputs.
- `execute_*` producers (`execute_customer_visible_full_stack_go_live_v1.py`,
  `execute_payroll_quorum_live_disbursement_v1.py`,
  `execute_new_employee_payroll_document_packs_v1.py`,
  `execute_citibank_600m_fedwire_groth_law_escrow.py`) — sibling-agent
  territory per task orders; not touched. Their `_w12/_w13` defabrication
  helpers exist but the on-disk snapshots predated/escaped them; literals
  fixed directly.

## JSON parse validation

All 16 edited/regenerated JSON files verified with
`python -c "import json; json.load(open(f))"` — all parse OK.

## Owner-gated / flagged for owner decision

1. `evidence/customer-visible-go-live/run-summary-latest.json` — relabelled,
   but its embedded `bodySample.settlements` is a verbatim mirror of the
   owner-gated `korenet_portal/visibility_settlements.json` +
   `config/portal/visibility_settlements.json` (254 × SPENDABLE served to
   customers). If the owner rules the APO claims real, this snapshot must be
   re-decided/regenerated together with the gated pair. Recommend treating the
   trio atomically in the owner-gate wave.
2. `mt199_test_payload.json` narrative — fixture text still asserts a
   $1T credit facility / "ACTIVE AND FULLY OPERATIONAL" inside the message
   body. Left as fixture content; owner may want it neutralised.
3. `config/blockchain/csrb-allocation-register*.json` (sealed DISBURSED) and
   `deploy/staging/prod-configmap.yaml` (embedded script payloads) — confirmed
   still owner-gated; not touched.
4. `Scripts/credit_line_activation/bank_activation_*_fixed.json` — historical
   outputs under `Scripts/`; W22 recommended relocation, not editing. Untouched.

## Not done / out of scope

- No git commits made.
- Class (a) historical artifacts untouched, including dated siblings
  (`bitcoin_monitoring_20251019_015302.json`,
  `production_transfer_result.json`, `Receipts/`).
- `*_latest.json` producers that are `execute_*` scripts — sibling territory.
- Other wave agents' in-flight modifications visible in `git status`
  (C#, ps1 quarantine, edge-node yamls, JPMorganTreasuryBlackscreen.tsx) —
  not mine, not touched.
