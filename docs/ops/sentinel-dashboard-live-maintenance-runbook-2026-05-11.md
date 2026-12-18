# sentinel-dashboard Live Maintenance Runbook - 2026-05-11

## Summary

This is a narrow live-maintenance runbook for removing out-of-band env drift from `deployment/sentinel-dashboard` in namespace `korenet` so that Argo CD application `argocd/korenet-akskoreneet` can compare desired vs live state again.

This runbook is intentionally limited to the `sentinel-dashboard` recovery slice. It does not authorize any `korenetprod` retirement action by itself.

## Change Scope

Target object:

- namespace `korenet`
- `deployment/sentinel-dashboard`

Target outcome:

- remove the extra drifted env entries that are not present in the current intended chart render
- restore usable Argo comparison for `korenet-akskoreneet`
- hand off to the post-recovery ownership reassessment flow

## Why This Change Exists

Current evidence shows:

- `argocd/korenet-akskoreneet` is in `ComparisonError`
- live `korenet/sentinel-dashboard` contains duplicate env-key drift
- managed fields show the drift was introduced after Argo applied the deployment
- at least one extra env (`KORENET_ADMIN_PASSWORD`) matches a verified out-of-band additive patch path via `_kap.json`

## Maintenance Guardrails

- Do not widen scope beyond `deployment/sentinel-dashboard`.
- Do not delete or retire any `korenetprod` object in this run.
- Do not add compensating duplicate env entries to the chart.
- Do not use additive `env/-` append patches.
- Do not guess env array indexes from stale output.
- Stop immediately if rollout health degrades after the edit.

## Approval Gate

This runbook describes a live state-changing maintenance action.

If this is executed through an approved KoreNet runbook system, require the exact confirmation phrase:

```text
CONFIRM RUNBOOK EXECUTION: RB-SENTINEL-DASHBOARD-ARGO-RECOVERY-001
```

If the environment does not support runbook execution, use normal human operator approval and preserve the same audit trail.
*(mandatory: governed approval — the confirmation gate applies to the same live
mutation regardless of medium; chat and terminal are the same channel per
AGENTS.md gating; role: approving operator; resume automation: restore the
approved `runbooks_execute` path — the human gate is the constant, the executor
is the transport.)*

## Verified Drift To Remove

The live deployment has drift entries that should be removed if the goal is to match the current intended manifest:

- extra `KORENET_ADMIN_PASSWORD` from secret `korenet-secrets`
- extra duplicate `KORENET_SIGNING_KEY` from secret `kore-security-secrets`, key `ENCRYPTION_KEY`

The retained env list must be confirmed from the current rendered manifest and a fresh live precheck immediately before mutation.

## Precheck Commands

Capture the exact live state first:

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o yaml > .tmp\sentinel-dashboard-live-before.yaml

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{"|"}{.valueFrom.secretKeyRef.name}{"|"}{.valueFrom.secretKeyRef.key}{"`n"}{end}'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'ComparisonError|duplicate entries for key|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,2

helm template korenet-umbrella .\Infrastructure\helm\korenet-umbrella --namespace korenet | Select-String 'name: sentinel-dashboard|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,4
```

Preconditions to proceed:

- the drift still matches the captured diagnosis
- the intended manifest is available for comparison
- rollback material has been saved locally

## Preferred Execution Method

Preferred order of execution methods:

1. Apply a reviewed full corrected deployment spec rendered from the current intended manifest.
2. If that is not available, use a carefully prepared JSON patch against the exact live env array positions captured immediately before change.
3. Use `kubectl edit` only if the operator can preserve all intended env entries exactly.

## Live Change Sequence

1. Save the live backup from the precheck.
2. Remove only the drifted env entries from the live deployment.
3. Wait for rollout completion — automated: `kubectl rollout status
   deployment/sentinel-dashboard -n korenet --timeout=180s` (Execution Skeleton
   step 3); a timeout is a stop condition, not a retry prompt.
4. Re-check Argo application state.
5. If Argo comparison is usable again, stop this runbook and hand off to the post-Argo reassessment note.

## Example Execution Skeleton

The exact patch body must be built from the fresh precheck output. The skeleton below shows the expected sequence, not a copy-paste patch body:

```powershell
# 1. Capture backup
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o yaml > .tmp\sentinel-dashboard-live-before.yaml

# 2. Apply reviewed correction
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' apply -f .tmp\sentinel-dashboard-corrected.yaml

# 3. Wait for rollout
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' rollout status deployment/sentinel-dashboard -n korenet --timeout=180s
```

## Post-Change Verification

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{"|"}{.valueFrom.secretKeyRef.name}{"|"}{.valueFrom.secretKeyRef.key}{"`n"}{end}'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get app korenet-akskoreneet -n argocd -o custom-columns=NAME:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status --no-headers

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'ComparisonError|duplicate entries for key|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,2
```

Expected result:

- the duplicate env-key comparison failure is gone
- `deployment/sentinel-dashboard` is healthy after rollout
- Argo comparison is usable again

## Rollback

If rollout fails or an intended env entry was removed:

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' apply -f .tmp\sentinel-dashboard-live-before.yaml

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' rollout status deployment/sentinel-dashboard -n korenet --timeout=180s
```

If rollback does not restore healthy rollout, stop and escalate before any ownership or retirement work continues.

## Handoff

After successful recovery, continue with:

- [docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md](docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md)

Technical background and read-only reasoning remain in:

- [docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md](docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md)