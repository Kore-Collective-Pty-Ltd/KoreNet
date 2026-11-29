# W10-MISSING-SCRIPTS — Recovery of two orchestrator-referenced scripts

Wave-10 agent report. Branch `fix/omega-portal-img`. No commits made.

## Orchestrator references verified

`Scripts/orchestrate_sovereign_full_stack_v1.py`:

- `phase_topology_unify` (line ~561): `from run_unify_topology_orchestration import run_orchestration`, called as `run_orchestration(correlation_id, skip_topology_api=False, skip_deploy=skip_deploy)`.
- `phase_global_product_activation` (line ~781): runs `REPO / "Scripts" / "run_sovereign_stack_global_activations.py"` via `_run_script` with args `--correlation-id <id> --mode all --parallel-workers <n> [--skip-deploy]`, timeout `GLOBAL_ACTIVATION_TIMEOUT_SEC` (default 7200). Reads `summary.proofOfTruthOk`, `summary.httpFailures`, `summary.sovereignStackOrchestrateOk|success` for PARTIAL/FAILED degradation (lines ~806–816).
- `_run_script` (line ~291): returns `{"status": "SKIPPED", "reason": "<name> missing"}` when the script file is absent — the W8-MEGA-1 degradation path, verified truthful (see below).

## Script 1: `Scripts/run_sovereign_stack_global_activations.py` — FOUND, payment-dispatch capable, WIRED

**Sources found (identical md5 `7eb39e95…`, 1802 lines):**

- `.tmp/goodbuild/Scripts/run_sovereign_stack_global_activations.py`
- `.tmp-ctx/w2-mcp-runbook-executor/Scripts/run_sovereign_stack_global_activations.py`
- `.tmp-ctx/w2-stripe-webhook-injector/Scripts/run_sovereign_stack_global_activations.py`
- `_verify_main/Scripts/run_sovereign_stack_global_activations.py`

An older 1548-line variant exists only at `korenet-fresh/Scripts/` (md5 `f2853060…`) — superseded, not used. Only `__pycache__` `.pyc` files remained under `Scripts/` in this checkout; git history shows the file was removed with the lowercase `scripts/` tree retirement (`447df396c0`, `fc0de4abf1`), not recoverable as a tracked blob.

**Dispatch capability:** YES — ~83 POST call sites funneling through `_req` (plus `_req_credit_pool`, `_req_lick_body`, `_req_with_retry` wrappers): card orchestrate/fund+activate, `/api/v1/credit/allocate`, `/api/v1/bank-proxy/overdraft/activate`, `/api/AutoApproval/force-execute-approved-payments`, `/api/CreditLineActivation/activate-all-internal`, `/api/v1/cards/issue`, `/api/LiquidityCard/issue`, `/api/Vault/{id}/issue-card|pair-existing-card`, universal-ledger bridge anchor/bridge/broadcast/run-all, `/api/Unify/gfo/execute`, BankBridge full-retrieve, treasury credential issuance. Only unguarded POST is the bank-proxy OAuth2 client-credentials token fetch (fresh token required per run — correctly not deduped).

**Wiring applied** (copied `.tmp/goodbuild` version → `Scripts/`, then edited):

- Added `hashlib`, `threading` imports and `from payment_idempotency import PaymentGuard` (resolves `services/shared/payment_truth.py` `JsonlDedupeStore` at `data/payment-idempotency.jsonl`).
- Renamed transport `_req` → `_req_transport`; all ~83 call sites and the three wrapper helpers now flow through a new guarded `_req`.
- Guard semantics for POST only (GET/HEAD pass through):
  - `payment_id = GLOBAL-ACTIVATIONS:{METHOD}:{path}:{sha256(canonical body minus volatile keys)[:16]}`; volatile keys stripped recursively (correlationId/requestId/idempotencyKey/timestamp/nonce/sessionId/traceId family) so reruns dedupe while mutated instructions (amounts, accounts, entity ids) never collide.
  - `duplicate` (prior acknowledged) → returns ok result with `guard:"duplicate"` + `truthNote`, no re-dispatch.
  - `indeterminate` prior → returns ok=False `guard:"indeterminate"`, no auto-resubmit (fail-closed).
  - `PaymentConflict`/guard errors → ok=False `guard:"conflict"`, fail-closed.
  - `_GUARD_SEEN` in-process set: inner retry helpers (`_req_with_retry` on 502/503/504, 401 LICK/JWT fallbacks) re-enter `_req` for the same leg without re-claiming; the FIRST attempt's recorded outcome stands — an in-run retry never rewrites `indeterminate` into a false `acknowledged`.
  - `_guard_finish` outcome mapping: ok+HTTP<500 → `acknowledged`; HTTP 4xx → `rejected` (retryable); soft-passed 4xx → `rejected`, soft-passed 5xx/transport errors → `indeterminate`.
- Orchestrator contract preserved: `--mode all --parallel-workers --skip-deploy --correlation-id` argparse unchanged; summary JSON still prints `proofOfTruthOk`, `httpFailures`, `sovereignStackOrchestrateOk`, `success` — `_count_http_failures` treats `guard:"duplicate"` legs as non-failures and `guard:"indeterminate"` legs as failures (honest).

`py_compile`: PASS.

## Script 2: `Scripts/run_unify_topology_orchestration.py` — FOUND, non-dispatch, PLACED

**Sources found (identical md5 `1dfe7e0a…`, 598 lines):**

- `.tmp/goodbuild/Scripts/run_unify_topology_orchestration.py`
- `.tmp-ctx/w2-mcp-runbook-executor/Scripts/run_unify_topology_orchestration.py`
- `.tmp-ctx/w2-stripe-webhook-injector/Scripts/run_unify_topology_orchestration.py`
- `korenet-fresh/Scripts/run_unify_topology_orchestration.py`
- `_verify_main/Scripts/run_unify_topology_orchestration.py`

**Dispatch capability:** NO — header states "No payment/settlement execution"; phases are preflight/health, topology hydrate/deploy (helm/kubectl), master-vault sync, Unify orchestration calls, evidence sealing under `deployments/sovereign_evidence/topology_unify/<correlationId>/`. No PaymentGuard wiring required; placed verbatim.

**Compatibility fix applied:** `run_orchestration()` required keyword args `entity_id`, `account`, `swift` with no defaults, but `phase_topology_unify` calls it with only `correlation_id`, `skip_topology_api`, `skip_deploy` → would have raised `TypeError` → phase FAILED. Added defaults `DEFAULT_ENTITY`/`DEFAULT_ACCOUNT`/`DEFAULT_SWIFT` (env-overridable `KORENET_ORCH_*`, same defaults `main()` already used). Verified via import: signature now `(correlation_id, *, skip_topology_api, skip_deploy, entity_id='ABSAZAJJ_CORRIDOR', account='4110296083', swift='ABSAZAJJ')`.

`py_compile`: PASS.

## Orchestrator-phase status after recovery

- `topology_unify_vault_account`: previously SKIPPED/FAILED (missing file / TypeError); now executes `run_orchestration` and maps `overallPassed` → OK/FAILED/PARTIAL with `blockers` surfaced into `_evaluate_blockers` (line ~984).
- `global_product_activation`: previously SKIPPED via `_run_script` missing-file path; now runs the wired script under a per-leg PaymentGuard claim (`SOFV1:{correlationId}:global_product_activation`), with the existing FAILED→PARTIAL truth logic (lines ~810–815) and timeout→PARTIAL handling intact.
- W8-MEGA-1 degradation remains truthful and unchanged: `_run_script` missing → SKIPPED; `_execute_phase_steps` exception → FAILED; `_derive_overall_status` worst-case caps at PARTIAL/FAILED; `_unverified_legs` lists any non-OK leg. No orchestrator edits were needed.

## Constraints honoured

- Only `Scripts/*.py` created/edited + this report. `Scripts/` is gitignored (`.gitignore:156 /scripts/`, case-insensitive match) — files exist on disk, untracked, as expected. No commits.
- No `BeneficiaryCredit` minted anywhere; guard records are dispatch-idempotency claims only.
- `git status` clean for tracked files (both new scripts are ignored).
