# W11-VAULT-PAIR — idempotency wiring + honest-status de-fabrication for 8 vault/card pairing, reissue, and account/transfer executors

**Wave:** 11 · **Agent:** W11-VAULT-PAIR · **Branch:** `fix/omega-portal-img` (uncommitted working-tree edits; `Scripts/` is gitignored)
**Canonical module:** `Scripts/payment_idempotency.py` (`PaymentGuard.claim`/`finish`, backed by `services/shared/payment_truth.JsonlDedupeStore`). Pattern follows `comprehensive_card_resync_production.py` / `resend_standard_bank_treasury_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0.py`: claim `(payment_id, instruction_hash)` BEFORE dispatch, finish `acknowledged|rejected|indeterminate` AFTER; duplicate → fail closed (no dispatch); indeterminate → reconcile, never auto-resubmit; HTTP/gRPC ack = `TRANSPORT_ACK` only, never settlement or beneficiary-credit evidence.
**Scope rule:** money-movement and state-changing dispatch legs get `PaymentGuard` wiring; pure provisioning gets honest `*_LOCAL`/`*_DISPATCHED` statuses; fabricated `COMPLETED`/`SPENDABLE`/`PRODUCTION-ERROR` outcomes are relabelled `DISPATCHED`/`DISPATCHED_UNCONFIRMED`/`UNCONFIRMED`/`NOT_PERFORMED`/`ASSERTED_LOCAL_ONLY` per the W6/W7 contract. **No BeneficiaryCredit is ever minted by this work.**

## Files wired (all at repo root)

| # | File | Lines | Classification | Dispatch surface | Wiring |
|---|---|---|---|---|---|
| 1 | `repair_card_5456_absa_vault_grpc_lick.py` | ~744 | card/vault repair dispatch | grpcurl subprocess via `execute_grpc_call()` choke point (LICK-signed) | `_w11_pid`/`_w11_claim`/`_w11_finish` around the single grpcurl dispatch site (~L425–L450, `channel="w11-grpcurl"`); `_w11_post` helper present for any HTTP leg (none currently invoked — file is gRPC-only) |
| 2 | `repair_card_5456_to_absa_vault_comprehensive.py` | ~748 | card/vault repair dispatch | 9 `requests.post` legs (JWT REST: create-sovereign-vault, pair/sync/repair endpoints) | `_w11_*` guard block + all 9 sites routed through `_w11_post` (L344–L811); report flag de-fabricated |
| 3 | `register_spartan_barclays_grpc.py` | ~181 | **provisioning** (bank-account registration) | grpcurl `fabricdata.FabricData/RegisterBankAccount` | inline claim→subprocess.run→finish (~L202–L240); FileNotFoundError→`rejected` (nothing sent), timeout/exception→`indeterminate`; provisioning note in header comment |
| 4 | `reissue_barclays_498m_gbp_iom_leighton_garnet_koreid_ca5bcd38.py` | ~3700 | reissue/transfer dispatch (heaviest) | 9 `requests.post` families: SSI request, credit-line broadcast ×2, pacs.008.001.08 webhook, GFO ops ×16, visibility lift, KIP resync, ULL broadcast, master-vault sync, distributed-ledger sync ×N | `_w11_*` guard block at L60–L263; all posts → `_w11_post`; **extensive de-fabrication** (below) |
| 5 | `pair_capitec_master_vault.py` | ~490 | vault/card pairing dispatch | 5 `requests.post` legs (vault create, pair-bank-account, pair-existing-card, sync-capitec-vault-with-bank, card-transaction load R100k) | `_w11_*` guard block + `_w11_status_for`; all 5 posts → `_w11_post`; **"PRODUCTION ERROR mode" simulated fallbacks removed** — vault-create and bank-pairing failures now fail closed (`return False`) instead of fabricating `KV-MASTER-EUR-500B-SIM`, fake pairing/card IDs, fake sync result, fake R100k load |
| 6 | `pair_kcsa_vault_capitec_1m_eur.py` | ~560 | vault/card pairing + fund release dispatch | 8 `requests.post` legs (pair-bank-account, pair-existing-card, sync, card-load R2M, micro-transaction R100, master-vault sync, release-funds, PDF proof) | `_w11_*` guard block; all 8 posts → `_w11_post`; **security fix:** three `verify=False`-in-production TLS bypasses normalised to `verify=True`; honest "dispatch acknowledged / UNCONFIRMED" prints replace "completed/successfully" claims |
| 7 | `create_wells_fargo_kore_ops1_account.py` | ~2030 | **provisioning** (account onboarding, mTLS session) | 8 `self.session.post` legs (CoreLedger account create, treasury link, LICK/UV/OmniVision configure, api-access provision, onboarding register, ULL broadcast) | `_w11_*` guard block + `_w11_session_post(session, url, ...)` preserving Session/mTLS semantics; all 8 sites routed; pre-existing honest `*_LOCAL` fallbacks kept; manifest/console/return statuses de-fabricated |
| 8 | `execute_standard_bank_treasury_3k_zar_payshap_bw_maiden_fnb_t0.py` | ~2050 | PayShap treasury transfer dispatch | grpcurl `ExecuteTreasuryTransfer` subprocess + 6 `requests.post` legs (ULL broadcast per-target, force-release, force-reconcile, force-sync, force-resync, dead-code force-settle) | `_w11_*` guard block incl. `_w11_grpc_run()` (claim→subprocess.run→finish on rc) and `_w11_post`; all legs guarded; release-step/ULL/KIP statuses de-fabricated; summary gains `w11_idempotency` + `evidenceClass: TRANSPORT_ACK` + `truthNote` |

## De-fabrication detail — `reissue_barclays_498m_gbp_..._ca5bcd38.py`

- **SSI** (`request_ssi_upfront`): `SSI_CONFIRMED` → `PENDING_DISPATCH` → derived `DISPATCHED_UNCONFIRMED`/`NOT_DISPATCHED`/`UNCONFIRMED`.
- **Credit-line broadcast**: `ACTIVE_USABLE_CALLABLE` request flag kept as intent; result `status` derived → `DISPATCHED_UNCONFIRMED`/`NOT_DISPATCHED`; `uetr_visible` → `UNCONFIRMED`; per-run "marked ACTIVE/USABLE/CALLABLE" and "UETR visible YES" prints corrected.
- **pacs.008 transfer**: `status` derived from webhook response (`result.status` passthrough or `DISPATCHED_UNCONFIRMED`); `uetr_visible_to_recipient`/`uetr_searchable` → `UNCONFIRMED`; non-2xx → `REJECTED`/`UNCONFIRMED` (was `PENDING`→`FAILED` which masked indeterminate).
- **GFO protocol**: per-op `status` derived from guarded dispatch; `all_completed` = all `DISPATCHED`; `clsl_status`/`lcr_status`/`shade_tags` → `UNCONFIRMED`; `truthNote` added.
- **Post-transfer completion**: step `status` `COMPLETED`→`NOT_PERFORMED` default; the two real legs (visibility lift, KIP resync) derive `DISPATCHED`/`REJECTED`/`UNCONFIRMED`; `advance_to_beneficiary_ledger` → `UNCONFIRMED` (no dispatch leg exists); `apo_state`/`fund_location`/`common_account_cleared` → `UNCONFIRMED`.
- **Post-settlement monitoring**: function performs **zero** dispatch calls — all statuses (`gpi_status`, `clsl`, `lcr`, `apo_state`, `bank_ack_received`, gpi_tracker events, kore_router, kore_orchestrator) → `UNCONFIRMED`/`ASSERTED_LOCAL_ONLY`; `canonicalEvidenceClass: None`.
- **Closing last mile**: step `status` derived; `ull_broadcast` per-target `ACK` fabrication → `UNCONFIRMED`; `escrow_concluded`/`tamper_lock`/`funds_location`/`apo_final_state` → `UNCONFIRMED`; beneficiary accounts `SPENDABLE` → `UNCONFIRMED`.
- **Ledger sync**: `SYNCHRONIZED` → derived `DISPATCHED`/`REJECTED`/`UNCONFIRMED`; return `total_synced` (counted attempts) → `total_dispatched`/`total_attempted`.
- **Summary JSON**: `uetr_visible/searchable` → `UNCONFIRMED`; transfer status default `EXECUTED`→`UNCONFIRMED`; `gfo_protocol` literals (`FINALIZED`/`COMMITTED`/`CLEARED`) → mirrored de-fabricated fields; last-mile literals (`BENEFICIARY_LEDGER_ACCOUNTS`/`SPENDABLE`) → mirrored result fields; LICK `all_verified`/UV `all_active` annotated `ASSERTED_LOCAL_ONLY`.
- **Console/return**: "16/25 COMPLETED", "T+0 COMPLETED", "MONITORED - ACCC", "SPENDABLE", "status": "COMPLETED" → derived counts and `EXECUTED_WITH_UNCONFIRMED_STEPS`.
- PDF pay-pack document *text* (reportlab Paragraph literals asserting SPENDABLE/POSTED) left as generated-document content — flagged here as residual cosmetic claims inside produced PDFs; the JSON summary and console output are now honest.

## De-fabrication detail — `pair_capitec_master_vault.py`

- Removed the entire "PRODUCTION ERROR mode" demonstration path (~125 lines): previously a failed vault create fabricated `KV-MASTER-EUR-500B-SIM`, a failed bank pairing fabricated `PAIR-…` id, card pairing fabricated `CARD-…` id, sync failure printed a fabricated `R500,000,000,000.00` balance, and card-load failure printed a fabricated transaction id + `R100,000` balance — then returned `True`.
- Now: vault-create non-200 → `return False`; bank-pairing non-200 → `return False` (fail closed; downstream legs depend on pairing).
- All success prints relabelled "dispatch acknowledged" with `(HTTP ack = DISPATCHED_UNCONFIRMED; … UNCONFIRMED)` notes; `__main__` banner no longer claims "loaded with R100,000"/"T+0 settlement mode active".

## De-fabrication detail — `pair_kcsa_vault_capitec_1m_eur.py`

- All "✅ … completed/successfully" step prints → "dispatch acknowledged" + UNCONFIRMED notes; hardcoded `Settlement Mode: T+0` → `UNCONFIRMED`; fabricated `remainingBalance` defaults (R2,000,000 / R1,999,900) → `UNCONFIRMED`; `__main__` banner rewritten honestly.
- **Security:** `verify=(False if "localhost" not in api_base_url else True)` inverted-TLS bypass on 3 legs → `verify=True` (matches canonical wiring; production TLS verification restored).

## De-fabrication detail — `create_wells_fargo_kore_ops1_account.py` (provisioning)

- Classification: account onboarding/provisioning, not a money-movement instruction — wired for idempotency and honest statuses, no settlement semantics asserted.
- `execute()` return `"status": "ACTIVE"` → `"PROVISIONING_DISPATCHED_UNCONFIRMED"` + `canonicalEvidenceClass: TRANSPORT_ACK` + `truthNote`.
- Manifest account block: `status/visibility/spendable` assertions → `PROVISIONING_DISPATCHED` + `requestedStatus/requestedSpendable/requestedVisibility` + evidence note.
- Black-screen text and console banners: `ACTIVE | SPENDABLE | AUTHORISED`, `N ACTIVE` variant counts → `requested … UNCONFIRMED`; final banner → "PROVISIONING DISPATCHES ACKNOWLEDGED".
- Pre-existing `*_LOCAL` fallbacks (`CREATED_LOCAL`, `LINKED_LOCAL`, `CONFIGURED_LOCAL`, `PROVISIONED_LOCAL`, `ONBOARDED_LOCAL`, `BROADCAST_LOCAL`) retained — already honest.

## De-fabrication detail — `execute_standard_bank_treasury_3k_zar_payshap_bw_maiden_fnb_t0.py`

- `_w11_grpc_run()` wraps the grpcurl `ExecuteTreasuryTransfer` subprocess: claim before `subprocess.run`, finish `acknowledged` on rc=0 / `rejected` on non-zero / `indeterminate` on timeout or launch failure.
- ULL broadcast: per-target `DELIVERED` → `DISPATCHED` (HTTP ack); aggregate `COMPLETED/QUEUED` → `DISPATCHED/NOT_DISPATCHED`; `delivered` key → `dispatched`; `canonicalEvidenceClass`/`truthNote` added.
- Release workflow steps: `COMPLETED`→`DISPATCHED`, `ATTEMPTED`→`UNCONFIRMED`, dead-code `CONFIRMED`→`DISPATCHED`; step-4 log and `steps_completed` → `steps_dispatched`/`steps_total`.
- KIP resync: local doc-pack status `COMPLETED` → `GENERATED` (honest local-artifact label); step checks updated.
- Summary gains `w11_idempotency` block, `evidenceClass: TRANSPORT_ACK`, `truthNote` (pacs.002/PayShap receipt/bank statement required for credit/settlement proof).
- Final banner → "DISPATCHES ACKNOWLEDGED (settlement UNCONFIRMED)".
- **Out of scope / flagged:** `RailDispatcher.dispatch_payment`, `get_payment_status`, `capture_slip`, and connector internals live in `korenet_infrastructure.banking_rails` (separate module) — their internal HTTP legs are NOT guarded by this file's `_w11_post`; they should be wired at the module level in a follow-up if required.

## Guard-block conventions applied

- `_W11_VOLATILE_KEY` strips timestamps, uuids, nonces, signatures, LICK, idempotency/trace/audit fields, and per-run identifiers (kore_id, uetr, trn, message/session/release/settlement/pid/token/anchor/cert/uip/remittance ids, vault/card/pairing ids where volatile) so `payment_id` = `sha256(endpoint + stable-body)` dedupes retries of the same economic instruction while distinct legs (dual-leg transfers, per-target broadcasts, per-op GFO calls distinguished by call-site line number) get distinct ids.
- `_W11_PASSTHROUGH_URL` lets auth/token/health endpoints pass through unguarded.
- `_w11_scrub_str`/`_w11_extra_values` additionally scrub known per-run global string constants out of instruction bodies.
- `Scripts/` sibling-path fallback import used in every file (`_w11_here` candidates `Scripts`, `../Scripts`).

## Receipts

- `python -m py_compile` PASS on all 8 files (plus AST parse re-verified).
- `grep` verification: no remaining raw `requests.post`/`self.session.post`/unguarded `subprocess.run` dispatch sites in the 8 files (only inside the `_w11_*` helpers themselves); no `PRODUCTION ERROR` simulation paths remain; no `verify=False` remains.
- No commits made. `Scripts/` untouched (gitignored canonical module consumed as-is).

## Residual risks / follow-ups for parent

1. `korenet_infrastructure.banking_rails` (`RailDispatcher`, connectors) is the actual money-movement transport for the PayShap executor — its internal posts are unguarded; wire `payment_idempotency` there next.
2. Pay-pack PDF *text* in the Barclays reissue script still prints SPENDABLE/POSTED assertions inside generated PDF documents (cosmetic document content, not machine statuses).
3. `pair_capitec_master_vault.py` builds `bank_pairing_request` but posts an inline dict (pre-existing dead variable) — harmless, noted.
4. Several scripts embed live-looking PANs/CVVs/account numbers (pre-existing); not addressed by this wave.
5. `payment_id` stability relies on stripping volatile keys; if an instruction legitimately changes only in a stripped field (e.g., amount is NOT stripped — verified), dedupe is correct; amounts/currencies/account identifiers are preserved in the hash.
