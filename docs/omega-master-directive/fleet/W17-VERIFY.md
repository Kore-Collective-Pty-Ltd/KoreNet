# W17-VERIFY — wave-16 shared `payment_idempotency` regression check

**Agent:** W17-VERIFY (wave-17)
**Branch:** `fix/omega-portal-img`
**Scope:** verify W16-FABRIC-SHARED promotion of `PaymentGuard` from gitignored
`Scripts/payment_idempotency.py` to tracked `services/shared/payment_idempotency.py`
(Scripts file is now a 52-line shim loader). Read-only; nothing committed.

## Verdict: PASS — no breakage found

---

## 1. Import smoke

| Command | Result |
|---|---|
| `sys.path.insert(0,'Scripts'); import payment_idempotency` | `C:\Code\KoreNetFinal\KoreNet\Scripts\payment_idempotency.py` |
| `sys.path.insert(0,'services/shared'); import payment_idempotency` | `C:\Code\KoreNetFinal\KoreNet\services\shared\payment_idempotency.py` |

Note on expectation: with `Scripts/` on `sys.path`, `__file__` is the **shim's**
path — by design. The shim (`Scripts/payment_idempotency.py:22-52`) locates the
canonical file via `_SHARED_FILE = <Scripts>/../services/shared/payment_idempotency.py`
and `importlib.util.spec_from_file_location`-loads it under the unique module
name `korenet_shared_payment_idempotency`, then re-exports every name in the
shared module's `__all__`. Verified live:

- `pi.PaymentGuard` → `<class 'korenet_shared_payment_idempotency.PaymentGuard'>`
- `pi.record_script_decision` → resolves (function from shared module)
- The shared module's own `__all__` (services/shared/payment_idempotency.py:70-89)
  includes `PaymentGuard`, `payment_post`, `payment_get`, `payment_request`,
  `wire_idempotency_key`, `PaymentIdempotency`, `record_script_decision`, etc.

## 2. Consumer spot-check (~140+ consumers confirmed; 15+ sampled across dirs)

Consumer census (direct `import payment_idempotency` / `from payment_idempotency
import` matches): **117 files in `Scripts/`**, 2 in `korenet_infrastructure/`,
4 in `services/` (incl. the shared test file), plus ~1700 root-level
`execute_*.py` scripts that mention the module (mostly comments + guarded
imports). All sampled consumers follow one of three safe patterns:

| Pattern | Where | Verdict |
|---|---|---|
| `sys.path.insert(<Scripts dir>); import payment_idempotency` | All `Scripts/*.py`, `Scripts/<bank>/*.py` (they compute `parents[1]` = Scripts), root-level `execute_*.py` (try/except fallback inserts `Scripts/` or `../Scripts`) | PASS — shim resolves `_SHARED_FILE` from its own `__file__`, cwd-independent |
| Lazy `korenet_infrastructure.payment.idempotency` loader | `korenet_infrastructure/api/business_suite/integration.py`, `sovereign/emergency_payroll_waypoints.py`, `banking_rails/{absa,zig}_connector.py`, `fabric/client.py`, `api/rails_router.py`, `bridges/life_bridge/finality_bridge.py`, `banking_rails/aceudo_gab_h2h.py` | PASS — see §4 |
| Direct `import payment_idempotency` after inserting Scripts path | `korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py:95-115` | PASS — inserts `repo/Scripts` into sys.path then imports; shim loads shared |
| `services/*` fallback | `services/investec-pb/investec_client.py:62-74`, `services/external_integrations/providers/payment_processors.py` | PASS — primary path is the in-package loader; `import payment_idempotency` is a best-effort fallback only |

No consumer does `from payment.idempotency import` — all in-package consumers
route through `korenet_infrastructure/payment/idempotency.py`.

Edge cases checked:
- Shim in a Scripts **subdirectory** consumer (`Scripts/standard_bank/execute_standard_bank_pacs008_1b_elaine_papa.py:62-72`): inserts `parents[1]` (Scripts) into sys.path → shim → shared. PASS.
- Shim `_SHARED_FILE` uses `os.path.abspath(__file__)/../services/shared` — works
  regardless of which directory the consumer sits in or what cwd is. PASS.
- Name collision: shim and loader both use `korenet_shared_payment_idempotency`
  as the spec name; loader loads shared FIRST by file path, so a previously
  imported shim cannot shadow it. PASS.

## 3. Tests

| Suite | Expected | Result |
|---|---|---|
| `pytest services/shared/ -q` | 151 | **151 passed** (72+72+7 dots, exit 0) |
| `pytest korenet_infrastructure/fabric/test_client_idempotency.py -q` | 15 | **15 passed** (exit 0) |
| `pytest tests/test_emergency_payroll_orchestrator.py -q` | 6 | **6 passed** (exit 0) |
| `pytest tests/test_emergency_payroll_employee_pack.py -q` | 4 | **4 passed** (exit 0) |

(Repo pytest config emits no summary line under `-q`; counts verified by dot
rows and exit code 0.)

## 4. korenet_infrastructure loader resolution

`korenet_infrastructure/payment/idempotency.py::load_payment_idempotency_module()`
(W16 order: shared-by-path first, Scripts shim last resort):

```
>>> load_payment_idempotency_module().__file__
C:\Code\KoreNetFinal\KoreNet\services\shared\payment_idempotency.py
>>> new_payment_guard()
<korenet_shared_payment_idempotency.PaymentGuard object>
```

Live resolution confirmed: **services/shared first**, guard instantiates.

## 5. Compile

`python -m py_compile` on all three files — **COMPILE_OK**:
- `Scripts/payment_idempotency.py` (shim, 52 lines)
- `services/shared/payment_idempotency.py` (canonical, 615 lines)
- `korenet_infrastructure/payment/idempotency.py` (loader, 206 lines)

Also verified `import korenet_infrastructure.fabric.client` succeeds from repo
root (fabric client is the W16 class-A consumer named in the wave task).

## Receipts

- Shim: `Scripts/payment_idempotency.py:22-52` — `_SHARED_FILE` path math +
  `spec_from_file_location("korenet_shared_payment_idempotency", ...)`.
- Shared: `services/shared/payment_idempotency.py:70-89` (`__all__`),
  `:93-102` (self-bootstraps `services/shared` onto sys.path for `payment_truth`).
- Loader: `korenet_infrastructure/payment/idempotency.py:53-106`.
- Git: HEAD `8b748f0c39`; W16 commit `ca47066eb1` present; no commits made by
  this agent.

## Issues / notes for parent

- None blocking. One cosmetic note: `payment_idempotency.__file__` reports the
  shim path (not the shared path) for Scripts consumers — expected, since the
  shim is the imported module; the executed code object comes from the shared
  file. `PaymentGuard.__module__` reads `korenet_shared_payment_idempotency`.
- `korenet_infrastructure/sovereign/emergency_payroll_orchestrator.py` still
  carries its own private loader that inserts `Scripts/` — functional, but it
  bypasses the shared-first resolution in `korenet_infrastructure/payment/
  idempotency.py`. Not a regression (pre-existing pattern, fails closed);
  candidate for a future cleanup wave, not W17 scope.
