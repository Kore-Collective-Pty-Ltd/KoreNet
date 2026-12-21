# korenetprod Post-Argo Reassessment - 2026-05-11

## Purpose

This is a read-only decision note for the blocked duplicate-host slices that depend on restoring a clean Argo comparison state first.

It does not authorize any cluster mutation. It defines what to verify after the live `korenet/sentinel-dashboard` drift is removed and the Argo CD application `argocd/korenet-akskoreneet` can compare desired vs live state again.

## Current Gate

The blocked `korenet-umbrella` duplicate-host slice cannot be retired from `korenetprod` yet because current ownership evidence is distorted by Argo comparison failure.

The immediate gate is:

- remove the out-of-band env drift from live `korenet/sentinel-dashboard`
- restore a clean Argo comparison for `argocd/korenet-akskoreneet`
- rerun ownership checks for the umbrella-backed hosts before any `korenetprod` retirement decision

Use [docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md](docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md) for the drift-recovery sequence that clears this gate.

## Reassessment Order

Run reassessment in this order once Argo compare is healthy again:

1. Re-read Argo application state for `korenet-akskoreneet`.
2. Re-inventory the six blocked `korenet-umbrella` hosts.
3. Decide whether each host is now authoritative outside `korenetprod` or still unresolved.
4. Only then revisit any retirement note for the `korenetprod` duplicates.

## Target Slice

The umbrella-backed hosts that should be rechecked first are:

- `admin-backend.korenet.cloud`
- `cardgateway.korenet.cloud`
- `correspondence.korenet.cloud`
- `security.korenet.cloud`
- `smartcontract.korenet.cloud`
- `virtualcards.korenet.cloud`

## Decision Matrix

### If Argo compare is healthy and the umbrella side now has live backends

Required evidence for a host to become a retirement candidate from `korenetprod`:

- the Argo application is no longer in `ComparisonError`
- the host still exists on the `korenet-umbrella` ingress side
- the exact backend service named by that ingress now exists in `korenet-umbrella`
- matching endpoints or endpoint slices exist for that backend
- the owning deployment or other backing workload exists and is healthy outside `korenetprod`
- the `korenetprod` copy is still stale, broken, or otherwise non-authoritative

If all of the above are true for a host, that host can move from "blocked" to "candidate for a narrow retirement note."

### If Argo compare is healthy but umbrella backends are still missing

Keep the host blocked.

That outcome means the previous retirement block was real operational ambiguity, not just an Argo visibility artifact. Do not retire the `korenetprod` duplicate in that case.

### If Argo compare remains unhealthy

Do not reassess ownership from partial data.

The umbrella slice remains blocked until compare is healthy enough to trust desired-vs-live interpretation again.

## Slices That Stay Blocked Even After Argo Recovery

These do not depend on the current `sentinel-dashboard` drift and should still be treated as blocked unless their own live state changes.

### Active-active duplicates

- `deployment-orchestrator.korenet.cloud`
- `omnifinal.korenet.cloud`

Current rule: if both `korenet` and `korenetprod` still have live ingress, service, endpoints, and healthy deployments, do not treat `korenetprod` as the stale side.

### Dual-stale defaults

- `korechain.validators.korenet.cloud`
- `s2siban.korenet.cloud`
- `lickcli.korenet.cloud`
- `sentinelcli.korenet.cloud`

Current rule: if both `default` and `korenetprod` still show equivalent stale or zero-replica state, do not retire `korenetprod` as though another namespace has already proven authority.

## Post-Recovery Checks

Use checks equivalent to the following after the Argo gate is cleared:

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get app korenet-akskoreneet -n argocd -o custom-columns=NAME:.metadata.name,DEST:.spec.destination.namespace,PATH:.spec.source.path,SYNC:.status.sync.status,HEALTH:.status.health.status --no-headers

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' describe app korenet-akskoreneet -n argocd 2>&1 | Select-String 'Sync Status:|Health Status:|Conditions:|Message:' -Context 0,2

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -n korenet-umbrella -o yaml 2>&1 | Select-String 'admin-backend.korenet.cloud|cardgateway.korenet.cloud|correspondence.korenet.cloud|security.korenet.cloud|smartcontract.korenet.cloud|virtualcards.korenet.cloud' -Context 0,8

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get svc,endpoints,endpointslice,deploy,sa -n korenet-umbrella 2>&1 | Select-String 'admin|cardcorrespondence|korecardgateway|korevirtualcardmanager|security|smartcontract|akskoreneet'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod 2>&1 | Select-String 'korenet-admin|korenet-cardcorrespondence|korenet-korecardgateway|korenet-korevirtualcardmanager|korenet-security|korenet-smartcontract'
```

## Expected Outcome

Best case after Argo recovery:

- some or all of the six umbrella-backed hosts become valid narrow retirement candidates from `korenetprod`

Conservative case after Argo recovery:

- the umbrella-backed hosts remain blocked because live backend ownership is still ambiguous or absent

Either outcome is useful. The point of this reassessment is to replace the current drift-distorted ambiguity with a clean, falsifiable ownership decision.