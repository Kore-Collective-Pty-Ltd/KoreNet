# W20-STALE-TESTS — Wave-20 stale-test remediation

Branch: `feat/kcm1-payroll-readiness-runbook` (not switched). Scope: the 5 stable
failures documented by W19-FINAL-AUDIT plus the 3 adjacent collection errors.

## Headline finding — root cause of failures 4a/4b

Commit `502b075baf` ("Owner-directed cleanup and SBUKOACRES runbook binding",
32,716 files) swept **stale working-tree versions** of many files back into the
repo — the same failure class later partially repaired by `0c566f2983`
("restore 277 files reverted by stale-tree push"). Confirmed reverts found and
repaired here:

| File | Reverted FROM (correct, `502b075baf^`) | Reverted TO (stale, committed) |
|---|---|---|
| `config/fleet/omegafinal-observed-software-inventory.v1.json` | 2026-10-05 AKS snapshot, 11,419 workloads, sha `40fa5616…` | 2026-08-17 snapshot, 1,573 workloads, sha `a8be7157…` |
| `config/pipeline-project-m365.json` | omegaFinal binding `40fa5616…`/11,419 | rebound to `a8be7157…`/1,573 |
| `config/pipeline-project-domain-map.yaml` | planningRecord sha `8a883e74…` (matches good m365) | recomputed to `a327cad9…` (matches stale m365) |
| `artifacts/virtual_card_readiness/2026-05/emergency_payroll_virtual_cards_attestation_payload.json` | 2026-09-29, 312 cards all `activated`+ready | 2026-05-25, 170 cards, 169 `issued`/not-ready |
| `deploy/k8s/globalpipelines/deployment.yaml` | `KORENET_SQL_CONNECTION_STRING` binding, live-effect `true` (owner directive) | `KORENET_PG_CONNECTION_STRING` (postgres), live-effect `false` |
| `Scripts/verify_omegafinal_product_fabric.py` | subset counts check (tolerates extra count keys) | exact-equality counts check |
| `korenet_infrastructure/sovereign/transaction_blueprint.py` | present at canonical path | moved to `.acr-uetr-ctx/` (R100 rename) |

The contract `services/shared/omegafinal_product_fabric.v1.json`,
`tests/test_omegafinal_product_fabric.py`, and
`tests/orchestration/test_globalpipelines_orchestrator.py` were **never**
reverted — they still pin the good values, which is why collection failed.
Restoring the stale-reverted files (not weakening the pins) is the correct fix.

## Per-failure verdicts

### 1. `tests/test_payroll_finality_credit.py` — STALE TEST, fixed

`korenet_infrastructure/sovereign/payroll_finality_credit.py` is fail-closed by
design (W18-UPSTREAM-FAB): `settle_payroll_payment_finality` emits
`UNCONFIRMED`/`is_final=False`, `ensure_payroll_finality_and_credit` returns
`ok=False`, `ensure_all_payroll_finality_settled` returns `ok=False`,
`settledCount=0`, `total=2`. Updated the 3 tests to assert fail-closed
semantics while still pinning the real controls (FIN-CERT-/CL-/BK-REF-
prefixes, token issuance, `isFinal` False, `total` count). Source untouched —
the SETTLED assertions were the stale side.

### 2. `test_payroll_live_rail_arming` — STALE TEST (latent state bug), fixed

`Scripts/arm_payroll_live_rail_v1.py` is **not** contract-drifted: its report
always carries `envUpdates` on the success path. The KeyError came from the
W8-DELEGATORS `PaymentGuard` durable idempotency store
(`data/payment-idempotency.jsonl`): a prior acknowledged run of the same
`(period, target-runbook)` claim makes `claim.status == "duplicate"`, and the
`ALREADY_ARMED_DEDUPE` early-return report legitimately has no `envUpdates`
key — correct fail-closed dedupe behaviour, reproduced stably because the
store persists across runs.

Test fix (`tests/test_payroll_live_rail_arming.py`): point
`KORENET_PAYMENT_IDEMPOTENCY_PATH` at `tmp_path` (real PaymentGuard still
exercises claim/finish), stub `attest_payroll_funding` (real one rewrites
`.env` and drops repo artifacts per call), and no-op `record_script_decision`.
No assertion weakened — `envUpdates`, `statutoryRemittance`, and artifact
checks all still enforced.

### 3. `test_kcm1_frontend_bootstrap_contract` — STALE TEST, fixed

Commit `79443ce60c` added intentional scale-control governance to
`deploy/k8s/kcm1-frontend/deployment.yaml`:
`korenet.io/approved-replicas: "2"` +
`korenet.io/scale-down-requires: "authenticated-human-instruction"` annotations
and a `PodDisruptionBudget`. Test now pins the annotations explicitly (so the
guard cannot be silently removed) instead of expecting bare metadata.

### 4a. `test_globalpipelines_orchestrator.py` + `test_globalpipelines_core_rehearsal.py` — REAL-BUG side fixed (source restored)

Collection `RuntimeError: Pipeline Project OmegaFinal contract inventory binding
drift` — the contract/planning-record/inventory triple-binding was broken by
the `502b075baf` stale reverts (see table). Fix: restored
`config/fleet/omegafinal-observed-software-inventory.v1.json`,
`config/pipeline-project-m365.json`, and
`config/pipeline-project-domain-map.yaml` from `502b075baf^`. No test or
contract file was edited; all pins (11,419 workloads / `40fa5616…`) verified
correct against the restored evidence.

Two further latent failures surfaced once collection worked (both same root
cause, both fixed on the source side):

- `test_cards_cycle_verifies_existing_issuer_attestations` — WARN vs OK:
  restored the card attestation payload (312 activated cards vs stale 170
  mostly-`issued`).
- `test_globalpipelines_uses_verified_korenet_fabric_secret_binding` —
  KeyError `KORENET_SQL_CONNECTION_STRING`: repaired
  `deploy/k8s/globalpipelines/deployment.yaml` in place (kept the
  `79443ce60c` trimmed structure + scale-control PDB/annotations):
  `korenet-pg-connection-string` → `korenet-sql-connection-string` in the
  SecretProviderClass, env binding now
  `globalpipelines-secrets/KORENET_SQL_CONNECTION_STRING`, and
  `GLOBALPIPELINES_LIVE_EFFECT`/`SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT`
  restored to `"true"` per the owner directive the test cites (matches
  pre-revert manifest and `globalpipelines_service._validate_runtime_config`,
  which hard-requires the SQL DSN in Production).

Also restored `Scripts/verify_omegafinal_product_fabric.py` from `502b075baf^`
— the reverted exact-equality counts check could never pass against the
canonical inventory (which legitimately carries extra `nodes`/
`contextsObserved`/`contextsUnreachable` count keys); the parent subset check
is the correct contract.

### 4b. `test_sovereign_transaction_blueprint.py` — REAL-BUG (missing module), fixed

`korenet_infrastructure.sovereign.transaction_blueprint` was renamed into the
tracked scratch dir `.acr-uetr-ctx/` by `502b075baf` while the test (restored
by `0192635d23`) and `services/golden-age-system` still import the canonical
path. Restored the module byte-identical (the `.acr-uetr-ctx` copy is an
R100 rename of the original) to
`korenet_infrastructure/sovereign/transaction_blueprint.py`.

## Final test counts

`pytest` on all touched/affected files — **127 passed, 1 skipped, 0 failed**:

- `tests/test_payroll_finality_credit.py` — 3 passed
- `tests/test_payroll_live_rail_arming.py` — 2 passed
- `tests/test_kcm1_frontend_bootstrap_contract.py` — 8 passed
- `tests/orchestration/test_globalpipelines_orchestrator.py` — passed (incl. cards cycle + secret binding)
- `tests/test_globalpipelines_core_rehearsal.py` — passed
- `tests/test_sovereign_transaction_blueprint.py` — passed
- `tests/test_omegafinal_product_fabric.py` — 33 passed
- Collateral verified green: `test_globalpipelines_pg_database.py`,
  `test_globalpipelines_rollout_placeholders.py`,
  `runbooks/test_globalpipelines_rollout.py`,
  `runbooks/test_globalpipelines_image_build_workflow.py`,
  `orchestration/test_globalpipelines_state_store.py`,
  `test_core_cycles_shadow_gate.py`

## Documented-blocked / out-of-scope findings (same `502b075baf` sweep, NOT fixed — outside mandate)

Pre-existing failures in test files W19 did not list; each traces to another
stale revert but several have later commits on top, so they need per-file
triage rather than blanket restore:

- `tests/test_omegafinal_manifest_reconciliation.py::test_omegafinal_manifests_have_no_identity_or_digest_placeholders`
  — `deploy/k8s/tier-one-trading/deployment.yaml` lost the gated
  `REPLACE_WITH_TIER_ONE_CLIENT_ID` placeholder (502b revert; `79443ce60c`
  also touched the file afterwards).
- `tests/test_universal_node_mesh_omegafinal.py` — 4 failures:
  `declaredMainnets` 99 vs expected 109 (renderer data drift);
  `universal-node-mesh-omegafinal.yml` regressed to `runs-on: ubuntu-latest`
  (file also touched by later `1a8e9949f5` — needs selective restore);
  `config/fleet/universal-chain-services.omegafinal.yaml` missing 6 chains
  (cardano, ripple, solana, polkadot, quorum, hyperledger_besu — clean
  `502b075baf^` restore candidate);
  bitcoin-node chart values regressed to `korenetsacr…/korebtc-node` instead
  of upstream `bitcoin/bitcoin` (clean `502b075baf^` restore candidate).

Recommendation: a dedicated wave should diff `502b075baf` file-by-file for
other swept artifacts (32k files touched) — the pattern is confirmed
systemic, not limited to the files repaired here.

## Files changed (uncommitted, as instructed)

- `tests/test_payroll_finality_credit.py` — fail-closed assertions
- `tests/test_payroll_live_rail_arming.py` — hermetic idempotency store + funding stub
- `tests/test_kcm1_frontend_bootstrap_contract.py` — pin scale-control annotations
- `korenet_infrastructure/sovereign/transaction_blueprint.py` — restored module (new file)
- `config/fleet/omegafinal-observed-software-inventory.v1.json` — restored `502b075baf^`
- `config/pipeline-project-m365.json` — restored `502b075baf^`
- `config/pipeline-project-domain-map.yaml` — restored `502b075baf^`
- `artifacts/virtual_card_readiness/2026-05/emergency_payroll_virtual_cards_attestation_payload.json` — restored `502b075baf^`
- `deploy/k8s/globalpipelines/deployment.yaml` — SQL binding + live-effect restored (structure preserved)
- `Scripts/verify_omegafinal_product_fabric.py` — restored `502b075baf^` subset counts check

No commits made. No BeneficiaryCredit minted; no gate-controlled actions taken.
