# KoreNet AutoHeal Remediation Controller

A least-invasive, **DRY-RUN-default** Kubernetes controller that watches
Deployments fleet-wide and restarts unhealthy ones the same way
`kubectl rollout restart` does — by patching the pod-template annotation
`kubectl.kubernetes.io/restartedAt`.

That annotation patch is the **only** mutation this controller ever performs.
It never deletes pods, never scales, and never touches any other field.

## Safety model

- **DRY_RUN defaults to `"true"`.** In dry-run the controller logs
  `WOULD restart <ns>/<name> ...`, increments a dry-run metric, and emits an
  alert/event — but mutates nothing. Live remediation only happens when
  `DRY_RUN=false`.
- **Deny beats allow.** A deployment is only in scope if its (lowercased) name
  starts with an allow prefix AND neither its name nor namespace contains any
  deny substring. Financial / stateful workloads are denied by default.
- **Never self-targets.** The `autoheal-controller` deployment and the
  `korenet-autoheal` namespace are always excluded.
- **Cooldown + daily budget.** At most one restart per deployment per
  `COOLDOWN_SECONDS`, and at most `MAX_RESTARTS_PER_DAY` restarts per rolling
  24 hours. On budget exhaustion the controller **fails closed** — it stops
  restarting and raises a `restart-budget-exhausted` alert/event.
- **Fail-closed everywhere.** Every decision/action path is wrapped so a single
  failure logs at severity `HIGH` and the loop continues without mutating.
- **No financial logic.**

## Unhealthy detection

A deployment is considered unhealthy when `spec.replicas > 0` and
`status.readyReplicas < spec.replicas`. It must be observed unhealthy on
`UNHEALTHY_CONSECUTIVE_CHECKS` consecutive loops before remediation is
considered. The per-deployment counter resets as soon as it becomes healthy.

## Configuration (environment variables)

| Variable | Default | Description |
|---|---|---|
| `DRY_RUN` | `true` | When `true`, never patch — only log/alert/event. |
| `INTERVAL_SECONDS` | `60` | Loop interval. |
| `NAMESPACES` | `default` | Comma-separated namespaces to watch. |
| `ALLOW_PREFIXES` | `omega20-,omega30-,omega40-,mcp-` | Name prefixes allowed. |
| `DENY_SUBSTRINGS` | `payment,settlement,ledger,vault,bitcoin,besu,postgres,redis,swift,rtgs,nostro,clearing,treasury,custody,korenet-api,pnr,gbcc,lick,ull` | Denied substrings (name or namespace). |
| `UNHEALTHY_CONSECUTIVE_CHECKS` | `3` | Consecutive unhealthy loops before acting. |
| `COOLDOWN_SECONDS` | `1800` | Minimum seconds between restarts of one deployment. |
| `MAX_RESTARTS_PER_DAY` | `3` | Rolling-24h restart budget per deployment. |
| `METRICS_PORT` | `9090` | Prometheus metrics port. |
| `HEALTH_PORT` | `8088` | `/healthz` + `/readyz` port. |
| `TEAMS_WEBHOOK_URL` | _(unset)_ | Optional Teams incoming-webhook URL. |
| `SERVICE_BUS_FQDN` | _(unset)_ | Optional Service Bus namespace FQDN for EventBus publish. |

## Observability

- **Structured JSON logs** to stdout with `correlationId` (uuid4 per
  remediation decision), `severity`, `timestamp` (ISO8601 UTC), `source`.
- **Prometheus metrics** on `METRICS_PORT`:
  - `autoheal_restarts_total`
  - `autoheal_dryrun_would_restart_total`
  - `autoheal_budget_exhausted_total`
  - `autoheal_unhealthy_deployments` (gauge)
- **Health**: `GET /healthz` (always 200 once serving) and `GET /readyz`
  (200 once the in-cluster Kubernetes client is initialised, else 503).
- **EventBus**: best-effort publish to the `korenet-infrastructure-errors`
  topic with envelope `{correlationId, severity, source, timestamp,
  eventType:"autoheal.remediation", namespace, deployment, action, reason}`.
  `action` is one of `dryrun_would_restart`, `restarted`, `budget_exhausted`.

## RBAC prerequisite

This controller relies on **pre-existing** cluster RBAC (not defined in the
manifest):

- `ClusterRole` `korenet-autoheal-role`
- `ClusterRoleBinding` `korenet-autoheal-binding` → `ServiceAccount`
  `korenet-autoheal-sa` (namespace `korenet-autoheal`).

The ClusterRole grants: `apps/deployments,replicasets` (get, list, watch,
patch, update); `core/pods,services,endpoints` (get, list, watch);
`pods/log` (get, list).

## Local development

```bash
python -m pip install -r requirements.txt
python -m py_compile controller.py
python -m pytest tests -q
```

The controller logic is refactored into importable, unit-testable functions and
the `RemediationController` class, which accepts injected Kubernetes API objects
and a clock — so the tests run without a real cluster.

## Deployment

The controller is intended to be deployed via `ops/k8s/autoheal-controller.yaml`
(Namespace, ServiceAccount, Deployment, Service). Image build and deployment are
handled by the standard KoreNet CI/CD pipeline — not by this controller.
