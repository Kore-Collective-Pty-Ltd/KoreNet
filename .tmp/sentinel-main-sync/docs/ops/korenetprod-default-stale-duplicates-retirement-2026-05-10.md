# korenetprod Default-Owned Stale Duplicates Retirement - 2026-05-10

## Summary

Read-only audit shows the hosts below are duplicated across namespaces `default` and `korenetprod` on the same nginx ingress IP `172.191.98.135`:

- `acquisition-bond.korenet.cloud`
- `acquisition-bond-grpc.korenet.cloud`
- `cardportal.korenet.cloud`
- `cryptohostservice.module.korenet.cloud`
- `flashmint.korenet.cloud`
- `korenet.korenet.cloud`
- `korenet.data.korenet.cloud`

For all seven hosts, namespace `default` has active authoritative workloads, while `korenetprod` only carries stale `0/0` duplicates plus leftover services and ingresses.

No live changes were applied as part of this audit.

## Verified State

### Active authoritative objects

- Namespace `default`
  - `deployment/acquisition-bond` is `1/1`
  - `service/acquisition-bond`
  - `ingress/acquisition-bond` for `acquisition-bond.korenet.cloud`
  - `ingress/acquisition-bond-grpc` for `acquisition-bond-grpc.korenet.cloud`
  - `deployment/cardportal` is `1/1`
  - `service/cardportal`
  - `ingress/cardportal` for `cardportal.korenet.cloud`
  - `deployment/cryptohostservice-module` is `1/1`
  - `service/cryptohostservice-module`
  - `ingress/cryptohostservice-module` for `cryptohostservice.module.korenet.cloud`
  - `deployment/flashmint` is `1/1`
  - `service/flashmint`
  - `ingress/flashmint` for `flashmint.korenet.cloud`
  - `deployment/korenet` is `1/1`
  - `service/korenet`
  - `ingress/korenet` for `korenet.korenet.cloud`
  - `deployment/korenet-data` is `1/1`
  - `service/korenet-data`
  - `ingress/korenet-data` for `korenet.data.korenet.cloud`

### Stale duplicate objects to retire

- Namespace `korenetprod`
  - `deployment/acquisition-bond` is `0/0`
  - `service/acquisition-bond`
  - `ingress/acquisition-bond` for `acquisition-bond.korenet.cloud`
  - `ingress/acquisition-bond-grpc` for `acquisition-bond-grpc.korenet.cloud`
  - `horizontalpodautoscaler/acquisition-bond`
  - `serviceaccount/acquisition-bond-sa`
  - `deployment/cardportal` is `0/0`
  - `service/cardportal`
  - `ingress/cardportal` for `cardportal.korenet.cloud`
  - `horizontalpodautoscaler/cardportal`
  - `serviceaccount/cardportal-sa`
  - `deployment/cryptohostservice-module` is `0/0`
  - `service/cryptohostservice-module`
  - `ingress/cryptohostservice-module` for `cryptohostservice.module.korenet.cloud`
  - `ingress/korenet-flashmint` for `flashmint.korenet.cloud`
  - `deployment/korenet` is `0/0`
  - `service/korenet`
  - `ingress/korenet` for `korenet.korenet.cloud`
  - `deployment/korenet-data` is `0/0`
  - `service/korenet-data`
  - `ingress/korenet-data` for `korenet.data.korenet.cloud`

## Precheck Commands

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'acquisition-bond.korenet.cloud|acquisition-bond-grpc.korenet.cloud|cardportal.korenet.cloud|cryptohostservice.module.korenet.cloud|flashmint.korenet.cloud|korenet.korenet.cloud|korenet.data.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n default | Select-String 'acquisition-bond|cardportal|cryptohostservice-module|flashmint|^korenet$|korenet-data'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'acquisition-bond|cardportal|cryptohostservice-module|flashmint|^korenet$|korenet-data'
```

Optional public checks:

```powershell
Invoke-WebRequest -UseBasicParsing https://acquisition-bond.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://acquisition-bond-grpc.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://cardportal.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://cryptohostservice.module.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://flashmint.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://korenet.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://korenet.data.korenet.cloud/
```

## Proposed Retirement Sequence

This sequence removes only the verified stale `korenetprod` duplicates.

1. Ensure the stale deployments remain frozen.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' scale deployment/acquisition-bond deployment/cardportal deployment/cryptohostservice-module deployment/korenet deployment/korenet-data -n korenetprod --replicas=0
```

2. Remove the stale duplicate ingresses in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete ingress/acquisition-bond ingress/acquisition-bond-grpc ingress/cardportal ingress/cryptohostservice-module ingress/korenet-flashmint ingress/korenet ingress/korenet-data -n korenetprod
```

3. Remove the stale workload objects in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete deployment/acquisition-bond deployment/cardportal deployment/cryptohostservice-module deployment/korenet deployment/korenet-data -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete service/acquisition-bond service/cardportal service/cryptohostservice-module service/korenet service/korenet-data -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete hpa/acquisition-bond hpa/cardportal -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete serviceaccount/acquisition-bond-sa serviceaccount/cardportal-sa -n korenetprod
```

## Post-Change Verification

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'acquisition-bond.korenet.cloud|acquisition-bond-grpc.korenet.cloud|cardportal.korenet.cloud|cryptohostservice.module.korenet.cloud|flashmint.korenet.cloud|korenet.korenet.cloud|korenet.data.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'acquisition-bond|cardportal|cryptohostservice-module|flashmint|^korenet$|korenet-data'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n default | Select-String 'acquisition-bond|cardportal|cryptohostservice-module|flashmint|^korenet$|korenet-data'
```

Expected result:

- the seven listed hosts are owned only by namespace `default`
- no duplicate stale objects for this batch remain in `korenetprod`

## Notes

- This note intentionally excludes `korechain.validators.korenet.cloud`, `s2siban.korenet.cloud`, `lickcli.korenet.cloud`, and `sentinelcli.korenet.cloud`.
- For those four excluded hosts, both `default` and `korenetprod` currently have matching ingress and service objects, but the backing deployments are `replicas: 0` on both sides, so `korenetprod` is not proven to be the stale side.
- `korenet.korenet.cloud` is now included because the audit isolated a live `default/korenet` ingress, service, and `1/1` deployment, with a matching stale `korenetprod/korenet` ingress, service, and `replicas: 0` deployment.