# korenetprod Duplicate Public Host Audit - 2026-05-10

## Scope

This is a read-only ingress ownership audit for public hosts that are claimed by more than one namespace and where `korenetprod` is one of the claimants.

The intent is to identify stale `korenetprod` public exposure that should likely be retired rather than repaired.

## Headline Result

`korenetprod` currently claims 59 public hosts that are also claimed by other namespaces.

Grouped by the other owning namespaces:

| Other namespaces | Host count |
|---|---:|
| `default,korenet-umbrella` | 20 |
| `default,korenet` | 17 |
| `default` | 11 |
| `korenet-umbrella` | 6 |
| `korenet` | 5 |

This is a strong namespace-drift signal. The already-verified portal slice is only one part of a broader stale public surface in `korenetprod`.

## Verified Low-Risk First Slice

These hosts already have a narrower validated cleanup note at [docs/ops/korenetprod-stale-public-ingress-retirement-2026-05-10.md](docs/ops/korenetprod-stale-public-ingress-retirement-2026-05-10.md):

- `card-pairing.korenet.cloud`
- `cards-portal.korenet.cloud`

For those hosts, active ownership was confirmed outside `korenetprod` and stale `korenetprod` duplicates were explicitly enumerated.

## Full Duplicate Host Map

Each row below shows a public host and every namespace/name pair currently claiming it.

| Host | Owners |
|---|---|
| `acquisition-bond.korenet.cloud` | `default/acquisition-bond`; `korenetprod/acquisition-bond` |
| `acquisition-bond-grpc.korenet.cloud` | `default/acquisition-bond-grpc`; `korenetprod/acquisition-bond-grpc` |
| `activation.korenet.cloud` | `default/activation`; `korenetprod/korenet-activation`; `korenet-umbrella/korenet-akskoreneet-activation` |
| `admin-backend.korenet.cloud` | `korenetprod/korenet-admin`; `korenet-umbrella/korenet-akskoreneet-admin` |
| `atomicswap.korenet.cloud` | `default/atomicswap`; `korenetprod/korenet-atomicswap`; `korenet-umbrella/korenet-akskoreneet-atomicswap` |
| `bitcoin-node.korenet.cloud` | `default/bitcoin-node`; `korenetprod/korenet-bitcoin-node`; `korenet-umbrella/korenet-akskoreneet-bitcoin-node` |
| `blockchain-monitor.korenet.cloud` | `korenet/blockchain-monitor`; `korenetprod/blockchain-monitor` |
| `blockchain-monitor-grpc.korenet.cloud` | `default/korenet-blockchain-monitor-grpc`; `korenet/blockchain-monitor-grpc`; `korenetprod/blockchain-monitor-grpc` |
| `btc.korenet.cloud` | `default/bitcoin-service`; `korenetprod/korenet-bitcoin-service`; `korenet-umbrella/korenet-akskoreneet-bitcoin-service` |
| `cardgateway.korenet.cloud` | `korenetprod/korenet-korecardgateway`; `korenet-umbrella/korenet-akskoreneet-korecardgateway` |
| `card-pairing.korenet.cloud` | `korenet/card-pairing-portal`; `korenetprod/card-pairing-portal` |
| `cardportal.korenet.cloud` | `default/cardportal`; `korenetprod/cardportal` |
| `cards-portal.korenet.cloud` | `korenet/cards-portal`; `korenetprod/cards-portal` |
| `compliance.korenet.cloud` | `default/compliance`; `korenetprod/korenet-compliance`; `korenet-umbrella/korenet-akskoreneet-compliance` |
| `correspondence.korenet.cloud` | `korenetprod/korenet-cardcorrespondence`; `korenet-umbrella/korenet-akskoreneet-cardcorrespondence` |
| `cryptohostservice.module.korenet.cloud` | `default/cryptohostservice-module`; `korenetprod/cryptohostservice-module` |
| `deployment-orchestrator.korenet.cloud` | `korenet/korenet-akskoreneet-deployment-orchestrator`; `korenetprod/deployment-orchestrator` |
| `exchangeliquidity.korenet.cloud` | `default/exchangeliquidity`; `korenetprod/korenet-exchangeliquidity`; `korenet-umbrella/korenet-akskoreneet-exchangeliquidity` |
| `explorer.korenet.cloud` | `default/korenet-explorer`; `korenet/korenet-akskoreneet-korechain-blockscout`; `korenet/korenet-cloud-explorer`; `korenetprod/korenet-korechain-blockscout` |
| `financialdataproviders.korenet.cloud` | `default/korenet-financialdataproviders`; `korenet/financialdataproviders`; `korenet/korenet-akskoreneet-financialdataproviders`; `korenetprod/korenet-financialdataproviders` |
| `flashloan.korenet.cloud` | `default/flashloan`; `korenetprod/korenet-flashloan`; `korenet-umbrella/korenet-akskoreneet-flashloan` |
| `flashmint.korenet.cloud` | `default/flashmint`; `korenetprod/korenet-flashmint` |
| `genesisblock07.korenet.cloud` | `default/genesisblock07`; `korenetprod/korenet-genesisblock07`; `korenet-umbrella/korenet-akskoreneet-genesisblock07` |
| `ifich.korenet.cloud` | `default/korenet-ifich`; `korenet/ifich`; `korenet/korenet-akskoreneet-ifich`; `korenetprod/korenet-ifich` |
| `isdo.korenet.cloud` | `default/isdo`; `korenetprod/korenet-isdo`; `korenet-umbrella/korenet-akskoreneet-isdo` |
| `kesf.korenet.cloud` | `default/korenet-kesf`; `korenet/kesf`; `korenet/korenet-akskoreneet-kesf`; `korenetprod/korenet-kesf` |
| `keymanager.korenet.cloud` | `default/keymanager`; `korenetprod/korenet-keymanager`; `korenet-umbrella/korenet-akskoreneet-keymanager` |
| `korechain.validators.korenet.cloud` | `default/korechain-validators`; `korenetprod/korechain-validators` |
| `korechain-rpc.kore.korenet.cloud` | `default/korenet-korechain-rpc-kore`; `korenet/korechain-besu`; `korenetprod/korechain-besu` |
| `korehq-backend.korenet.cloud` | `default/korehq`; `korenetprod/korenet-korehq`; `korenet-umbrella/korenet-akskoreneet-korehq` |
| `korenet.data.korenet.cloud` | `default/korenet-data`; `korenetprod/korenet-data` |
| `korenet.korenet.cloud` | `default/korenet`; `korenetprod/korenet` |
| `korenext.korenet.cloud` | `default/korenet-korenext`; `korenet/korenet-akskoreneet-korenext`; `korenet/korenext`; `korenetprod/korenet-korenext` |
| `korenow.korenet.cloud` | `default/korenow`; `korenetprod/korenet-korenow`; `korenet-umbrella/korenet-akskoreneet-korenow` |
| `korepaymentmirror.korenet.cloud` | `default/korenet-korepaymentmirror`; `korenet/korenet-akskoreneet-korepaymentmirror`; `korenet/korepaymentmirror`; `korenetprod/korenet-korepaymentmirror` |
| `koretradex.korenet.cloud` | `default/korenet-koretradex`; `korenet/korenet-akskoreneet-koretradex`; `korenet/koretradex`; `korenetprod/korenet-koretradex` |
| `koretreasury.korenet.cloud` | `default/treasury`; `korenetprod/korenet-treasury`; `korenet-umbrella/korenet-akskoreneet-treasury` |
| `koretreasury-grpc.korenet.cloud` | `default/treasury-grpc`; `korenetprod/korenet-treasury-grpc`; `korenet-umbrella/korenet-akskoreneet-treasury-grpc` |
| `ledger.korenet.cloud` | `default/koreledger`; `korenetprod/korenet-koreledger`; `korenet-umbrella/korenet-akskoreneet-koreledger` |
| `lickcli.korenet.cloud` | `default/lickcli`; `korenetprod/lickcli` |
| `m1tokendeployment.korenet.cloud` | `default/m1tokendeployment`; `korenetprod/korenet-m1tokendeployment`; `korenet-umbrella/korenet-akskoreneet-m1tokendeployment` |
| `messagingrail-adapters.korenet.cloud` | `default/korenet-messagingrail-adapters`; `korenet/korenet-akskoreneet-messagingrail-adapters`; `korenet/messagingrail-adapters`; `korenetprod/korenet-messagingrail-adapters` |
| `moneysupply.korenet.cloud` | `default/moneysupply`; `korenetprod/korenet-moneysupply`; `korenet-umbrella/korenet-akskoreneet-moneysupply` |
| `omnifinal.korenet.cloud` | `korenet/korenet-akskoreneet-omnifinal-mx`; `korenetprod/korenet-omnifinal-mx` |
| `paylocksx.korenet.cloud` | `default/korenet-paylocksx`; `korenet/korenet-akskoreneet-paylocksx`; `korenet/paylocksx`; `korenetprod/korenet-paylocksx` |
| `paymentdiagnostics.korenet.cloud` | `default/korenet-paymentdiagnostics`; `korenet/korenet-akskoreneet-paymentdiagnostics`; `korenet/paymentdiagnostics`; `korenetprod/korenet-paymentdiagnostics` |
| `posting.korenet.cloud` | `default/posting`; `korenetprod/korenet-posting`; `korenet-umbrella/korenet-akskoreneet-posting` |
| `quantumhandshake.korenet.cloud` | `default/korenet-quantumhandshake`; `korenet/korenet-akskoreneet-quantumhandshake`; `korenet/quantumhandshake`; `korenetprod/korenet-quantumhandshake` |
| `rpc.korenet.cloud` | `default/korenet-rpc`; `korenet/korechain-besu`; `korenetprod/korechain-besu` |
| `s2siban.korenet.cloud` | `default/kores2siban`; `korenetprod/korenet-kores2siban` |
| `satellitemesh.korenet.cloud` | `default/korenet-satellitemesh`; `korenet/korenet-akskoreneet-satellitemesh`; `korenet/satellitemesh`; `korenetprod/korenet-satellitemesh` |
| `security.korenet.cloud` | `korenetprod/korenet-security`; `korenet-umbrella/korenet-akskoreneet-security` |
| `sentinelcli.korenet.cloud` | `default/sentinelcli`; `korenetprod/sentinelcli` |
| `smartcontract.korenet.cloud` | `korenetprod/korenet-smartcontract`; `korenet-umbrella/korenet-akskoreneet-smartcontract` |
| `togglemanagement.korenet.cloud` | `default/korenet-togglemanagement`; `korenet/korenet-akskoreneet-togglemanagement`; `korenet/togglemanagement`; `korenetprod/korenet-togglemanagement` |
| `treasury.korenet.cloud` | `default/treasury`; `default/treasury-dashboard`; `korenetprod/korenet-treasury`; `korenet-umbrella/korenet-akskoreneet-treasury` |
| `treasury-grpc.korenet.cloud` | `default/treasury-grpc`; `korenetprod/korenet-treasury-grpc`; `korenet-umbrella/korenet-akskoreneet-treasury-grpc` |
| `virtualcards.korenet.cloud` | `korenetprod/korenet-korevirtualcardmanager`; `korenet-umbrella/korenet-akskoreneet-korevirtualcardmanager` |
| `ws.rpc.korenet.cloud` | `default/korenet-ws-rpc-dot`; `korenet/korechain-besu`; `korenetprod/korechain-besu` |

## Recommended Cleanup Strategy

### Phase 1

Execute the already-validated narrow retirement slice first:

- `card-pairing.korenet.cloud`
- `cards-portal.korenet.cloud`

### Phase 1A

After the portal slice, the next verified narrow candidate is:

- `blockchain-monitor.korenet.cloud`

That host has an active `korenet` owner and a `0/0` stale duplicate in `korenetprod`.

### Phase 1B

The next verified multi-host batch is the default-owned stale duplicate set:

- `acquisition-bond.korenet.cloud`
- `acquisition-bond-grpc.korenet.cloud`
- `cardportal.korenet.cloud`
- `cryptohostservice.module.korenet.cloud`
- `flashmint.korenet.cloud`
- `korenet.korenet.cloud`
- `korenet.data.korenet.cloud`

For these hosts, namespace `default` has active authoritative workloads and `korenetprod` carries only stale `0/0` duplicates plus leftover services and ingresses.

### Phase 2

Audit and retire `korenetprod` duplicates in host groups where another namespace pattern is strongly consistent:

- `default,korenet-umbrella` group: 20 hosts
- `default,korenet` group: 17 hosts
- `default` group: 11 hosts
- `korenet-umbrella` group: 6 hosts
- `korenet` group: 5 hosts

Within each batch, use the same method as the portal cleanup note:

1. confirm authoritative owner outside `korenetprod`
2. confirm the `korenetprod` objects are stale or unhealthy
3. delete the `korenetprod` ingress first
4. delete the matching stale workload objects in `korenetprod`
5. re-check public host ownership across namespaces

## Blocked Candidate Batches

The following candidates were checked and are not ready for retirement based on current evidence:

- `korenet-umbrella` host group
	- `admin-backend.korenet.cloud`
	- `cardgateway.korenet.cloud`
	- `correspondence.korenet.cloud`
	- `security.korenet.cloud`
	- `smartcontract.korenet.cloud`
	- `virtualcards.korenet.cloud`
	- Result: the `korenet-umbrella` ingresses exist, but the exact backend services named in those ingress specs do not exist in `korenet-umbrella`, and the matching endpoints are also absent. A follow-up check in `default` found similarly named but different hosts, `cardcorrespondence.korenet.cloud` and `korecardgateway.korenet.cloud`; those do not prove ownership for `correspondence.korenet.cloud` or `cardgateway.korenet.cloud`. Repo/chart evidence also points to a mixed partial-release state: sampled umbrella subcharts such as `admin`, `cardcorrespondence`, and `korevirtualcardmanager` only define ingress-side templates, while `security` and `smartcontract` do define workload templates in source. Rendered umbrella manifests expect backend objects such as `korenet-umbrella-security`, `korenet-umbrella-smartcontract`, and related service accounts, but no matching live deployments, services, endpoints, or service accounts were found under either the rendered `korenet-umbrella-*` names or the live ingress `korenet-akskoreneet-*` names. Argo ownership tracing strengthens the drift diagnosis: these umbrella ingresses carry `argocd.argoproj.io/tracking-id: korenet-akskoreneet:...`, but the visible Argo CD application `argocd/korenet-akskoreneet` targets destination namespace `korenet`, not `korenet-umbrella`, with source path `Infrastructure/helm/korenet-umbrella`, sync status `Unknown`, and health `Missing`. A focused inventory check against that app showed large numbers of `korenet` ingress resources but did not surface the blocked `korenet-umbrella` ingresses in the sampled Argo resource list. The app is also currently in `ComparisonError`, and the immediate local cause appears to be live drift in `deployment/sentinel-dashboard` in namespace `korenet`: the live object contains duplicate `KORENET_SIGNING_KEY` env entries even though the current umbrella chart template does not define that variable there. One of the extra secret-driven env patterns matches a separate legacy manifest source at `Infrastructure/k8s/korenet-infrastructure-fastapi.yaml`, which injects `KORENET_ADMIN_PASSWORD` and `KORENET_SIGNING_KEY` from `superadmin-credentials` and `kore-security-secrets`, respectively, but that manifest targets `deployment/korenet-infrastructure-fastapi`, not `sentinel-dashboard`. Local PowerShell history now provides a concrete out-of-band mutation path for at least part of that drift: repeated commands patched deployments in namespace `korenet` with `--patch-file "_kap.json"`, and the checked-in `_kap.json` appends `KORENET_ADMIN_PASSWORD` from secret `korenet-secrets`. Those history entries were bulk-oriented (`foreach ($name in $missing) { kubectl patch deployment $name -n korenet --type=json --patch-file "_kap.json" }`) and also included direct tests against `deployment/acquisition-bond`, so there is verified operator history of additive env patching outside Argo/Helm on the same cluster and namespace. Live managed fields make the out-of-band mutation path explicit: `argocd-controller` last applied `sentinel-dashboard` on `2026-05-01T23:25:05Z`, then `kubectl-set`, `kubectl-rollout`, and `kubectl-patch` updated the same deployment on `2026-05-10`. That makes the likely remediation path “remove the live drift from `korenet/sentinel-dashboard` so it matches intended Argo/Helm state,” not “teach the current chart to preserve duplicate env keys.” The remaining attribution gap is narrower: no matching workspace artifact or shell-history entry was found for the second `KORENET_SIGNING_KEY` injection from `kore-security-secrets`, so that extra entry remains attributable only to an out-of-band manual/live patch pattern, not yet to a named script file. No Helm release secrets were found in `korenet-umbrella`. `korenetprod` still has duplicate ingresses for the same umbrella hosts, but its related deployments and endpoints are also stale (`0/0` or `<none>` where checked), so this slice remains blocked as broken or unresolved on both sides rather than safe to retire.

- `korenet` host group candidates with active duplicates on both sides
	- `deployment-orchestrator.korenet.cloud`
	- `omnifinal.korenet.cloud`
	- Result: both `korenet` and `korenetprod` currently have live ingresses, services, populated endpoints, and `1/1` deployments for these hosts. `deployment-orchestrator.korenet.cloud` is active in both namespaces, and `omnifinal.korenet.cloud` is active in both namespaces as well, so these remain true active-active duplicates rather than stale `korenetprod` copies.

- `default` host group candidates not safe yet
	- `korechain.validators.korenet.cloud`
	- `s2siban.korenet.cloud`
	- `lickcli.korenet.cloud`
	- `sentinelcli.korenet.cloud`
	- Result: both `default` and `korenetprod` have matching ingress and service objects for these hosts, but the backing deployments are `replicas: 0` on both sides, so `korenetprod` cannot be retired as the stale side on current evidence alone.


## Important Caveat

This document proves duplicate public host ownership. It does not, by itself, prove that every non-`korenetprod` claimant is healthy for every host listed above.

That is why the portal slice is the safest first execution set: those active owners were checked directly.

## Safe Next Action

Use [docs/ops/korenetprod-stale-public-ingress-retirement-2026-05-10.md](docs/ops/korenetprod-stale-public-ingress-retirement-2026-05-10.md) as the first live maintenance slice, then continue batch-by-batch using this broader host map.

For the currently blocked umbrella-backed slice, use [docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md](docs/ops/korenetprod-post-argo-reassessment-2026-05-11.md) after the `sentinel-dashboard` drift is removed and Argo comparison is healthy again.

For the drift-recovery sequence itself, use [docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md](docs/ops/sentinel-dashboard-argo-comparison-recovery-2026-05-11.md).

For a live operator execution note scoped only to `deployment/sentinel-dashboard`, use [docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md](docs/ops/sentinel-dashboard-live-maintenance-runbook-2026-05-11.md).