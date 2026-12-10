# Benjii Prime — Operational Runbook

The Benjii Prime control plane is KoreNet's sovereign, single-authority,
policy-governed, event-driven runtime. This runbook covers local/staging
operation, the runtime commands, break-glass, and the manual-approval
canary release + rollback for AKS `akskoreneet`.

- **Service:** `services/benjii-prime/app.py` (FastAPI)
- **Runtime modules:** `services/shared/benjii_*.py` (pure-stdlib, offline-testable)
- **Chart:** `Infrastructure/helm/benjii-prime`
- **Pipeline:** `.github/workflows/benjii-prime-release.yml`
- **Tests:** `tests/test_benjii_prime_runtime.py`

Doctrine: fail-closed, audit-first, NO_SILENT_FAILURES. Unknown actions are
denied by default — including under break-glass.

---

## 1. Canonical flow

```
Inbound Event -> Normalization -> Brain -> Policy -> Approval Check ->
Break-Glass Check -> Execute -> Audit -> EventBus -> Notification -> Metrics
```

Every step emits a hash-chained audit record and a structured EventBus envelope.

---

## 2. Run locally

```powershell
$env:PATH="$env:USERPROFILE\.local\bin;$env:PATH"
$env:PYTHONPATH="$PWD\services\shared;$PWD\services\benjii-prime"
$env:RUNTIME_ENV="dev"; $env:SAFE_MODE="false"; $env:BENJII_GATE_ENFORCE="false"
uvicorn app:app --host 0.0.0.0 --port 8080
```

The runtime falls back to an in-process EventBus when `SERVICE_BUS_NAMESPACE_FQDN`
is unset (no Azure credentials required).

Run the tests:

```powershell
$env:PYTHONPATH="$PWD\services\shared"
python -m pytest tests/test_benjii_prime_runtime.py -q
```

---

## 3. Run in staging

Staging uses the real Service Bus and enforces the operational gate.

```bash
helm upgrade --install benjii-prime Infrastructure/helm/benjii-prime \
  -n default -f Infrastructure/helm/benjii-prime/values-staging.yaml \
  --set image.tag=<TAG> --wait
```

Smoke check:

```bash
POD=$(kubectl get pods -n default -l app=benjii-prime -o jsonpath='{.items[0].metadata.name}')
kubectl exec -n default "$POD" -- \
  python -c "import urllib.request;print(urllib.request.urlopen('http://localhost:8080/api/v1/runtime/health').read().decode())"
```

---

## 4. Runtime commands (the command bridge)

All commands POST to `/api/v1/runtime/command` with `{ "command": <CommandClass>, "params": {...} }`.

| Command | Effect |
|---|---|
| `RUN_EXTREME_SIMULATION` | Run the EXTREME_LIMITS phase |
| `RUN_REAL_WORLD` | Run the REAL_WORLD_BEHAVIOR phase |
| `RUN_FINANCIAL_CLOSE` | Run the FINANCIAL_CLOSE phase |
| `RUN_FULL_SIMULATION_SUITE` | Run all phases, aggregate PASS/CONDITIONAL_PASS/FAIL |
| `HOLD_PAYMENT` / `RELEASE_PAYMENT` | Payment control (release is CRITICAL, approval-gated) |
| `LOCK_VAULT` | Vault governance lock (never destructive key deletion) |
| `REROUTE_TRAFFIC` | Infrastructure reroute |
| `ACTIVATE_BREAK_GLASS` / `DEACTIVATE_BREAK_GLASS` | Break-glass control |
| `REQUEST_APPROVAL` / `APPROVAL_GRANTED` / `APPROVAL_REJECTED` | Approval workflow |
| `VALIDATE_DEPLOYMENT_READINESS` | Produce a readiness report |
| `PREPARE_PROD_RELEASE` | Produce release + rollback plans |
| `VALIDATE_CANARY` | Validate canary health |
| `EXECUTE_ROLLBACK_PLAN` | Dispatch rollback intent to the pipeline |

Example — full simulation suite:

```bash
curl -sX POST localhost:8080/api/v1/runtime/command \
  -H 'content-type: application/json' \
  -d '{"command":"RUN_FULL_SIMULATION_SUITE","correlationId":"ops-1"}'
```

---

## 5. Request an approval

A CRITICAL action (e.g. `RELEASE_PAYMENT` in production) returns
`PENDING_APPROVAL` with an `actionId`. Grant it:

```bash
curl -sX POST localhost:8080/api/v1/runtime/command -H 'content-type: application/json' \
  -d '{"command":"APPROVAL_GRANTED","correlationId":"ops-2",
       "params":{"actionId":"<ACTION_ID>","approver":"cfo","approverRole":"executive"}}'
```

Production `RELEASE_PAYMENT` needs both `executive` **and** `security`. When all
required roles have granted, the action auto-executes and is fully audited.
Inspect the queue: `GET /api/v1/runtime/approvals`.

---

## 6. Activate break-glass (emergency)

```bash
curl -sX POST localhost:8080/api/v1/runtime/command -H 'content-type: application/json' \
  -d '{"command":"ACTIVATE_BREAK_GLASS","correlationId":"sev1",
       "params":{"reason":"P1 settlement outage","ttlSeconds":600}}'
```

Break-glass is **time-limited** (auto-expires), **audited**, emits a **CRITICAL**
notification, and flags executions `BREAK_GLASS`. It relaxes standing approvals
for KNOWN eligible actions only — it never permits unknown actions, never
disables audit/EventBus/notifications. Deactivate with `DEACTIVATE_BREAK_GLASS`.
State: `GET /api/v1/runtime/breakglass`.

---

## 7. Prepare the production release package (AKS `akskoreneet`)

No unattended production apply. Run the pipeline with `workflow_dispatch`:

1. **`prepare-prod-release`** — builds the image, generates the deployment
   readiness report + release plan + rollback plan (fails if readiness is not
   met). Artifact: `benjii-prime-release-package.json`.
2. **`canary`** — MANUAL APPROVAL via the `benjii-prime-production-canary`
   protected environment. Deploys at the canary weight and validates health.
   *(mandatory: production deploy gate — canary admission is a reviewer
   decision on the readiness report; role: required reviewer on the
   environment; resume automation: never — this is the deploy gate.)*
3. **`promote`** — MANUAL APPROVAL via the `benjii-prime-production`
   environment. Promotes to 100%. *(mandatory: same deploy gate at the
   promote step; role: required reviewer; resume automation: never.)*

Manual approval points (configure required reviewers on these GitHub Environments):
- `benjii-prime-staging` (optional gate)
- `benjii-prime-production-canary` (**required**)
- `benjii-prime-production` (**required**)

---

## 8. Validate a canary

```bash
curl -sX POST localhost:8080/api/v1/runtime/command -H 'content-type: application/json' \
  -d '{"command":"VALIDATE_CANARY","correlationId":"can-1",
       "params":{"releaseId":"<REL>","metrics":{"errorRatePct":0.1,"p99LatencyMs":180,"readyReplicasPct":100}}}'
```

Recommendation `PROMOTE` or `ROLLBACK`. Rollback triggers: error rate > 1%
sustained 5m, p99 > 500ms sustained 5m, readiness < 100% after 10m, or any
CRITICAL event on `korenet-*-errors` during rollout.

---

## 9. Rollback

Dispatch the pipeline with `action=rollback` (approval-gated). Manual command:

```bash
helm rollback benjii-prime -n default --wait --timeout 5m         # to previous
helm rollback benjii-prime <REVISION> -n default --wait           # to a revision
kubectl -n default rollout status deploy/benjii-prime --timeout=300s
```

---

## 10. Audit review

```bash
curl -s "localhost:8080/api/v1/runtime/audit?limit=100"
```

`intact:true` means the hash chain verifies (tamper-evident). Filter by
`correlationId`. Every command, decision, policy outcome, approval, break-glass
change, execution, and error is recorded.

---

## 11. Error-topic triage

Errors route to the mapped Service Bus topic (never silent):

| Category | Topic |
|---|---|
| payment | `korenet-payment-errors` |
| settlement | `korenet-settlement-errors` |
| compliance | `korenet-compliance-errors` |
| vault / auth | `korenet-vault-errors` |
| infrastructure / simulation / release | `korenet-infrastructure-errors` |

Status/lifecycle events flow to `korenet-infrastructure-status`; approvals to
`korenet-approval-{requests,decisions,status}`; command intake to
`korenet-command-intake`.

Observability:
- `GET /healthz` — liveness
- `GET /api/v1/prime/operational` — fail-closed operational gate
- `GET /api/v1/runtime/health` — runtime readiness + audit integrity
- `GET /api/v1/runtime/metrics` (JSON) and `GET /metrics` (Prometheus)
