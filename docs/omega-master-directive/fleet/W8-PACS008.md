# W8-PACS008 — ISO20022 pacs.008 / pain.00x executor truth-wiring sweep

**Wave:** 8 · **Agent:** W8-PACS008 · **Branch:** `fix/omega-portal-img` (uncommitted, `Scripts/*.py` working-tree only — `Scripts/` is gitignored)
**Scope:** the pacs.008/pain connector executors flagged in `W7-SCRIPTS-SWEEP.md` known-gap #9 (`citibank/`, `morgan_stanley/`, `standard_bank/` dirs) plus every other `Scripts/` pacs008/pain.001/pain.008 executor found by grep that was not already wired. Canonical pattern: `PaymentGuard` claim before dispatch on a stable identity (UETR/message-id; volatile timestamps/correlation ids excluded), `finish(acknowledged|rejected|indeterminate)`, `record_script_decision` only on real transmit acks — never `BeneficiaryCredit`/`EndToEndCompletion`.

## Files wired this wave

### 1. `Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py`

- **Legs:** ~35 fail-closed pre-dispatch gates (sync gates, mTLS sovereign stack, operator HMAC approval) — artifact/gate steps, unchanged. Single dispatch leg: `connector.initiate_payment(request)` → `CitibankConnector` POST `{api_base}/payments/pacs008/initiate` (real CitiConnect API; `DISPATCHED` only on HTTP-ok + `payment_id` + `reference`).
- **Wiring:** `PaymentGuard`/`record_script_decision` imported from `Scripts/payment_idempotency.py`. Claim `CITIBANK-PACS008:{uetr}` before `initiate_payment`; instruction = stable economic fields only (uetr, rail, message_type, amount, currency, sender/beneficiary account+BIC, settlement T+0) — regenerated `kore_id`, approval expiry/signature and timestamps excluded. Duplicate → fail-gate (no re-dispatch); indeterminate → fail-gate (reconcile, never auto-resubmit); exception → `finish(indeterminate)`; `REJECTED` → `finish(rejected)` (safe retry); missing rail ids on DISPATCHED → `finish(indeterminate)`; real ack → `finish(acknowledged)` + `record_script_decision(accept_for_purpose, rule_id=PACS008_BANK_API_ACK, evidence_ref=rail-ack:{rail_payment_id})` with next action "await pacs.002/camt.053 — initiation ack is not settlement".
- **Also:** `PaymentRequest.idempotency_key` was a fresh UUID per run (bank-side `X-Idempotency-Key` gave no cross-run dedupe) → now `PACS008-{uetr}`.
- **Receipts:** dispatch ack = `response.rail_payment_id`/`rail_reference` only; no settlement claimed anywhere (report `status` stays `DISPATCHED`).

### 2. `Scripts/morgan_stanley/execute_morgan_stanley_pacs008_1b_elaine_papa.py`

- **Legs:** same structure — gates + single `MorganStanleyConnector.initiate_payment` → POST `/payments/pacs008/initiate`.
- **Wiring:** identical pattern — claim `MORGAN-STANLEY-PACS008:{uetr}`, same stable instruction, same outcome mapping, decision `rule_id=PACS008_BANK_API_ACK` scoped `MORGAN-STANLEY-PACS008:{uetr}`; `idempotency_key=PACS008-{uetr}`.

### 3. `Scripts/standard_bank/execute_standard_bank_pacs008_1b_elaine_papa.py`

- **Legs:** gates (incl. Key Vault operator-approval HMAC verify) + `StandardBankConnector.initiate_payment` → fail-gated path `_initiate_fail_gated_pacs008` POST `/payments/pacs008/initiate`.
- **Wiring:** claim `STDBANK-PACS008:{uetr}` before dispatch; `REJECTED` → `finish(rejected)`; **new:** any non-`DISPATCHED`/non-`REJECTED` status now fails closed with `finish(indeterminate)` (previously any non-REJECTED status was reported as success — a fabricated-ack hole); real ack → `finish(acknowledged)` + decision `PACS008_BANK_API_ACK` scoped `STDBANK-PACS008:{uetr}`; `idempotency_key=PACS008-{uetr}`.

### 4–5. `Scripts/execute_standard_bank_intrabank_bw_maiden_zar7777777_001.py` and `..._zar9500000_001.py`

- **Legs:** plan/hash verification + superseded-manual double-pay guard (unchanged) → single live leg `dispatch_live()` → `api_post POST {API_V1}/standardbank/iso20022/h2h/liquidity-batch` (ISO 20022 pain.001, INTRA, H2H; gated by `STANDARD_BANK_ISO20022_LIVE=1`, confirmation phrase, hash-locked accounts). Dry-run/skipDispatch paths unchanged — no guard touched there.
- **Wiring:** `PaymentGuard` claim inside `dispatch_live` before `api_post`. payment_id `…:H2H:{sha256(stable instruction)[:24]}`; instruction = runbookId, channel, paymentType, messageFormat, sourceVaultId, valueDate, feeBearer, per-leg `{sequence, accountSha256, amount, currency, accountType, purpose}` — raw account numbers are hashed, never stored; volatile `correlationId`/timestamps excluded. Duplicate → `ALREADY_DISPATCHED` RuntimeError (nothing re-sent); indeterminate → fail-closed RuntimeError; api_post exception → `finish(indeterminate)`; outcome mapping: success/dedupe-skip → `acknowledged`, HTTP 4xx → `rejected`, timeout/5xx/transport → `indeterminate`; success (non-dedupe) → `record_script_decision(accept_for_purpose, rule_id=PAIN001_H2H_BATCH_ACK, evidence_ref=h2h-ack:{correlation}:{completed}/{total}-legs)` — batch API ack is instruction-acceptance only; pain.002/pacs.002 remains authoritative.
- **Note:** the shared `api_post` helper (repo-root `execute_fnb_dossantos_…py`, W7-wired) also claims per-call, but its identity derives from the full payload incl. volatile `correlationId` — this script-level guard is the durable dedupe layer. `Scripts/`-only constraint honoured (root helper untouched).

### 6. `Scripts/rb_abnamro_swift_initiate_001.py` (pain.001.001.03 mTLS wire)

- **Legs:** gates (runbook id, confirmation phrase, kill switch, corridor binding, dryRun default) → pain.001 build (artifact) → `_post_mtls` POST `{ABN_AMRO_API_BASE_URL}/v1/payment-initiation`. Already used `PaymentIdempotency` — kept.
- **Fix:** dedupe instruction was `{"instructionSha256": sha256(xml)}` where the XML embeds volatile `CreDtTm` → every rerun hashed differently → duplicate protection was dead. Replaced with a stable economic instruction dict (format, idempotencyKey, amount, currency, sender, beneficiary name/account/BIC, reference).
- **Added:** `record_script_decision` — `fail_closed`/`PAIN001_ACK_AMBIGUOUS` on 2xx-without-bank-reference (UNKNOWN, do-not-resend path); `accept_for_purpose`/`PAIN001_BANK_ACCEPT` with `evidence_ref=abnamro-bankref:{bank_reference}` only when the bank's own ack yields a reference.
- **Known limitation (documented, not changed):** a definitive non-2xx rejection leaves the `PaymentIdempotency` key in `claimed` state — the class has no `rejected` release; operator reconciliation required before reuse (fail-closed by design).

## Verified already-wired / delegated — no change needed

- `Scripts/citibank/run_pappas_gfo36_citi_execute.py`, `citibank/run_pappas_1b_gfo36.py` — orchestrators that subprocess-delegate to `execute_citibank_pacs008_1b_elaine_papa.py`; covered by the wiring above.
- `Scripts/citibank/approve_*`, `morgan_stanley/approve_*`, `standard_bank/approve_*` — operator-approval env/HMAC generation + Key Vault secret handling; no payment dispatch leg.
- `Scripts/citibank/preflight_*`, `standard_bank/preflight_*`, `standard_bank/retrieve_standard_bank_1b_payment_documents.py`, `citibank/seed_citibank_pacs008_sync_gates.py`, `citibank/bootstrap_*.py`, `citibank_sovereign_stack.py` — read-only/pre-dispatch infra; no rail transmission.
- `Scripts/execute_citibank_ny_1b_usd_bank_windhoek_namibia_omnifinal_mx.py`, `execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py`, `execute_standard_bank_treasury_*.py`, `_tmp_fnb_h2h_retry.py` — already import `payment_idempotency`/`payment_post`/`PaymentGuard` (earlier waves).
- `Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py` (W7 gap #5) — **already remediated by W8-HSBC-ELAINE during this wave**: PaymentGuard claim + `finish(indeterminate)` + `fail_closed` decision + de-fabricated artifact labels (`INSTRUCTION_PREPARED`, `NOT_DISPATCHED`, `canonicalEvidenceClass: None`). Verified present; not touched.

## Outcome-recording doctrine applied

- `DISPATCHED`/bank-API ack and H2H batch `success` = **instruction-acceptance (transport) evidence only** — recorded as `acknowledged` + `accept_for_purpose` decision whose `next_authorised_action` explicitly awaits pain.002/pacs.002/camt.053. No settlement or beneficiary-credit class minted anywhere.
- Ambiguous outcomes (exceptions, timeouts, 5xx, missing rail ids, 2xx-without-reference) → `indeterminate`/`fail_closed`, never auto-resubmit.
- Definitive refusals (REJECTED / HTTP 4xx) → `rejected` (safe to retry) where the guard supports it.

## Verification

- `python -m py_compile` — all 6 touched files pass.
- No commits; `Scripts/` gitignored → working-tree only.
- Dry-run/gates/kill-switch/confirmation-phrase paths untouched.
