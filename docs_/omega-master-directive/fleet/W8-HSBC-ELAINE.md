# W8-HSBC-ELAINE — truth-model wiring for the three W7 known-gap dispatchers

**Wave:** 8 · **Agent:** W8-HSBC-ELAINE · **Branch:** `fix/omega-portal-img` (uncommitted; `Scripts/` is gitignored — all script changes are working-tree only)
**Scope:** `Scripts/execute_hsbc_uk_fund_withdrawals.py`, `Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py`, `Scripts/execute_ms_instruments_live.py` (exact filename confirmed — W7 gap #6).
**Canonical modules:** `services/shared/payment_truth.py`, `services/shared/truth_wiring.py`, `Scripts/payment_idempotency.py` (`PaymentGuard`, `record_script_decision`).

## Headline finding

Two of the three "executors" contain **no transport dispatch at all** — and both were
minting fabricated completion evidence:

- `execute_hsbc_uk_fund_withdrawals.py` — printed "Executing withdrawal via server-side
  gRPC Fabric..." but contains **zero** gRPC/HTTP/subprocess calls. It built a payload,
  LICK-signed it, then fabricated `status: COMPLETED`, `settlement_status: T+0_SETTLED`,
  `ull_broadcast: COMPLETED`, `mt103_generated: true`, `kip_pack_generated: true`, and a
  `blockchain_tx_hash` derived from `sha256(operation_id)` — a synthetic hash, not a chain
  transaction. 100B USDT (TRC20) + 10K BTC legs.
- `execute_elaine_papas_1b_usd_fedwire_escrow.py` — imports `requests`, builds auth headers
  and MT103/pacs.008 messages, but **never calls any endpoint**. It fabricated a
  `FEDWIRE_CREDIT_APPLIED` confirmation (`creditStatus: CONFIRMED`,
  `settlementStatus: COMPLETED`), a deep-ledger trace asserting
  `BENEFICIARY_CREDIT_POSTING: COMPLETED` with `receiverLedger.status: POSTED`, 8/8
  "post-settlement monitoring" checkpoints `COMPLETED`, a 7-step release workflow
  `COMPLETED`, and top-level `status: COMPLETED` for a USD 1B Fedwire.

Per doctrine both were de-fabricated and fenced: the guard outcome is recorded
`indeterminate` (outcome unverifiable — nothing was or could have been transmitted),
which **fail-closes every rerun of the same leg** until an operator reconciles the
durable idempotency record (`data/payment-idempotency.jsonl`).

`execute_ms_instruments_live.py` is the only one with real dispatch surfaces, and those
are now guarded per leg.

## Per-file detail

### `Scripts/execute_hsbc_uk_fund_withdrawals.py`

**Legs (2, parallel via ThreadPoolExecutor):**
- `execute_usdt_withdrawal` → 100B USDT TRC20, `INF-01-SOV` → `VAULT-HSBC-UK-C20071E1051C`
- `execute_btc_withdrawal` → 10K BTC, `INF-01-SOV` → `VAULT-HSBC-UK-C20071E1051C`

Both refactored into a shared `_execute_withdrawal_leg(asset_type, network, amount)`
(single wiring point; wrappers preserved so `execute_parallel_withdrawals` is unchanged).

**Wiring:**
- `PaymentGuard` instantiated in `__init__` (`self._payment_guard`); `threading.Lock`
  (`self._decision_lock`) serialises `record_script_decision` across the two legs because
  the shared `OutcomeDecisionLog` is not internally locked. The dedupe store itself is
  cross-thread/process safe (`JsonlDedupeStore.exclusive()` OS advisory lock).
- Stable `payment_id`: `HSBC-UK-WITHDRAW:{src}>{dst}:{ASSET}:{NETWORK}:{amount}`.
  Volatile `operation_id` (timestamped), LICK signature, and payload timestamp are
  excluded from both payment_id and the instruction hash.
- Instruction (stable): source/destination vault, asset_type, network, amount, currency,
  owner.
- Claim before the would-be dispatch; `duplicate` → `ALREADY_DISPATCHED` record +
  idempotent skip; `indeterminate` → `INDETERMINATE` record + `fail_closed` decision;
  guard exceptions → `FAILED` + `IDEMPOTENCY_GUARD` error (fail-closed, no record minted).
- Proceed path: payload built + LICK-signed as before, then guard `finish(...,
  "indeterminate")` — no transport exists, outcome unverifiable — plus `fail_closed`
  decision (`NO_TRANSPORT_DISPATCH`).

**De-fabrication:** record `status` `COMPLETED`→`INSTRUCTION_PREPARED`,
`dispatchPerformed: false`, `transaction_id`/`blockchain_tx_hash`/`settlement_status` →
`None`, `ull_broadcast` → `NOT_DISPATCHED`, `mt103_generated`/`kip_pack_generated` →
`false`, `canonicalEvidenceClass: None` + `truthNote` on every record variant.
Summary block now counts `INSTRUCTION_PREPARED` / blocked (`ALREADY_DISPATCHED`,
`INDETERMINATE`) / `FAILED` instead of `COMPLETED`.

**Gates preserved:** Key Vault credential retrieval (JWT + LICK HMAC), ClientSecret vs
DefaultAzureCredential selection, parallel execution, JSON evidence output — all
untouched. No approval phrase/dry-run existed; none added or removed.

**Receipts:** `data/payment-idempotency.jsonl` claim+indeterminate records per leg;
`data/script-payment-decisions.jsonl` `fail_closed` decisions per leg.

### `Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py`

**Leg (1):** USD 1,000,000,000 Fedwire, `VAULT-JPM-TREASURY-USD-01` (CHASUS33) →
Elaine D. Papas Escrow (CITIUS33, ABA 21000089, acct 6877035346).

**Wiring:**
- `PaymentGuard` + `record_script_decision` imported; guard instantiated inside
  `execute_fedwire_transfer`.
- Stable `payment_id`: `ELAINE-PAPAS-FEDWIRE:{source_vault}:{beneficiary_swift}:
  {beneficiary_account}:{currency}:{amount}` — all module constants. Volatile
  `transfer_id`/`kore_id`/`uetr`/`imad` (uuid/timestamp-derived) excluded from the
  instruction hash.
- Claim after identifier generation, before artifact generation; `duplicate` /
  `indeterminate` → early return with `success: False`, status
  `ALREADY_DISPATCHED`/`INDETERMINATE`, `dedupeSkipped`, `canonicalEvidenceClass: None`,
  `truthNote`, `fail_closed` decision; guard exception → `FAILED` (all early returns
  carry every key `main()` reads).
- Proceed path runs all 10 artifact steps unchanged, then `finish(..., "indeterminate")`
  + `fail_closed` decision (`NO_TRANSPORT_DISPATCH`) **before** `transfer_record` is
  compiled and written, so the persisted JSON carries the de-fabricated labels.

**De-fabrication (applied to the artifact dicts pre-persist):**
- `creditConfirmation`: `creditDetails.creditStatus` CONFIRMED→`UNCONFIRMED`,
  `settlementDetails.settlementStatus` COMPLETED→`NOT_DISPATCHED`,
  `lickAuthentication.status` VERIFIED→`GENERATED`.
- `deepLedgerTrace`: level3/4/5 COMPLETED→`NOT_PERFORMED` (incl. the fabricated
  `BENEFICIARY_CREDIT_POSTING`), sender/receiver ledger POSTED→`NOT_POSTED`.
- `hummingbirdTrace`/`sniffsniffTrace` level5 CONFIRMED→`UNCONFIRMED`.
- `postSettlementMonitoring`: status→`NO_DISPATCH_TO_MONITOR`,
  `finalStatus`→`NOT_DISPATCHED`, all 8 checkpoints COMPLETED→`NOT_OBSERVED`.
- `releaseWorkflow`: `overallStatus`→`NOT_DISPATCHED`, all 7 steps→`NOT_PERFORMED`.
- Every artifact + `transferExecution` + result dict: `canonicalEvidenceClass: None` +
  `truthNote`; top-level `status` COMPLETED→`INSTRUCTION_PREPARED`,
  `dispatchPerformed: false`. Banner log corrected to "NO RAIL DISPATCH PERFORMED".

**Residual (documented, not silently fixed):** `releaseCodes` are random-UUID
placeholders presented as release/escrow/IMAD-OMAD codes; `confirmationType:
FEDWIRE_CREDIT_APPLIED` and analysis-trace sub-statuses (CLEAN/VERIFIED/ACTIVE) remain
as template labels — all covered by the artifact-level `truthNote`/`canonicalEvidenceClass:
None`. No `BeneficiaryCredit`/`EndToEndCompletion` evidence class is minted anywhere.

**Gates preserved:** `KORE_LICK_HMAC_KEY` env requirement (`get_hmac_key` raises),
`KORENET_PROD_TOKEN`/JWT path, "NO SIMULATION - PRODUCTION MODE ONLY" posture —
untouched. No approval phrase/dry-run existed; none added.

**Receipts:** idempotency claim + `indeterminate` finish per run; `fail_closed`
decision per run in `data/script-payment-decisions.jsonl`.

### `Scripts/execute_ms_instruments_live.py`

**Dispatch surfaces mapped:**
1. `runbooks.execute` MCP JSON-RPC call inside `_run_runbook` — the gated live
   execution dispatch for `RB-MS-TREASURY-SEED-50B-USD-001` and
   `RB-MS-PROMISSORY-BOND-1B-USD-001` (confirmation phrases `CONFIRM RUNBOOK EXECUTION: …`
   passed through unchanged).
2. `POST /api/v1/bonds/promissory` (`_bond_api_1b_probe`) — despite the "probe" name this
   is a real instrument-creation POST (BondAmount 1B); now guarded.
3. `POST /api/treasury/transfer/validate` (`_treasury_validate`) — **reviewed, not
   guarded**: validation endpoint only (W6-PY-EXEC classification); guarding it would
   break legitimate re-validation since an acknowledged claim dedupes the check.
4. `POST /api/v1/eventbus/publish` (`_publish_audit`) — notification/audit only, not
   money movement; unguarded.
5. `_generate_pack`/`_seal_pack`/`_ensure_runbook_mcp` — local doc generation + MCP
   server bootstrap; no dispatch.

**Wiring:**
- Module-level `_get_payment_guard()` singleton; `sys.path` insert for `Scripts/`.
- **Runbook gate:** `payment_id = MS-INSTRUMENTS:{runbook_id}:{instrument_key}`;
  instruction = {runbookId, instrument, dryRun:false, approvedExecution:true} —
  `correlationId` excluded (per-run tracing value). Claim before `_mcp_call`; on
  proceed, `finish` mapped from the REAL MCP result: `serverUnavailable`/transport →
  `indeterminate`; `success:true` → `acknowledged`; otherwise → `rejected` (definitive
  runbook-engine refusal, retry-safe). `duplicate`/`indeterminate` claims produce a
  `guard_blocked` FAILED gate result → `runbook_mcp_gate_failed` blocker → runbook
  fails closed; guard exceptions fail closed the same way.
- **Bond API:** `payment_id = MS-INSTRUMENTS:BOND-PROMISSORY-API:USD:1000000000`;
  instruction excludes volatile `Purpose` (embeds CORRELATION_ID) and `MaturityDate`.
  Same claim/finish mapping on the `_api_post` result (ok→acknowledged, 4xx→rejected,
  unavailable/5xx→indeterminate); duplicate/indeterminate → `guard_blocked` result that
  flows into the existing cap-probe note logic without inventing API fields.
- **Decisions:** `record_script_decision` per runbook — `accept_for_purpose` only when
  the gate returned a real MCP ack (`evidence_ref: mcp:runbooks.execute:{runbook_id}`),
  else `fail_closed`; per bond-API outcome — `accept_for_purpose` with
  `evidence_ref: api:POST /api/v1/bonds/promissory:{status}` on ack, `fail_closed`
  otherwise and on guard blocks.

**Gates preserved:** confirmation phrases, `dryRun:false`/`approvedExecution:true`
parameters, runbook dependency ordering (`depends_on`/`rb1_ok`), MCP health/bootstrap,
evidence sealing, audit publish, exit-code logic — all untouched. Truth wiring wraps the
dispatches; nothing was weakened.

**Receipts:** idempotency records per runbook leg + bond API leg; outcome decisions in
`data/script-payment-decisions.jsonl`; per-runbook `execution_complete.json` /
`execution_summary.json` under `deployments/sovereign_evidence/morgan_stanley_instruments/`.

## Verification

- `python -m py_compile` — **all 3 files PASS**.
- No commits made; `Scripts/` gitignored (working-tree only). Report is the only
  tracked-file addition.
- No `BeneficiaryCredit`/`EndToEndCompletion` minted; labels cap at `None` +
  `truthNote` (no real transport ack exists on the HSBC/Elaine legs) or real
  transport outcomes on the MS legs.
- No fabricated `COMPLETED`/`SETTLED`/`CLEARED`/`FINAL` defaults remain on asserted
  real-world outcomes in the touched files.

## Notes for the parent agent

- The HSBC and Elaine scripts are now permanently fenced per leg: first run records
  `indeterminate`, every subsequent identical run is refused until an operator
  reconciles `data/payment-idempotency.jsonl`. If the intent is for these to become
  real executors, a transport dispatch (with a real ack) must be implemented first —
  the `NO_TRANSPORT_DISPATCH` decisions say exactly that.
- W7 gap items #1–3 (`fabric_ops/*`, `execute_fabric_vale_wise.py`) and #7–10
  (mega-orchestrators, payroll delegates, pacs008 connectors, onboarding scripts)
  remain open for other waves.
