# korenetprod Stale Public Ingress Retirement - 2026-05-10

## Summary

Read-only audit shows the public portal hosts below are duplicated across namespaces on the same nginx ingress IP `172.191.98.135`:

- `card-pairing.korenet.cloud`
- `cards-portal.korenet.cloud`
- `virtualcards.korenet.cloud`

For the first two hosts, the healthy authoritative workloads are in namespace `korenet`, while stale broken duplicates remain in `korenetprod`.

For `virtualcards.korenet.cloud`, the authoritative active ingress is in namespace `korenet-umbrella`, while a stale duplicate ingress remains in `korenetprod`.

No live changes were applied as part of this audit.

## Verified State

### Active authoritative objects

- Namespace `korenet`
  - `deployment/card-pairing-portal` is `2/2`
  - `deployment/cards-portal` is `2/2`
  - `service/card-pairing-portal`
  - `service/cards-portal`
  - `serviceaccount/card-pairing-portal`
  - `serviceaccount/cards-portal`
  - `ingress/card-pairing-portal` for `card-pairing.korenet.cloud`
  - `ingress/cards-portal` for `cards-portal.korenet.cloud`
  - `horizontalpodautoscaler/card-pairing-portal`
  - `horizontalpodautoscaler/cards-portal`

- Namespace `korenet-umbrella`
  - `ingress/korenet-akskoreneet-korevirtualcardmanager` for `virtualcards.korenet.cloud`

### Stale duplicate objects to retire

- Namespace `korenetprod`
  - `deployment/card-pairing-portal` (`0/2`, broken for 17d)
  - `deployment/cards-portal` (`0/2`, broken for 17d)
  - `service/card-pairing-portal`
  - `service/cards-portal`
  - `ingress/card-pairing-portal` for `card-pairing.korenet.cloud`
  - `ingress/cards-portal` for `cards-portal.korenet.cloud`
  - `ingress/korenet-korevirtualcardmanager` for `virtualcards.korenet.cloud`
  - `horizontalpodautoscaler/card-pairing-portal`
  - `horizontalpodautoscaler/cards-portal`

ReplicaSets for the two stale portal deployments fail pod creation because service accounts `card-pairing-portal` and `cards-portal` do not exist in `korenetprod`. That is evidence of stale namespace drift, not a missing current production deploy.

## Precheck Commands

Run these before any delete action:

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'card-pairing.korenet.cloud|cards-portal.korenet.cloud|virtualcards.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenet | Select-String 'card-pairing-portal|cards-portal'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'virtualcards.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'card-pairing-portal|cards-portal|korevirtualcardmanager'
```

Optional public checks:

```powershell
Invoke-WebRequest -UseBasicParsing https://card-pairing.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://cards-portal.korenet.cloud/
Invoke-WebRequest -UseBasicParsing https://virtualcards.korenet.cloud/
```

## Proposed Retirement Sequence

This sequence removes only the verified stale duplicates in `korenetprod`.

1. Freeze the two broken deployments in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' scale deployment/card-pairing-portal deployment/cards-portal -n korenetprod --replicas=0
```

2. Remove the stale duplicate ingresses in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete ingress/card-pairing-portal ingress/cards-portal ingress/korenet-korevirtualcardmanager -n korenetprod
```

3. Remove the stale broken portal workloads in `korenetprod`.

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete deployment/card-pairing-portal deployment/cards-portal -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete service/card-pairing-portal service/cards-portal -n korenetprod

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' delete hpa/card-pairing-portal hpa/cards-portal -n korenetprod
```

## Post-Change Verification

```powershell
& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get ingress -A | Select-String 'card-pairing.korenet.cloud|cards-portal.korenet.cloud|virtualcards.korenet.cloud'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenetprod | Select-String 'card-pairing-portal|cards-portal|korevirtualcardmanager'

& 'C:\Users\BryanMaiden\.kube\kubectl.exe' get deploy,svc,ingress,hpa,sa -n korenet | Select-String 'card-pairing-portal|cards-portal'
```

Expected result:

- `card-pairing.korenet.cloud` is owned only by namespace `korenet`
- `cards-portal.korenet.cloud` is owned only by namespace `korenet`
- `virtualcards.korenet.cloud` is owned only by namespace `korenet-umbrella`
- no portal duplicate objects remain in `korenetprod`

## Notes

- Do not recreate the missing `korenetprod` service accounts for these portals unless `korenetprod` is intentionally restored as the authoritative namespace for those public hosts.
- The wider `korenetprod` ingress inventory suggests additional stale public surface beyond this narrow portal slice. This note intentionally limits scope to the hosts already verified as duplicated and stale.