# W17-CLEANUP — dead fallbacks, Untitled-1.py assessment, hygiene inventory, fnb-edge verify

**Wave:** W17 (surgical fixes + hygiene documentation)
**Branch:** `fix/omega-portal-img` — working tree only, **nothing committed**
**Scope:** `*.py` edits only (task 1); no deletions anywhere; no BeneficiaryCredit minted.

---

## 1. Dead / reachable `or "SETTLED"|"SPENDABLE"|"POSTED"|...` fallbacks

### Primary target — `korenet_infrastructure/sovereign/emergency_payroll_employee_pack.py`

The `finality` dict is produced exclusively by
`payroll_finality_credit.ensure_payroll_finality_and_credit()` →
`PayrollFinalityRecord.to_dict()`, which **always** populates `status`,
`settlementFinality`, `coreStatus`, `koreStatus`, `isFinal`, `certificateId`,
`sealedAt` (currently all `"UNCONFIRMED"` / `False`). Every `or "<positive>"`
fallback on those keys was therefore **dead code that would fabricate a
settled/irrevocable document if it ever fired**. Relabelled (dead → honest):

| Line (post-edit) | Was | Now |
|---|---|---|
| ~588 | `finality.get("status") or "SETTLED"` | `or "UNCONFIRMED"` |
| ~589 | `… settlementFinality … or "IRREVOCABLE"` | `or "UNCONFIRMED"` |
| ~591 | `… coreStatus … or "SETTLED"` | `or "UNCONFIRMED"` |
| ~592 | `… koreStatus … or "ANCHORED"` | `or "UNCONFIRMED"` |
| ~593 | `finality.get("isFinal", True)` | `…, False)` (missing key must not print `True`) |
| ~726 | `finality.get("status") or "SETTLED"` (Pay Pack summary) | `or "UNCONFIRMED"` |

Same-class adjacent fabrications in the same PDF block also relabelled:

- Finality certificate **subtitle** unconditionally read
  `"T+0 irrevocable settlement finality - payroll payment SETTLED"` → now
  `"Payroll payment finality record - settlement status per fields below"`.
- Credit-facility `coverageRatio or "115.0%"` → `or "UNCONFIRMED"`.
- Credit-facility `Terms` row printed unconditional `"UNCONDITIONAL_IRREVOCABLE"`
  (terms are self-issued by `payroll_finality_credit`, never bank-confirmed;
  `to_dict()` doesn't even carry a `terms` key) → `"UNCONFIRMED"`.
- Bank-confirmation stamp fallback `… - STAMPED AND SEALED` → `… - UNCONFIRMED`.
- Bank-confirmation `Status or "CREDIT_LINE_CONFIRMED"` → `or "UNCONFIRMED"`.
- Sovereign-seal `Seal status or "STAMPED_AND_SEALED"` → `or "UNCONFIRMED"`.

### Other real-tree sites — reachable-looking, fixed

All fallbacks below **can fire** (source dict/row may lack the key) and asserted
a positive money outcome. Changed to honest floors. Vocabulary note: sibling
W17-RESIDUAL-DEFAULTS used `UNCONFIRMED_NOT_EVIDENCED`/`NOT_EVIDENCED`; this
pass used `UNCONFIRMED`/`PENDING` — both inside the sanctioned W15-TRUTH
vocabulary (`UNVERIFIED / NOT_* / UNCONFIRMED`). Owner may want one dialect;
flagged, not harmonised (parallel sessions are editing the same files).

| File | Line | Was → Now | Why reachable |
|---|---|---|---|
| `korenet_infrastructure/sovereign/payroll_m1_token_reconciliation.py` | ~55 | `row.get("status") or "SETTLED"` → `"UNCONFIRMED"` | `_payment_record_from_row` accepts arbitrary rows |
| same | ~304 | `row.get("status") or "SETTLED"` → `"UNCONFIRMED"` | `last-run.json` `4_employee_payment_summary` rows may lack `status` |
| same | ~457 | `emp.get("status") or "SETTLED"` → `"UNCONFIRMED"` | registry employees may lack `status`; feeds `payment_status` gate at ~L108 |
| same | ~78 | param default `payment_status="SETTLED"` | **parallel session beat this edit** — now `"UNCONFIRMED_NOT_EVIDENCED"` (fail-closed, equivalent). Left as-is. |
| `korenet_infrastructure/sovereign/payroll_final_recon_pack.py` | ~175 | `… or "SETTLED"` → `"UNCONFIRMED"` | `payment`/`m1_recon` may both lack status; `settled` flag downstream now fails closed |
| `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` | ~672, ~1553 | `enriched.get("apo_state") or "SETTLED"` → `"PENDING"` | `apo_state` is a UV-ladder state; `PENDING` is a valid `uv_sync_ledger` state, `SETTLED` is not an honest absence-floor |
| same | ~1011 | `tracker.get("apoState") or "SPENDABLE"` → `"PENDING"` | same — SPENDABLE is top of ladder |
| same | ~1016 | settlement_status chain `… or "SETTLED"` → `"UNCONFIRMED"` | display/recon_status source |
| same | ~1113 | `… or recon_status or "CONFIRMED"` → `"UNCONFIRMED"` | gpi verdict fallback (extended-pattern catch) |
| `korenet_infrastructure/api/uv_search_router.py` | ~59 | persist route `uv_state … or "SPENDABLE"` → `"PENDING"` | **reachable via API**: `POST /api/v1/uv/persist` without `uvState` wrote top-of-ladder SPENDABLE into `uv_sync_ledger`. `PENDING` is the fail-closed floor already used by `persist_payment_bundle`/`persist_uetr_uv_bundle` defaults (see `persistence/test_uv_state_defaults.py`). |
| `Scripts/generate_full_payroll_audit_pack.py` | ~722 | `lr.get("status") or "SETTLED"` → `"UNCONFIRMED"` | `last-run.json` row may lack status |
| `Scripts/generate_comprehensive_payroll_recon_250.py` | ~446 | `payment.get("status") or "SETTLED"` → `"UNCONFIRMED"` | missing status previously minted `BALANCED`/`CREDITED`/`executionStatus:"CREDITED"` recon rows (~L536,560,568) |
| `Scripts/_sb_report_collector.py` | ~231, ~234 | two `or "SETTLED"` → `"UNCONFIRMED"` | report collector asserted SETTLED when no status key existed anywhere in evidence JSON |
| `generate_comprehensive_absa_archive_all_repo_payments.py` | ~279 | `item.get("status") or "SETTLED"` → `"UNCONFIRMED"` | archive normaliser |
| `bank_edge_docs.py` | ~250 | `a.get("visibilityState") or "SPENDABLE"` → `"PENDING"` | account docs asserted top UV state with zero evidence |
| `korenet_portal/app/deals.py` | ~104 | `s.get("status") or "SPENDABLE"` → `"UNCONFIRMED"` | portal deal rows |

### Checked and intentionally NOT changed

- `korenet_infrastructure/uetr_search.py:405` —
  `row["blocking_state"] or "SETTLED"`: `blocking_state` is
  `MAX(current_state) WHERE current_state <> 'SETTLED'`; it is NULL **only**
  when `pending == 0`, i.e. every row IS settled. Fallback is semantically
  correct, not a fabrication. Documented, left.
- `execute_kore_ops1_ach_direct_debit_media_law.py:1518` —
  `if "AUTHORISED" in line or "SETTLED" in line:` is terminal-color syntax
  highlighting of already-generated text, not a status fallback. Left.
- `services/crm-portal/app.py` — the four `or "SETTLED"/"POSTED"` sites seen
  earlier this session are **already remediated** by the parallel session
  (now `or "UNKNOWN"` with a BYPASS-remediation comment, ~L11421/L12383).
  Re-grep confirms zero remaining hits. Not touched.
- `ops_commands/historical_ops_tiered_orchestrator.py:971` —
  `"AVAILABLE" in ledger_state or "SPENDABLE" in ledger_state` is a
  substring *test*, not a fallback. Left.
- All matches under `.wt-pr2/`, `.wt-unified-build/`, `kapi-ctx*/`,
  `_acr-ctx/`, `_verify_main/`, `.w*tmp*/` are **scratch worktree copies** —
  excluded by definition (they are cleanup candidates, §3).

### Residual fabrications noticed but NOT fixed (out of literal scope — owner/W16 territory)

- `emergency_payroll_paypack.py:~1002` `"network_delivery_status": "NETWORK ACK" if bank_ack else "NETWORK ACK"` — both branches identical; unconditional ACK claim.
- Same file `~1005` `gpiStatusDescription` default `"Accepted Settlement Completed"`, `~673/1557` `gpi_status or "ACCC"` — asserted gpi outcomes.
- `payroll_finality_credit.py` itself mints `bankStamp = "… - STAMPED AND SEALED"`, `sovereignSeal.status = "STAMPED_AND_SEALED"`, `terms = "UNCONDITIONAL_IRREVOCABLE"`, `status = "CREDIT_LINE_CONFIRMED"` **unconditionally** in `confirm_credit_line_with_bank_reference()`/`issue_credit_line_and_tokens()` — locally synthesized "bank confirmation". This is the upstream source of the literals I relabelled in the employee pack. De-fabricating the *generator* is a bigger change (W16-FABRIC class) — flagged for owner.
- `Scripts/generate_full_payroll_audit_pack.py:~725` `bank_ack=f"ACK-GPI-{uuid5…}"` — unconditional fabricated ACK per employee.
- `generate_comprehensive_absa_archive_all_repo_payments.py:~286` `uetr … or f"UETR-{uuid4}"` — synthesises UETRs for records lacking them.

## 2. `Untitled-1.py` assessment (tracked, 2009 lines — DO NOT fix/delete; owner decision)

**What it is:** a Wells Fargo **$10M × 2 ACH direct-debit "production" orchestrator**
(`WellsFargo10MTransferOrchestrator`, `main()` at ~L1954). Two hardcoded
beneficiaries — Media Law Group IOLTA at BofA (acct `138135116634`) and Infinite
Power Systems at Fidelity/Chase (`Z33400122`) — $20M total, "NO SIMULATION -
PRODUCTION MODE ONLY", self-described "Authorized by: [REDACTED SECRET]
Governor, General Benjii". LICK-HMAC-signed POSTs to `KORENET_API_URL`
(default `https://localhost:52955`). Filename is meaningless at repo root.

**Prior-wave patches present:**
- W12-FINAL-AUDIT block (~L36–188): `_w12_post` routes money POSTs through
  `payment_idempotency.PaymentGuard` claim→dispatch→finish with
  volatile-field-stripped stable payment_ids; auth/health passthrough.
- W14 de-fabrication (`_w12_defabricate`, ~L190–299): recursively relabels
  asserted outcomes in the emitted `execution_results.json` to
  UNCONFIRMED/NOT_*/NOT_EVIDENCED and stamps `truthNote` +
  `canonicalEvidenceClass=None`.

**Fabrications that REMAIN (verified this pass):**

1. **Hardcoded compliance literals** — `validation` dict (~L1161–1170) sets
   `kycClearance/amlScreening: "PASSED"`, `sanctionsCheck/pepCheck/ofacCheck:
   "CLEAR"` unconditionally, then logs `"KYC/AML/Sanctions/OFAC: ALL PASSED"`
   (~L1172). No screening call is made. FATF/sourceOfFunds/boardSignoff are
   honestly `"UNVERIFIED"` — the PASSED/CLEAR ones are not.
2. **Synthesized escrow block** (~L1210–1228): `status:"LOCKED"`,
   `blockchainAnchor.blockNumber = 18750000 + int(time.time()) % 10000`
   (fabricated), `anchorHash = sha256(escrow_id)` (self-referential, not a
   chain anchor), `generate_escrow_address()` = `sha256(uuid4)` (~L465) — a
   random hex string presented as a contract address. API failure is swallowed
   (`except … continuing with local escrow`, ~L1260) so the fabricated block
   stands regardless.
3. **Locally generated "bank documents"** — `retrieve_raw_bank_documents()`
   (~L972–1099) f-string-writes fake `WELLS FARGO … ACH DIRECT DEBIT
   CONFIRMATION`, beneficiary `INCOMING WIRE TRANSFER RECEIPT`, and `SWIFT
   NETWORK CONFIRMATION` TXT files containing `Status: COMPLETED`,
   `STATUS: CREDITED AND SETTLED`, `SETTLEMENT FINALITY: IRREVOCABLE`,
   fabricated MT012/FIN/MT019 ACKs, `GPI TRACKER STATUS: ACSC`, and the
   source account's FDIC/OCC numbers — **none of this passes through
   `_w12_defabricate`** (it only post-processes the JSON dump at ~L1970), so
   the TXT/PDF/PNG artefacts still assert settled/credited/irrevocable.
   Function is even *named* "Retrieve raw TXT bank-issued documents" — it
   generates them.
4. **Per-hop "PASSED" traces** — `generate_hummingbird_traces()` (~L811–835)
   emits 8 hops all `status:"PASSED"` including `ACCOUNT_CREDIT_COMPLETE`;
   `generate_sniffsniff_traces()` similar. Locally minted telemetry.
5. **Unconditional success logs** — `main()` ends with
   `logger.info("ALL TRANSFERS COMPLETED SUCCESSFULLY")` (~L2004) and
   `Total Transferred: $20,000,000` (~L2001) **regardless of per-transfer
   outcome** (matches W16-FABRIC-SHARED §4 finding).
6. Misc: `ach_result.status:"SUBMITTED"` default pre-response (~L1281 per
   W16), release codes/PID/OTT all locally generated (~L469–479), PDF pack
   asserts `Compliance: PERPETUAL_INSTITUTIONAL_MILITARY_GRADE` (~L1944).

**Assessment:** the file is a live-fire money-movement script whose *guards*
(idempotency) are real but whose *evidence artefacts* are substantially
self-issued. Even with `_w12_defabricate` on the JSON, the on-disk "bank
documents", compliance block, escrow block and terminal logs still assert
outcomes no rail/ledger/bank produced. **Recommend owner decision:**
rename/move under `Scripts/` with an explicit NON-EVIDENCE header, or remove.
Not patched per instructions.

## 3. Hygiene inventory — definitive cleanup-candidate list (nothing deleted)

Verified present at report time (all untracked unless noted):

**`.w*tmp*` scratch dirs (10):** `.w12tmp/`, `.w13tmp/`, `.w13tmp_b03/`,
`.w13tmp_b06/`, `.w13tmp_b07/`, `.w14tmp/`, `.w14tmp-defab/`, `.w15tmp/`,
`.w16tmp/`, **`.w17tmp/` (new since W16-SWEEP-FINAL — sibling W17 receipts)**.

**Loose wave scratch files:** `.w13batch.txt`, `.w13list.txt`,
`.w13status.txt`, `.w13tmp_b06_list.txt`, `.w13tmp_batch03.txt`,
`.w13tmp_list.txt`.

**`.tmp-*` root entries (files + dirs):**
files — `.tmp-acr-build.log`, `.tmp-acr-failclosed.log`, `.tmp-acr-gpi.log`,
`.tmp-card-issuance-probe-patch.json`, `.tmp-helm-err.txt`, `.tmp-kv-fabric.txt`,
`.tmp-land-enc.ps1`, `.tmp-land-krpt.ps1`, `.tmp-pgadmin.txt`,
`.tmp-pgadmin2.txt`, `.tmp-pgurl.txt`, `.tmp-progadmin.txt`, `.tmp-r5.yaml`,
`.tmp-reg.txt`;
dirs — `.tmp-ctx/`, `.tmp-fleet-inventory/`, `.tmp-gab-overlay/`,
`.tmp-m365-crm-ctx/`, `.tmp-m365-portal-ctx/`, `.tmp-orchestration-run/`,
`.tmp-uo-build/`, `.tmp-votes/`, `.tmp-work/`.

**Stray root one-offs:** `new-env.txt`, `old-env.txt`, `.deps2.json`,
`_fllb_fix5.py`, `_fllb_fix6.py`, `_fllb_patch2.py`, `_sync_acr_ctx.ps1`.

**Tracked scratch:** `Untitled-1.py` (see §2 — owner decision).

**Context/worktree dirs (present on disk):** `kapi-ctx/`, `kapi-ctx2/`,
`_acr-ctx/`, `.wt-unified-build/` (untracked/ignored), plus **submodule
checkouts** `.wt-pr2/` and `_verify_main/` (`git status` shows ` m` =
submodule-with-modifications — they contain full repo copies incl. their own
`.py` fallback hits; do not grep/edit them as source).

**Still present from W16 §4 (unchanged, still candidates):** 12 `POP_KORE*.pdf`,
`fnb_poll_state.json`, `generate_evidence_pack_20261123_abn_amro.py`,
`generate_pops_20261124_sa_bank_evidence.py`, `w16_compile_list.txt`,
`w16_tests_results.txt`, `w16_wave_tests.txt`, `data/payment-idempotency.jsonl`
+ `.lock` + `data/script-payment-decisions.jsonl` +
`data/_w9_test_idem.jsonl.lock` (**live idempotency stores — recommend KEEP**),
`docs/evidence_pack_abn_amro_20261123_214423/`, `docs/pops_node_desk_abn_amro_*`,
`docs/pops_sa_bank_evidence_*` (2), 4 `services/sars-efiling/artefacts/efiling/EMP201-*`,
`config/runbooks/approval-mint-allowlist.txt`,
`tests/test_benjii_outbound_sqlmcp.py`,
`Tools/runbook-executor/src/kcm1PayrollReadinessRegistration.test.ts`,
`docs/FNB_API_PAYMENT_ENABLEMENT_ESCALATION_20261125.md`,
~438 tracked `_*.py` root one-offs (pre-existing, separate owner decision).

## 4. `services/fnb-edge/app.py` — parallel session's uncommitted proxy route

- `git diff`: **+16 lines, uncommitted** — adds
  `@app.api_route("/v1/{path:path}", methods=[GET,POST,PUT,PATCH,DELETE])`
  `proxy_v1()` delegating to the existing `proxy()` conduit so
  `FnbApi:UseSovereignStack` `/v1/...` calls reach upstream
  `{api_base}/v1/...` (leading-slash URIs drop base-address path prefixes).
- `python -m py_compile services/fnb-edge/app.py` → **OK** (compiled together
  with all W17-CLEANUP-edited files: `ALL_COMPILE_OK`).
- Status: **theirs — not committed, not reverted, not edited by me.**

## 5. Test receipts

- `py_compile` clean on all 12 edited `.py` files + `services/fnb-edge/app.py`.
- `pytest tests/test_payroll_m1_token_reconciliation.py` → **2 failures, both
  PRE-EXISTING** (verified failing before my edits): the suite asserts
  `status == "MATCHED"` but `payroll_finality_credit` now mints
  `isFinal=False`/`status="UNCONFIRMED"` unconditionally → `FINALITY_NOT_SETTLED`
  → `EXCEPTION`. Same stale-assertion class documented in W16-SWEEP-FINAL §5
  (tests encode the old fabricated claim; owner/W17 test-side update needed).
- `korenet_infrastructure/persistence/test_uv_state_defaults.py` (sibling
  W17-TRUTH file) currently has an **IndentationError at collection** —
  concurrent session mid-edit; not mine, flagged for that agent/owner.
- `git status` shows ~703 modified files across the tree — parallel wave
  sessions active; my edits are confined to the 12 files in §1.

## Receipts — files edited by W17-CLEANUP

| File | Change |
|---|---|
| `korenet_infrastructure/sovereign/emergency_payroll_employee_pack.py` | 5 dead finality fallbacks + isFinal default + subtitle + coverageRatio/Terms/stamp/status/seal literals relabelled UNCONFIRMED |
| `korenet_infrastructure/sovereign/payroll_m1_token_reconciliation.py` | 3 `or "SETTLED"` → `"UNCONFIRMED"` (param default handled by parallel session) |
| `korenet_infrastructure/sovereign/payroll_final_recon_pack.py` | status fallback → `"UNCONFIRMED"` |
| `korenet_infrastructure/sovereign/emergency_payroll_paypack.py` | apo_state ×3 → `"PENDING"`, settlement_status → `"UNCONFIRMED"`, gpi verdict → `"UNCONFIRMED"` |
| `korenet_infrastructure/api/uv_search_router.py` | persist `uv_state` default `"SPENDABLE"` → `"PENDING"` |
| `Scripts/generate_full_payroll_audit_pack.py` | status fallback → `"UNCONFIRMED"` |
| `Scripts/generate_comprehensive_payroll_recon_250.py` | status fallback → `"UNCONFIRMED"` |
| `Scripts/_sb_report_collector.py` | 2 status fallbacks → `"UNCONFIRMED"` |
| `generate_comprehensive_absa_archive_all_repo_payments.py` | status fallback → `"UNCONFIRMED"` |
| `bank_edge_docs.py` | apo_state fallback `"SPENDABLE"` → `"PENDING"` |
| `korenet_portal/app/deals.py` | status fallback `"SPENDABLE"` → `"UNCONFIRMED"` |
