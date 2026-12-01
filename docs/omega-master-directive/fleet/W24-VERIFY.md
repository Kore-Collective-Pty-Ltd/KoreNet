# W24-VERIFY — Wave-24 Verification + Final Sweep (Agent D)

Baseline: wave-23 commit `4b5c8645d8` ("wave-23: artifact/template fixes + TSX honesty + PS1 quarantine + C# residuals"). HEAD at check time: `97c958f6bf` (docs: wave-23 register update). No commit made by this agent.

## 1. git status (post-`4b5c8645d8`)

Large dirty tree — mostly unrelated parallel work: `packages.lock.json` churn across many modules, `Infrastructure/edge-nodes/configs/*.yaml`, `Infrastructure/helm/benjii-prime/values-*.yaml`, `services/benjii-prime/k8s.yaml`, `TreasuryCryptoService.cs`, PDFs under `site/usettl/banks/*`, `services/shared/benjii_outbound.py`, plus mass untracked `site/usettl/banks/*/` pairing-manifest dirs and scratch files (`.tmp-*`, `sqlq.py`, `w16_*`).

Wave-24 target files (`Untitled-1.py`, `Scripts/full_resync_force_post_gfo.py`, `korenet_portal/visibility_settlements.json`, `config/portal/visibility_settlements.json`, `config/blockchain/csrb-allocation-register.v1.25-amendments.json`, `generate_paypack777_2x200k_zar_tymebank_fnb.py`, `repair_r500m_marjorie_bingham_fund_verification.py`, `api/fastapi/pipeline_endpoints.py`, `tests/test_coreledger_state_truth.py`, deliverables dirs) are all **tracked and clean vs HEAD** — wave-24 agents A/C have not landed edits in the working tree yet (or finished without changes).

### Residual spendable grep (fast pass)

```
rg -l '"spendable":\s*True|"funds_spendable":\s*True|"apo_state":\s*"SPENDABLE"|apoState.*SPENDABLE' --glob '*.py' --glob '*.ts' --glob '*.tsx' ...
```

Hits (15 files):

- `_acr-ctx/**` (9 files) — context-snapshot copy dir, not live code. Ignore.
- `api/fastapi/pipeline_endpoints.py:2579` — `"apoState": "VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE"` — state-machine legend string, derived/legit.
- `tests/test_coreledger_state_truth.py:19` — assertion that `apoState = "SPENDABLE"` is *absent*; a guard, not residue.
- `repair_r500m_marjorie_bingham_fund_verification.py:399` — `"apo_state": "SPENDABLE" if fin.get("withdrawable") else "PENDING"` — derived conditional, acceptable.
- `deliverables/mt799-format-test-20261021/paypack777_template_{prepared,dispatch}.py`, `deliverables/bank-onboarding/2026-11-08/paypack777_template_prepared.py` — string "apoState SPENDABLE" inside MT799/camt.054 doc text; historical deliverable artifacts.
- **`generate_paypack777_2x200k_zar_tymebank_fnb.py:222,329`** — hardcoded expected-output fixture tuples `("status SETTLED   glPosted=1   apoState=SPENDABLE", G)` inside a "black_after" assertion block. This is a fabricated-claim fixture in a paypack generator — **genuine residue candidate**; file is clean vs HEAD, so not yet swept this wave. Recommend wave-24/next sweep targets it (or mark fixture as expected-simulated-output explicitly).

### Untitled-1.py (agent C target)

`rg 'PASSED_KYC|"kyc.*PASSED|blockNumber.*fabricat' Untitled-1.py` → **no matches** (exit 1). However `blockNumber` fabrication remains at lines ~1231 (`"blockNumber": 18750000 + int(time.time()) % 10000`) and ~1902 (PDF render). File unmodified vs HEAD → **agent C has not reached Untitled-1.py yet; still-in-flight/pending**.

### visibility_settlements.json (agent A target)

Both `korenet_portal/visibility_settlements.json` (470 KB, mtime Nov 4) and `config/portal/visibility_settlements.json` (465 KB, mtime Oct 27) contain SETTLED/SPENDABLE strings and are **unmodified vs HEAD** → agent A has not landed edits yet (mtimes predate wave-24). **Still-in-flight/pending**.

## 2. py_compile

```
python -m py_compile Untitled-1.py Scripts/full_resync_force_post_gfo.py "execute_royal_sikhomo_kingdom_sovereign_perpetual_treasury (1).py"
→ COMPILE_OK
```

## 3. JSON parse check

`korenet_portal/visibility_settlements.json` and `config/blockchain/csrb-allocation-register.v1.25-amendments.json` both parse cleanly (`JSON_OK`). Agent A's edits (if any land later) currently absent — files parse as committed.

## 4. Wave-23 .py compile sweep

`git show --name-only 4b5c8645d8 | grep '\.py$'` → only two Python files:

- `Scripts/full_resync_force_post_gfo.py` — compiled OK (above)
- `execute_royal_sikhomo_kingdom_sovereign_perpetual_treasury (1).py` — compiled OK (above)

No unverified wave-23 Python files remain.

## 5. Consolidation verdict

| Bucket | Files |
|---|---|
| Safe to stage as wave-24 | None yet from agents A/C — their target files are untouched vs HEAD. |
| Still-in-flight / pending | `Untitled-1.py` (fabricated `blockNumber` at ~1231/1902 remains; no KYC-fabrication hits), `korenet_portal/visibility_settlements.json`, `config/portal/visibility_settlements.json`, `config/blockchain/csrb-allocation-register.v1.25-amendments.json` |
| Residue flagged for sweep | `generate_paypack777_2x200k_zar_tymebank_fnb.py:222,329` — hardcoded `apoState=SPENDABLE`/`status SETTLED` expected-output fixtures |
| Parallel-session / do not stage | `packages.lock.json` files, `Infrastructure/**`, `services/benjii-prime/k8s.yaml`, `TreasuryCryptoService.cs`, `site/usettl/**` PDFs + untracked bank dirs, `services/shared/benjii_outbound.py`, `tests/test_benjii_outbound_sqlmcp.py`, scratch `.tmp-*`/`sqlq.py`/`w16_*` |
| Verified clean | `api/fastapi/pipeline_endpoints.py` (legend string only), `tests/test_coreledger_state_truth.py` (guard assertion), `repair_r500m_*.py` (derived conditional), both wave-23 `.py` files, both JSON files |

Recommendation: hold wave-24 staging until agents A and C land their edits; re-run the Untitled-1.py grep and JSON parse after they report. `generate_paypack777_2x200k_zar_tymebank_fnb.py` needs an explicit defab decision (fixture honesty label vs code change).
