# W5-BANK-FIX — bank-agent-node pairing vocabulary + fnb-qa-harness readiness

Scope: (a) residual pairing/rtn test failures flagged in `W4-TRUTH-PY.md`;
(b) `fnb-qa-harness` live 0/2-ready drift flagged in `STUBS-RUNTIME.md` /
`W4-DEPLOY-WIRE.md` §3. Cluster access read-only throughout
(`kubectl get/describe/logs` on `aks-korenet-banks-southafricanorth`).
No git commit. No live-state mutation.

---

## A. bank-agent-node pairing op-name mismatch — FIXED (test layer)

### Root cause

Commit `edc43efc85` correctly aligned the **guarded op names** in
`bank_agent/app.py` with the real pairing-manifest vocabulary:

- `receive_event` → `operation="PAYMENT_INSTRUCTION"` (app.py:431)
- `ingest_ledger_event` → `operation="LEDGER_SYNC"` (app.py:505)

Canonical manifests under `config/usettl/pairing-manifests/*.json`
(e.g. `standardbank.json:11-19`) grant exactly that vocabulary:
`PAYMENT_INSTRUCTION, DELIVERY_STATUS, GPI_TRACK, LEDGER_SYNC,
RECONCILIATION, SETTLEMENT_CONFIRM, INSTRUCTION_INGEST`.

The **residual mismatch was in the test fixtures**, which still minted
pre-`edc43efc85` snake_case operations that no real manifest can grant:

- `tests/test_pairing.py` `MANIFEST.allowedOperations =
  ["payment_receive", "ledger_observation"]` → every paired
  `receive_event` 403'd (`PAIRING_DENIED`), and five direct
  `g.check(operation="payment_receive")` calls exercised a name outside
  the canonical set.
- `tests/test_rtn.py` `_trusted_guard()` built a `PairingManifest` with
  `allowed_operations={"payment_receive", "ledger_observation"}` → the
  trusted-pairing early-ACK tests got `PAIRING_DENIED` 403s and
  `KeyError: 'rtn'`.

`PairingGuard.check` (`bank_agent/pairing.py:177`) does exact-set
membership — correct fail-closed behaviour; no code change needed there.
The correct layer to fix was the fixtures, not the guard (widening the
guard to accept both vocabularies would re-admit names KSSCP manifests
never issue).

### Changes (tests only — no production code touched)

| File | Change |
|---|---|
| `services/bank-agent-node/tests/test_pairing.py` | `MANIFEST.allowedOperations` → `["PAYMENT_INSTRUCTION","LEDGER_SYNC","RECONCILIATION"]`; `allowedLedgerScopes` → canonical `["settlement","reconciliation","nostro","vostro"]`; five `operation="payment_receive"` call sites → `"PAYMENT_INSTRUCTION"`. `test_operation_outside_allowed_set_denied` still uses `"settlement_request"` (correctly denied). |
| `services/bank-agent-node/tests/test_rtn.py` | `_trusted_guard()` `allowed_operations` → `{"PAYMENT_INSTRUCTION","LEDGER_SYNC"}`. |

### Verification

`python -m pytest tests -q` in `services/bank-agent-node`:
**49 passed** (was 44 passed / 5 failed). No manifest/helm changes, so no
`helm template`/`lint` required for this part.

---

## B. fnb-qa-harness 0/2 Ready — LIVE-STATE, bank-side dependency (no repo defect)

### Live evidence (read-only, `aks-korenet-banks-southafricanorth`, ns `korenet`)

| Check | Result |
|---|---|
| Pods | `fnb-qa-harness-7b79ccd475-{lzv2z,qdzkk}` — 2/2 Running 17d, **0 restarts**, 0/1 Ready |
| Probe events | `Readiness probe failed: HTTP probe failed with statuscode: 503` ×109203 over 17d (kubelet) |
| Pod logs (both) | `/health` → 200 OK; every `/readyz` → 503 with sole unmet requirement: `"FNB QA plan expired on 2026-09-11; request a new plan from FNB"` |
| Secret | `fnb-qa-harness-secrets` exists with `clientId`, `clientSecret`, `accountId` — **credentials ARE provisioned**; plan expiry is the only gap |
| Live ConfigMap | `fnb-qa-calendar` last map entry `actualDate 2026-09-11 → qaDate 2026-10-03` — **byte-identical to repo** `services/fnb-qa-harness/k8s-calendar-configmap.yaml` |
| Deployment | image `fnb-qa-harness:1.0.1` (repo k8s.yaml pins same), probes `/health`+`/readyz` on 8080 — match `app.py` routes |
| Desired-state | `config/desired-state/cluster-sa-southafricanorth.korenet.json:219-234` — Min/Max=2, `Required=false`, `Baseline.knownDegraded` — comparator verdict DIVERGED is correct-by-design |

### Why readiness fails — by design

`app.py:184-221` `/readyz` fails closed when
`qa_calendar.plan_status()["expired"]` — the FNB-issued September 2026 QA
plan (`2026_September_QA_plan.xlsx`, coverage `2026-08-17..2026-09-11`
actual dates) no longer covers today (2026-11-24). The harness cannot
resolve a `requestedExecutionDate` QA date without the bank-issued map
(`qa_calendar.py` refuses to extrapolate offsets — correct money-path
doctrine). Probe path, port, env (`FNB_QA_CALENDAR_PATH=/etc/fnb/
qa-calendar.json`), ConfigMap mount and secret wiring are all correct in
repo and live. **No repo-side config defect exists; nothing to fix in
manifests.**

### Owner action required (cannot be done repo-side)

1. Obtain the next FNB QA plan workbook from First National Bank.
2. `python Scripts/generate_fnb_qa_calendar.py` (regenerates
   `services/fnb-qa-harness/k8s-calendar-configmap.yaml` +
   `config/fnb/qa-calendar.json`).
3. `kubectl --context aks-korenet-banks-southafricanorth -n korenet apply
   -f services/fnb-qa-harness/k8s-calendar-configmap.yaml`
   (`qa_calendar.load()` re-reads on ConfigMap mtime change — pods pick it
   up without restart; header still recommends `rollout restart
   deploy/fnb-qa-harness` for a clean flip).
4. Re-verify: `/readyz` → 200, pods Ready, DSM report for
   `dsm-region-sa-southafricanorth-korenet-v1` clears the
   `fnb-qa-harness` drift entry.

Until FNB issues a new plan the 503 is the **truthful** state — the
`knownDegraded` baseline annotation already records this.

---

## Files changed

- `services/bank-agent-node/tests/test_pairing.py` — fixture vocabulary → canonical
- `services/bank-agent-node/tests/test_rtn.py` — `_trusted_guard()` vocabulary → canonical
- `docs/omega-master-directive/fleet/W5-BANK-FIX.md` — this report

## Commands run

- `python -m pytest tests -q` (services/bank-agent-node): 49 passed
- `kubectl --context aks-korenet-banks-southafricanorth -n korenet get pods/deploy/describe/logs/cm/secret` — read-only evidence above
