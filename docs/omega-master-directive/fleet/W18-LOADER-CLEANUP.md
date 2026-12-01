# W18-LOADER-CLEANUP — surgical fixes report

Branch: `fix/omega-portal-img`. Scope: loader refactor, vocabulary drift map,
`Untitled-1.py` status, parallel-session file compile checks. No commits made.

---

## 1. Private loader bypass — FIXED

`korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` carried a
private `_load_payment_idempotency_module()` that inserted `Scripts/` into
`sys.path` and imported the bare `payment_idempotency` name — bypassing the
shared-first resolution promoted in W16-FABRIC-SHARED (W17-VERIFY note).

### Diff summary (`emergency_payroll_orchestrator.py`, net −25/+13 lines)

- Removed `import sys` (only used by the old loader's `sys.path.insert`).
- Removed module-level cache globals `_IDEM_MODULE` / `_IDEM_MODULE_LOADED`
  (canonical loader caches internally).
- `_load_payment_idempotency_module()` now delegates to
  `korenet_infrastructure.payment.idempotency.load_payment_idempotency_module()`
  via a lazy in-function import, preserving the module's load-where-absent
  posture. Wrapper name kept so the single call site
  (`_payment_guard()`, ~L1439) is unchanged.
- New resolution order (inherited from canonical loader):
  1. `services/shared/payment_idempotency.py` — tracked canonical
     `PaymentGuard` (preferred, no Scripts dependency).
  2. `Scripts/payment_idempotency.py` — legacy shim, last resort only.
- Fail-closed preserved: loader returns `None` when neither location loads;
  `_payment_guard()` then sets `self._idem_guard = None` and dispatch fails
  closed rather than moving money unguarded.

### Verification

- `python -m py_compile korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` — OK
- `python -m pytest tests/test_emergency_payroll_orchestrator.py -q` — **6 passed** (expected 6)

---

## 2. Vocabulary drift — dialect map (no rename performed)

W17 siblings used two sanctioned dialects. Per W17-CLEANUP §"Vocabulary",
both sit inside the W15-TRUTH vocabulary (`UNVERIFIED / NOT_* / UNCONFIRMED`);
owner may later pick one. **No mass-rename done — risk > benefit.**

| Dialect | Tokens | Used by | Typical surface |
|---|---|---|---|
| **A — explicit floor** (W17-RESIDUAL-DEFAULTS) | `UNCONFIRMED_NOT_EVIDENCED`, `NOT_EVIDENCED`, `NOT_POSTED`, `UNVERIFIED` | `payroll_m1_token_reconciliation.py`, `fourone7_vault_orchestrator.py`, `swift_field86.py`, `ledger_sync.py`, `account_unity_view_orchestrator.py`, `persistence/sql_database.py`, `services/multicurrency_settlement.py`, `genesis/settlement_pack_generator.py`, `services/bank_wells_fargo_usa.py`, `services/autonomous_orchestrator.py` | parameter/dataclass/`.get()` defaults where a caller may supply a real evidenced value; header banner `W17-RESIDUAL-DEFAULTS` |
| **B — short form** (W17-CLEANUP / W15-TRUTH) | `UNCONFIRMED`, `PENDING`, `UNVERIFIED`, `NOT_*` | `emergency_payroll_employee_pack.py`, `emergency_payroll_paypack.py`, `payroll_final_recon_pack.py`, `api/uv_search_router.py`, `korenet_portal/app/deals.py`, `bank_edge_docs.py`, assorted `Scripts/generate_*` | `or "<absent-floor>"` fallbacks on read/report surfaces; `PENDING` where the field is a state-machine value (`apo_state`, `uv_state`) and `PENDING` is a valid ledger state |

Equivalence notes for the register:

- `UNCONFIRMED` (B) ≙ `UNCONFIRMED_NOT_EVIDENCED` (A) — same semantic floor,
  A is self-describing, B is the short W15 token.
- `PENDING` (B) ≙ `NOT_EVIDENCED` (A) in spirit, but is deliberately a
  *valid state* rather than a `NOT_*` marker — used only where the target
  field has `PENDING` in its state enum (e.g. `uv_sync_ledger`).
- `autonomous_orchestrator.py` mixes both in one string:
  `"UNCONFIRMED_NOT_EVIDENCED - UNCONFIRMED - NOT_EVIDENCED"` — tolerated,
  human-readable composite, left as-is.

---

## 3. `Untitled-1.py` — unchanged

W17-CLEANUP assessment stands (fake bank documents, `PASSED-KYC` literals,
synthesized escrow). Owner decision still pending.

Current state: **tracked file, clean** — `git status` shows no modification,
`git diff` empty for the path. The parallel session has NOT touched it since
the W17 assessment. (`git log` last touched by wave-13/14/15 truth commits.)
Copies also exist under `.w13tmp/orig/`, `.wt-pr2/`, `.wt-unified-build/`
(worktree/scratch trees, not the canonical root file).

---

## 4. Parallel-session files — compile check only

| File | `git diff --stat` (uncommitted) | `py_compile` |
|---|---|---|
| `services/fnb-edge/app.py` | +16 lines | **OK** |
| `services/shared/benjii_outbound.py` | +9/−3 (12 changed) | **OK** |

Both compile clean. Status only — no review or modification performed
(parallel-session ownership).

---

## Constraints honoured

- Only `emergency_payroll_orchestrator.py` edited + this report written.
- No commits. No `BeneficiaryCredit` minted. Fail-closed dispatch semantics
  unchanged.
