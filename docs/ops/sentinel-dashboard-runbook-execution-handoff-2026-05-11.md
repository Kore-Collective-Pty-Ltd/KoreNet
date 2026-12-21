# sentinel-dashboard Runbook Execution Handoff - 2026-05-11

## Status

Human operator confirmation was received with the exact phrase:

```text
CONFIRM RUNBOOK EXECUTION: RB-SENTINEL-DASHBOARD-ARGO-RECOVERY-001
```

This session did **not** execute the runbook because the required `runbooks_execute` capability is not available here.

Per KoreNet operating doctrine, no substitute ad hoc state-changing `kubectl` action was used in place of the runbook executor.

## Approved Runbook ID

- `RB-SENTINEL-DASHBOARD-ARGO-RECOVERY-001`

## Authorized Maintenance Scope

Only this recovery slice is authorized by the received confirmation:

- namespace `korenet`
- `deployment/sentinel-dashboard`
- objective: remove out-of-band env drift that is blocking Argo comparison on `argocd/korenet-akskoreneet`

Not authorized by this confirmation:

- any `korenetprod` ingress or workload retirement
- any umbrella-host deletion
- any wider chart or namespace repair outside `deployment/sentinel-dashboard`

## Execution Source Documents

Primary operator runbook:

- [docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md](docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md)

Technical recovery background:

- [docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md](docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md)

Post-recovery ownership reassessment:

- [docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md](docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md)

## Required Prechecks Before Execution

The operator or runbook system should capture fresh live state immediately before mutation:

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o yaml > .tmp\sentinel-dashboard-live-before.yaml

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy sentinel-dashboard -n korenet -o jsonpath='{range .spec.template.spec.containers[0].env[*]}{.name}{"|"}{.valueFrom.secretKeyRef.name}{"|"}{.valueFrom.secretKeyRef.key}{"`n"}{end}'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'ComparisonError|duplicate entries for key|KORENET_ADMIN_PASSWORD|KORENET_SIGNING_KEY' -Context 0,2
```

## Expected Live Fix Shape

The operator should remove only the drifted env entries that are not present in the current intended manifest:
*(mandatory: production env mutation on live deployment — governed
state-change requiring the satisfied confirmation gate; role: approved
operator via `runbooks_execute`; resume automation: this handoff is
itself a gap — automation-gap: execute via the runbook executor path
when `runbooks_execute` is available in the session — blocked on
tool availability per §Session Limitation.)*

- extra `KORENET_ADMIN_PASSWORD` from secret `korenet-secrets`
- extra duplicate `KORENET_SIGNING_KEY` from secret `kore-security-secrets`, key `ENCRYPTION_KEY`

The operator should prefer a reviewed full corrected spec over blind positional env-array deletion.

## Success Criteria

The run should be considered successful only if all of the following are true:

- `deployment/sentinel-dashboard` rolls out healthy
- Argo application `korenet-akskoreneet` is no longer blocked by duplicate env-key comparison failure
- the environment is ready for the post-recovery reassessment flow

## Rollback Rule

If the live change removes an intended env entry or breaks rollout health, restore from the fresh captured backup and stop before any ownership or retirement action is attempted.

## Session Limitation

This handoff exists because the exact confirmation gate was satisfied, but the required runbook execution tool is unavailable in this session. Execution must occur in an environment that exposes the approved `runbooks_execute` path.