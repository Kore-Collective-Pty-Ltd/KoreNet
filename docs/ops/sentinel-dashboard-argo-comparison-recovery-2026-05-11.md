# sentinel-dashboard Argo Comparison Recovery - 2026-05-11

## Purpose

This is a read-only remediation runbook for restoring clean Argo comparison on `argocd/korenet-akskoreneet` by removing out-of-band env drift from live `korenet/sentinel-dashboard`.

This note does not execute any cluster mutation. It defines the safest known operator sequence for later live execution.

## Problem Summary

Current evidence shows:

- `argocd/korenet-akskoreneet` is in `ComparisonError`
- the immediate local trigger is duplicate env entries on live `deployment/sentinel-dashboard` in namespace `korenet`
- the current chart template for `sentinel-dashboard` does not define those extra env entries
- managed fields show Argo last applied the deployment on `2026-05-01T23:25:05Z`
- `kubectl-set`, `kubectl-rollout`, and `kubectl-patch` updated the same live deployment on `2026-05-10`
- shell history plus `_kap.json` provide a concrete out-of-band path for the added `KORENET_ADMIN_PASSWORD`
- the second `KORENET_SIGNING_KEY` from `kore-security-secrets` is still unattributed to a named local script, but it is still live drift relative to the current chart

## Intended End State

After recovery:

- live `korenet/sentinel-dashboard` env matches intended Argo/Helm state again
- `argocd/korenet-akskoreneet` is no longer blocked by duplicate env-key comparison failure
- the umbrella-backed duplicate-host slice can be reassessed from clean ownership data

## Drift To Remove

The live deployment currently contains extra env entries that should not remain if the goal is to match the current chart render:

- extra `KORENET_ADMIN_PASSWORD` from secret `korenet-secrets`
- extra duplicate `KORENET_SIGNING_KEY` from secret `kore-security-secrets`, key `ENCRYPTION_KEY`

The pre-existing `KORENET_SIGNING_KEY` sourced from `korenet-secrets` should not be deleted blindly unless the live precheck confirms it is itself outside the current intended manifest. The key point is to remove the duplicate drift that makes Argo comparison fail.

## Preconditions

Before any live mutation:

1. Capture the full current deployment YAML and managed fields.
2. Capture the current chart-rendered `sentinel-dashboard` deployment spec.
3. Confirm exactly which env entries are desired and which are drift.
4. Ensure there is an operator-approved rollback path.
   *(mandatory: recovery governance on a live mutation — role: approving
   operator; resume automation: none.)*
5. Treat this as a state-changing maintenance action under KoreNet operational controls.

## Precheck Commands

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o yaml > .tmp\sentinel-dashboard-live-before.yaml

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{"|"}{.valueFrom.secretKeyRef.name}{"|"}{.valueFrom.secretKeyRef.key}{"`n"}{end}'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'ComparisonError|duplicate entries for key|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,2

helm template korenet-umbrella .\Infrastructure\helm\korenet-umbrella --namespace korenet | Select-String 'name: sentinel-dashboard|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,4
```

## Preferred Live Fix Shape

Preferred fix principle:

- edit the live deployment back to the current intended env list
- do not add compatibility hacks to the chart for duplicate env keys that came from out-of-band mutation
- make the smallest reversible change that removes comparison failure

In practice that usually means removing only the extra env entries from the live object, then letting Argo compare again.

## Live Change Sequence

1. Freeze a point-in-time backup of the live deployment YAML.
2. Patch the live deployment to remove the out-of-band extra env entries from container `sentinel-dashboard`.
3. Wait for rollout completion — automated: `kubectl rollout status
   deployment/sentinel-dashboard -n korenet --timeout=180s`; timeout is a stop
   condition, not a retry prompt.
4. Re-run Argo application status and comparison checks.
5. If comparison is clean, move immediately into the umbrella-host reassessment flow.

## Patch Guidance

Because env arrays are order-sensitive and duplicate keys are present, operators should avoid blind positional deletion unless the exact live array ordering has been captured immediately before the patch.

Safer options, in descending order:

1. Apply a full corrected deployment spec rendered from the current intended manifest and reviewed before apply.
2. Use a carefully prepared JSON patch against the exact current array positions captured in the precheck.
3. Use `kubectl edit` only if the operator can guarantee exact removal of the drifted entries and preserve all intended envs.

Avoid:

- ad hoc additive patch files
- repeated `env/-` append operations
- guessing array indexes from stale captures

## Post-Change Verification

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' rollout status deployment/sentinel-dashboard -n korenet

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{"|"}{.valueFrom.secretKeyRef.name}{"|"}{.valueFrom.secretKeyRef.key}{"`n"}{end}'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get app korenet-akskoreneet -n argocd -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status --no-headers

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'ComparisonError|duplicate entries for key|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,2
```

Expected result:

- duplicate env-key comparison failure is gone
- `sentinel-dashboard` rollout completes successfully
- Argo comparison is usable again for ownership analysis

## Rollback Rule

If the patch removes an intended env entry or breaks rollout health:

- stop
- restore from the captured live backup or reviewed intended manifest
- re-verify deployment health before any further ownership decisions

Do not proceed into `korenetprod` retirement decisions from a partially repaired Argo state.

## Next Step After Recovery

Once Argo comparison is healthy, continue with [docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md](docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md).

For an operator-facing execution sequence, use [docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md](docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md).