# Runbook: Incident triage (read-only)

Diagnose a control-plane incident without changing state. Everything here is a
read; escalate to a gated runbook only when a change is required.

## 1. Is the host up?

```bash
kubectl -n default get pods -l app=benjii-controlplane
kubectl -n default logs deploy/benjii-controlplane --tail=100
```

## 2. Reconstruct a failing flow

Take the `correlationId` from the user report or an error event, then run query
1 in `deploy/observability/dashboards.kql` (or the Workbook "End-to-end flow
trace"). The sequence should be:

```
agent.task.requested -> agent.status.checked -> agent.task.routed -> (success)
```

Missing `agent.status.checked` before a route ⇒ precheck bug (should never
happen — it is enforced). A trailing `agent.error.occurred` with
`NO_HEALTHY_AGENT` ⇒ fleet health problem (check heartbeats).

## 3. Classify the error

| errorCode | Meaning | Next |
|---|---|---|
| `JWT_MISSING` / `JWT_REJECTED` | auth failure | check token issuer/audience/expiry |
| `NO_CAPABLE_AGENT` | no agent advertises the capability | check fleet registry |
| `NO_HEALTHY_AGENT` | all candidates unhealthy | check agent heartbeats / pods |
| `FABRIC_WRITE_FAILED` | write gateway down | check fabric-proxy-mcp sidecar |
| `GOVERNANCE_VIOLATION` | authority/SoD denied | expected — not a bug |

## 4. Bindings self-report

```bash
kubectl -n default exec deploy/benjii-controlplane -- \
  node -e "require('http').get('http://localhost:8080/api/v1/controlplane/bindings',r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>console.log(d))})"
```

## Escalation

- Unhealthy release → [rollback.md](rollback.md).
- Poisoned events piling up → [dlq-replay.md](dlq-replay.md).
