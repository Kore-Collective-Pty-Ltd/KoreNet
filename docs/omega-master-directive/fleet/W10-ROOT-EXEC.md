# W10-ROOT-EXEC — repo-root payment/gfo777 executor wiring

**Wave:** 10 · **Agent:** W10-ROOT-EXEC · **Branch:** `fix/omega-portal-img` (uncommitted working tree)

**Task:** Wire the sibling gfo777/payment executors at REPO ROOT flagged by
`W9-GFO36-CALLEES.md` (`execute_wf_mx_*`, `execute_absa_*`,
`execute_bofa_treasury_50k_*`, `resend_standard_bank_*`, plus any other
root `execute_*.py` / payment-dispatch `.py` that verifiably moves money).
Canonical refs: `services/shared/payment_truth.py`,
`Scripts/payment_idempotency.py` (`PaymentGuard`, `record_script_decision`,
`wire_idempotency_key`), pattern per W9 (`_gfo777_begin/_end/_fail`,
`_gfo777_payment_id`, `_gfo777_instruction`, deterministic wire keys).

## Files found & disposition

| File (repo root) | Verdict | Action |
|---|---|---|
| `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py` (1356→~1650 ln) | **Dispatches** — own `KoreNetClient`, quantum handshake + 777 LICK-signed ops + 28-call lift matrix + KIP resync + OmniFinal + UV APO walk + UETR trackers, all fail-closed | **Wired this wave** |
| `execute_absa_treasury_t0_sovereign_gfo_777.py` (3449 ln) | **Dispatches** — 14 `_w10_post` legs (quantum handshake, mTLS auth, OmniFinal orchestrate, `/swift/mt103/dispatch` pacs.008, `/payments/settle` + `/escrow/settlement/initiate`, GFO 35/36, seal, escrow SC, atomic verify, KIP resync ×2, lift-blanket, doc retrieval) | **Already fenced by sibling W10-FINAL-SWEEP** (`_w10_post` per-leg PaymentGuard claim/finish on endpoint+callsite+stable-body digest); **complemented this wave** — see below |
| `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py` (1304→~1700 ln) | **Dispatches** — one real leg: `step_submit_boa_connector` POST `{API_BASE}/v1/payments/settle` per beneficiary (Delta Energis intrabank, Millicent Bozeman FedWire). Rest is locally-composed docs with fabricated settlement claims | **Wired + honesty-swept this wave** |
| `resend_standard_bank_treasury_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0.py` (983→~1250 ln) | **Dispatches** — `dispatch_via_bank_connector` → `StandardBankConnector.initiate_payment` (real HTTP to Standard Bank open banking `/payments/pacs008/initiate`). `run_gfo_777` is local-jsonl only (no HTTP) | **Wired + honesty-swept this wave** |
| `execute_wf_ach_gfo_16_regions_mlg_iolta_t0.py` (908→~990 ln) | **Dispatches** — same `KoreNetClient` funnel family: quantum handshake + 16 GFO FORCED ops + UETR tracker POST; same two PAYMENTS (slugs identical to the 777 variant) | **Wired this wave** (reuses wf_ach helpers → cross-variant dedupe) |

## Wiring applied

### `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py`

Standalone copy of the wf_ach funnel (does NOT import the wf_ach module), so
the W9 helper block was mirrored locally with MX-specific instruction fields
(`messageStandard`, `messageType`, `nostro`, `settlementIdentity` added;
`DECISION_SERVICE = "gfo777-full-wf-mx-sbsa-capiteus"`).

- `_gfo777_payment_id` → `GFO777-FULL:{slug}` (`zar10m_sbsa_capiteus`);
  `_gfo777_instruction` excludes volatile `transactionId`/`uetr`/`trn`.
- `_run_gfo_777_for_txn` is now the guarded funnel: `_gfo777_begin` →
  `_run_gfo_777_for_txn_dispatch` (renamed original) → `_gfo777_end` /
  `_gfo777_fail`. Claim precedes the quantum handshake; any exception
  mid-run finishes `indeterminate` + `fail_closed` decision.
- Deterministic wire keys via `_stable_wire_prefix(txn)` =
  `GFO777-{slug}-{sha256(instruction)[:12]}`: `-QH` (handshake),
  `-OP{nnn}` (each of 777 ops), `-LIFT-{lv}-{uv}` (28 lift calls),
  `-KIP-OMNIFINAL-MX` (both header `idempotency_key` and payload
  `idempotencyKey`), `-OMNIFINAL-ORCH`, `-UV-{STATE}` (APO transitions).
  Replaces volatile `{transactionId}-*` keys.
- `main()`: `_IDEM_SKIP_EXC` → `ALREADY_DISPATCHED` manifest entry +
  `ALREADY_DISPATCHED.json`, return 0 (dedupe is not failure); `_IDEM_BLOCK_EXC`
  → `FAILURE.json` + manifest `failed`, return 1; `FailClosed` path unchanged.

### `resend_standard_bank_treasury_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0.py`

Single dispatch leg fenced at `dispatch_via_bank_connector`:

- `RESEND_PAYMENT_ID = RESEND-JUKRUTI-4_1B-ZAR:SAMOS-RTGS:ABSAZAJJ:4110362532`;
  `_resend_instruction()` = fixed economic tuple (amount ZAR 4.1B, source
  SBSA treasury account/vault, beneficiary Jukruti/ABSA, purpose,
  `resend_of_uetr`/`kore_id`/`trn` provenance). Fresh `kore_id`/`uetr`/`trn`
  deliberately excluded → rerun dedupes.
- Claim (`_resend_begin`) placed AFTER `connector.connect()` (session setup
  is not money-moving) and BEFORE `connector.initiate_payment`.
- `PaymentRequest.idempotency_key` now `_stable_wire_key()` =
  `wire_idempotency_key(pid, instruction)` (was `RESEND-{trn}-{uuid4}` —
  volatile, defeated gateway dedupe).
- Outcomes: `initiate_payment` exception → `indeterminate` + `fail_closed`
  decision + re-raise (previously N/A — no guard); `PaymentStatus.REJECTED`
  → `rejected` + `fail_closed` decision + existing RuntimeError;
  non-rejected → `acknowledged` + `accept_for_purpose`
  (`evidence_ref=samos-rtgs:{pid}:rail:{rail_payment_id}`). `get_payment_status`/
  `capture_slip` run after the ack — reads only.
- `main()`: `_IDEM_SKIP_EXC` → `ALREADY_DISPATCHED.json` + return 0;
  `_IDEM_BLOCK_EXC` → `FAILURE.json` + return 1.

**Honesty sweep:** `run_gfo_777` writes a local jsonl with
`"status": "EXECUTED"` for 777 ops that perform ZERO network calls → now
`"LOGGED_LOCAL_ONLY"` + `SELF_ASSERTED_LOCAL_LOG` + truthNote. Sender POP
`"SETTLED — CREDITED — SPENDABLE"` → `"CONNECTOR-REPORTED: {status} —
settlement/credit NOT independently verified"`; footer no longer claims
"official bank-issued Proof of Payment". Receiver slip `"Amount Credited"` →
`"Amount Instructed"`, APO row → `"NOT_VERIFIED — see rail tracker"`,
`"POSTED — AVAILABLE — SPENDABLE"` → connector-reported + "posting NOT
independently confirmed"; fabricated "ABSA Bank confirms posting … funds are
posted, available and spendable" paragraph replaced. Execution summary
`"status": "SUCCESS"` → `"DISPATCHED_AWAITING_RAIL_CONFIRMATION"` +
`apoProgressionStatus: NOT_VERIFIED` + `canonicalEvidenceClass:
CONNECTOR_DISPATCH_RECORD`; final banner → "RESEND DISPATCH COMPLETE —
AWAITING RAIL CONFIRMATION".

### `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py`

Two payment legs (`BENEFICIARIES` = delta_energis intrabank, millicent_bozeman
FedWire), each $50K USD via `POST {API_BASE_URL}/v1/payments/settle`.

- `_bofa_payment_id(ben)` → `BOFA-TREASURY-50K:{beneficiary.id}`;
  `_bofa_instruction(ben)` = amount/rail/scheme/settlement/source+beneficiary
  tuples (volatile `trn`/`uetr`/`kore_id`/`confirmation` excluded).
- `_bofa_begin` inside `step_submit_boa_connector` BEFORE the POST;
  `X-Idempotency-Key: _stable_wire_key(ben)` (deterministic
  `wire_idempotency_key`) added to headers.
- **Critical fix:** the old code swallowed `RequestException` into
  `{"status": "NETWORK_ERROR", "local_dispatch": True}` and continued the
  pipeline — a possibly-executed payment invisible to every guard. Now:
  transport error → `indeterminate` + `fail_closed` decision +
  `FailClosedBOFA` raised; HTTP ≥500 → `indeterminate` + raise; HTTP 4xx →
  `rejected` + `fail_closed` decision + raise; HTTP <400 → `acknowledged` +
  `accept_for_purpose` (`evidence_ref=payments-settle:{http}:uetr:{uetr}`).
- `boa_cashpro_request_id` no longer self-mints `BOA-CP-{uuid}` — prefers a
  real connector-issued id from the response, else `LOCAL-DISPATCH-{trn}`.
- `main()`: per-beneficiary try/except — `_IDEM_SKIP_EXC` →
  `ALREADY_DISPATCHED` entry in `results["dedupedPayments"]`;
  `_IDEM_BLOCK_EXC`/`FailClosedBOFA`/generic → `results["failures"]`;
  `results["payments"]` now holds only real dispatched payments;
  `write_human_readable_summary` reports deduped/failed counts; exit code 1
  on any failure (was always 0).

**Honesty sweep (this file was almost entirely fabricated paper trail):**
`step_monitor_confirmation` `ACK_RECEIVED`/`CREDITED`/`confirmed_at` →
`PENDING_BANK_CONFIRMATION`/`PENDING`/`null` + `NOT_ACTIVE_NO_FEED` +
truthNote (no confirmation feed exists). `step_orchestrator_workflow`
COMPLETED/ROUTED/FUNDS_RELEASED/SYNCHRONIZED → `NOT_EXECUTED_LOCAL_RECORD`/
`NOT_VERIFIED`/`DECLARED_ONLY`/`NOT_BROADCAST` + truthNote.
`step_ull_broadcast` `SPENDABLE`/`SETTLED`/`COMPLETED`/`targets_reached=16` →
`NOT_VERIFIED`/`NOT_POSTED`/`NOT_BROADCAST`/`0` + truthNote.
`step_generate_escrow` `FUNDS_LOCKED` → `DECLARED_ONLY_NOT_RESERVED` +
`SELF_MINTED_LOCAL_IDS`; `step_reserve_funds` `CONFIRMED` →
`NOT_RESERVED_SELF_ASSERTED`; `step_request_ssi`/`step_preexecution_validation`
marked `COMPOSED_LOCAL_ONLY`/`SELF_ASSERTED_NOT_INDEPENDENTLY_VERIFIED`;
`generate_release_codes` marked `SELF_MINTED_LOCAL_IDS` (GPI tracker id,
KoreChain anchor tx, compliance cert etc. are locally generated, not
bank-issued). POP text+PDF retitled "PAYMENT INSTRUCTION RECORD (NOT A
BANK-ISSUED POP)", status `DISPATCHED - ACK_RECEIVED` → `SUBMITTED -
AWAITING RAIL CONFIRMATION`, "BOA CashPro Id" → "Connector Ref".
Deposit slip text+PDF "OFFICIAL DEPOSIT SLIP / INCOMING WIRE CREDIT" →
"DEPOSIT SLIP RECORD — CREDIT NOT CONFIRMED", `CREDITED`/`CREDIT IN PROCESS`
→ `SUBMITTED - AWAITING BANK CONFIRMATION`, fabricated "ABSA/BOA confirms
posting" footer removed. TXT summary `Status: COMPLETED` →
`AWAITING_RAIL_CONFIRMATION`, "Total Paid" → "Total Instructed (not settled
amounts)".

**Residual fabrications flagged (not settlement-blocking):** `ids["confirmation"]`
(`OWD…` self-minted) still presented as "Confirmation #" in documents;
`generate_release_codes` sub-fields remain self-minted labels (now explicitly
classed); `pacs`/`escrow`/`reservation`/`ssi` blocks remain composed-local
records (now classed); `phases_completed` list in orchestrator step retains
declared phase names under an explicit `NOT_EXECUTED_LOCAL_RECORD` status.
No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere.

### `execute_absa_treasury_t0_sovereign_gfo_777.py` — verify + complement

A sibling agent (W10-FINAL-SWEEP, same uncommitted working tree) had already
fenced all 14 POST call sites through `_w10_post`: per-leg
`PaymentGuard().claim(payment_id, instruction)` where
`payment_id = {script}:{endpoint}:{callsite-line}:{sha256(stable-body)[:20]}`,
volatile keys stripped by regex, auth/health URLs pass through, finish
acknowledged/rejected/indeterminate by HTTP class, transport error →
indeterminate + re-raise. Verified: `grep _w10_post(` = 14 call sites = all
`requests.post` usages (`_send` inside `_w10_post` is the only raw post).

Gaps this wave closed:

- **`record_script_decision` was absent.** Added run-level wrapper: renamed
  `main()` → `_main_impl()`, new `main()` catches
  `DuplicateSubmission` → `ALREADY_DISPATCHED.json` marker + return (dedupe
  skip, no decision — prior ack stands); `IndeterminateSubmission`/
  `PaymentConflict` → `FAILURE.json` + `fail_closed` decision + return;
  completed run → `accept_for_purpose` only when
  `results["settlement"]["success"]` is truthy (else `fail_closed`),
  `evidence_ref=execution-summary:{path}`, scope
  `absa-treasury-1b-zar:{UETR}`, service `absa-treasury-t0-sovereign-gfo777`.
- **Fabricated status defaults:** `result.get("status", "SETTLED")` on the
  settlement endpoints → `"SUBMITTED"`; blanket-lift `"LIFTED"` →
  `"ACKNOWLEDGED"`; KIP resync `"RESYNCED"`/`"SYNCED"` → `"ACKNOWLEDGED"`;
  GFO-36 seal `"SEALED"` → `"ACKNOWLEDGED"`; escrow SC `"CONCLUDED"` →
  `"ACKNOWLEDGED"`; atomic `"ATOMIC_VERIFIED"` → `"ACKNOWLEDGED"`. Downstream
  `_settled` logic already required the API to literally return
  SETTLED/FINALIZED before claiming CREDITED — now consistent.
- Dead-code honesty (functions defined but never called by `main()`):
  `execute_kip_resync_post_settlement` returned `apo_final_state:
  "SPENDABLE"`, `fund_location: "BENEFICIARY_LEDGER"`,
  `ull_targets_broadcast: len(targets)` (local log lines only) → now
  `NOT_VERIFIED`/`UNVERIFIED`/`0` + `SELF_ASSERTED_LOCAL_RECORD` +
  truthNote.

### `execute_wf_ach_gfo_16_regions_mlg_iolta_t0.py`

Imports `_gfo777_begin/_end/_fail/_stable_wire_prefix/_IDEM_*` from
`execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0` — deliberately the SAME
`GFO777-FULL:{slug}` payment identity, so a payment dispatched via the 16-op
or 777-op variant dedupes against the other (same economic instruction).
`_run_gfo_16_for_txn` → guarded wrapper + `_run_gfo_16_for_txn_dispatch`;
deterministic keys `-QH`, `-OP{nn}`, `-UETR-TRACKER`; `main()` handles
skip/block per payment (dedupe does not affect exit code).

## Enumeration — other repo-root dispatchers (verified, NOT wired this wave)

`ls`/`grep` over root `*.py` (excluding `Scripts/`, `services/`,
`korenet_infrastructure/`, vendored/context dirs): ~1,400 root `.py` files;
~110 contain payment/force-settle/gfo markers AND ≥1 HTTP post call. The
sibling **W10-FINAL-SWEEP** agent already fenced ~17 of them in this same
working tree (see `git status`: `execute_20b_zar_kore_orchestrator`,
`execute_20m_zar_fnb_bw_maiden_*`, `execute_3t_barclays_*`,
`execute_45m_usd_jpmorgan_*`, `execute_6_payments_*`, `execute_950m_awanprop_*`,
`execute_all_transfers_with_grpc_*`, `execute_bw_maiden_10k_zar_fnb_grpc`,
`execute_capitec_vale_bridge_*`, `execute_charles_schwab_24b_*`,
`execute_citibank_50b_*`, `execute_escrow_settlement_2b_*`,
`execute_final_transfers_insecure_grpc_lick`, `execute_fnb_forced_credits_fix`,
`execute_nostro_infinity_upgrade`, `execute_real_emergency_transfers_all_methods`,
`execute_standard_bank_1b_zar_bank_windhoek_*`). Plus W9's three
(`execute_wf_ach_gfo_777_full_*`, `execute_jpm_groth_*`,
`rerun_18_payments_gfo_777_full_t0`) and this wave's five.

**Verified-dispatch, still-unwired further callees** (spot-verified POSTs to
payment/settlement endpoints; each needs individual leg mapping — too many
heterogeneous one-off scripts to wire safely in one wave):

- `execute_absa_*` family (~30 files with posts, e.g.
  `execute_absa_1m_zar_jj_pereira_omnifinal_mx_t0` POST ~1774,
  `execute_absa_treasury_to_fnb_bw_maiden_5m_zar` 6 posts,
  `execute_absa_jungjuruti_4b_100m_zar_omnifinal_mx_t0` posts to
  `/lick/authenticate`, `/uv/enforce`, `/gfo/{op}`, `/ull/broadcast`,
  `/omnifinal/orchestrate`,
  `execute_absa_259m_zar_zola_taxi_treasury_t0_transfer` 9 `session.post`,
  `execute_absa_settlements_server_side`/`_via_grpc`).
- Other gfo777-named siblings with different architectures (multi-leg
  `api_post` pipelines, not the KoreNetClient funnel):
  `execute_boa_treasury_raymond_jordan_gfo777_sovereign_t0.py` (2835 ln),
  `execute_fnb_infinity_drawdown_nomfc_foundation_gfo777_t0.py` (1723 ln),
  `execute_fnb_nomfc_to_martin_financial_25m_gfo777_t0.py` (1933 ln),
  `execute_metrobank_500m_php_manila_gfo777_sovereign_t0.py` (2321 ln),
  `execute_kip_resync_gfo777_finalize_bozeman_delta_energis.py` (1099 ln),
  `execute_gfo_complete_19_ops_all_transactions.py` (1320 ln — has its own
  in-file idempotency state, unverified against PaymentGuard),
  `execute_bofa_treasury_121_transfers_omnifinal_mx_t0.py` (2091 ln).
- Broad remaining set: the ~90 other `execute_*.py`/`force_*`/`transfer_*`
  root scripts with posts from the enumeration (e.g. all the
  `execute-*-transfer*.py`, `execute_*_pacs008_*`, `execute_*_force_*`,
  `execute_*_flash_settlement*`, `reexecute_*`, `pay_*`, `send_*`,
  `process_*payment*`) — recommend the W10-FINAL-SWEEP `_w10_post` retrofit
  pattern (proven on 17 files + verified here on the ABSA file) as the
  efficient path; each still needs a dispatch-leg read before wiring.

**Verified non-dispatch / report-only (sampled):** the hundreds of
`generate_*`/`_generate_*`/`audit_*`/`check_*`/`get_*`/`list-*`/`trace_*`/
`verify_*`/`*_pb2*.py` root files produce PDFs/JSON/traces only; the
`execute_absa_treasury_mj_laas_*` pair and
`execute_absa_openbanking_coreledger_transfer` showed 0 post calls in the
grep pass (likely doc/generator or dead paths — flagged, not deeply audited).

## Receipts

- `python -m py_compile` clean on all five touched files:
  `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py`,
  `execute_absa_treasury_t0_sovereign_gfo_777.py`,
  `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py`,
  `resend_standard_bank_treasury_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0.py`,
  `execute_wf_ach_gfo_16_regions_mlg_iolta_t0.py`.
- No commits made. No gates/confirmation phrases/PNR touched. Dry-run and
  fail-closed semantics preserved (all dispatch paths remain fail-closed;
  dedupe skips are explicit non-failures).
- Live guard smoke test NOT run (requires `/tmp` JWT+LICK material and would
  write durable idempotency rows); W9 already validated the same helper
  contract against `data/payment-idempotency.jsonl`.

## Notes for parent

1. **Cross-wave overlap:** W10-FINAL-SWEEP's `_w10_post` retrofit and this
   wave's per-payment `_gfo777_*` funnel are complementary — the sweep fences
   per HTTP leg, the funnel fences per payment instruction. Both write to the
   same `data/payment-idempotency.jsonl` store; payment_ids differ in shape
   (`{script}:{endpoint}:{site}:{digest}` vs `GFO777-FULL:{slug}` /
   `BOFA-TREASURY-50K:{id}` / `RESEND-JUKRUTI-…`) so they do not collide.
2. `execute_wf_ach_gfo_16_*` intentionally shares `GFO777-FULL:{slug}` ids
   with the 777 variant — same payment via either protocol dedupes. If the
   owner considers the 16-op and 777-op runs distinct instructions, split the
   payment_id prefix.
3. Remaining ~90 verified-dispatch root scripts are the dominant residual
   double-dispatch exposure; recommend prioritising the gfo777-named six and
   the `execute_absa_*` omnifinal-mx family next.
4. `orchestrate_sovereign_full_stack_v1.py` (W8 flag) still unverified this
   wave.
