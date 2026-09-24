# Runbook: Roll back the Benjii control-plane host

**Gated.** Roll back to the last-known-good image when a release is unhealthy.

## Detect

- Readiness failing / crashloop: `kubectl -n default get pods -l app=benjii-controlplane`.
- Error spike: dashboard query 2 in `deploy/observability/dashboards.kql`.

## Roll back (fastest — previous ReplicaSet)

```bash
kubectl -n default rollout undo deploy/benjii-controlplane
kubectl -n default rollout status deploy/benjii-controlplane --timeout=180s
```

## Roll back to a specific known-good tag

```bash
kubectl -n default set image deploy/benjii-controlplane \
  benjii-controlplane=korenetsacr.azurecr.io/benjii-controlplane:<GOOD_TAG>
kubectl -n default rollout status deploy/benjii-controlplane --timeout=180s
```

## Verify

```bash
kubectl -n default exec deploy/benjii-controlplane -- \
  node -e "require('http').get('http://localhost:8080/health',r=>process.exit(r.statusCode===200?0:1))"
```

## After

- Record the incident + root cause; open a fix PR.
- Do NOT re-deploy the bad tag until the fix is merged and CI is green.
