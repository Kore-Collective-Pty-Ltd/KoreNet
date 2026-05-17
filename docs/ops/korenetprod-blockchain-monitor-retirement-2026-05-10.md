# korenetprod Blockchain Monitor Retirement - 2026-05-10

## Summary

Read-only audit shows `blockchain-monitor.korenet.cloud` is duplicated across namespaces `korenet` and `korenetprod` on the same nginx ingress IP `172.191.98.135`.

The authoritative active workload is in namespace `korenet`. The `korenetprod` copy is a stale duplicate with a `0/0` deployment.

No live changes were applied as part of this audit.

## Verified State

### Active authoritative objects

- Namespace `korenet`
  - `deployment/blockchain-monitor` is `1/1`
  - `service/blockchain-monitor`
  - `ingress/blockchain-monitor` for `blockchain-monitor.korenet.cloud`
  - `ingress/blockchain-monitor-grpc` for `blockchain-monitor-grpc.korenet.cloud`

### Stale duplicate objects to retire

- Namespace `korenetprod`
  - `deployment/blockchain-monitor` is `0/0`
  - `service/blockchain-monitor`
  - `ingress/blockchain-monitor` for `blockchain-monitor.korenet.cloud`
  - `ingress/blockchain-monitor-grpc` for `blockchain-monitor-grpc.korenet.cloud`

## Precheck Commands

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'blockchain-monitor.korenet.cloud|blockchain-monitor-grpc.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenet | Select-String 'blockchain-monitor'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'blockchain-monitor'
```

Optional public checks:

```powershell
Invoke-WebRequest -UseBasicParsing https://blockchain-monitor.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://blockchain-monitor-grpc.korenet.cloud/
```

## Proposed Retirement Sequence

This sequence removes only the verified stale `korenetprod` duplicate.

1. Ensure the stale deployment stays frozen.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' scale deployment/blockchain-monitor -n korenetprod --replicas=0
```

2. Remove the stale duplicate ingresses in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete ingress/blockchain-monitor ingress/blockchain-monitor-grpc -n korenetprod
```

3. Remove the stale workload objects in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete deployment/blockchain-monitor -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete service/blockchain-monitor -n korenetprod
```

## Post-Change Verification

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'blockchain-monitor.korenet.cloud|blockchain-monitor-grpc.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'blockchain-monitor'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenet | Select-String 'blockchain-monitor'
```

Expected result:

- `blockchain-monitor.korenet.cloud` is owned only by namespace `korenet`
- `blockchain-monitor-grpc.korenet.cloud` is owned only by namespace `korenet`
- no blockchain-monitor duplicate objects remain in `korenetprod`

## Notes

- This note does not cover `deployment-orchestrator.korenet.cloud` or `omnifinal.korenet.cloud`; both remain ambiguous because they are active in both `korenet` and `korenetprod`.
- This note also does not cover the `korenet-umbrella` host group; that slice remains blocked pending better evidence about the authoritative backends behind those ingresses.