# Regional edge mesh ù control plane vs data plane

## Shared control plane (one per region / cluster)

| Component | Scope | Purpose |
|-----------|--------|---------|
| `config/edge-routing/regional-edge-routes.json` | Global mesh | Authoritative routing table (from/to, corridor, rail, vaultId, currency) |
| `regional-edge-routing-{sa,us}` ConfigMaps | Per region | Edge image, bank count, upstream CA secret refs |
| `regional-edge-routes-us-correspondents` ConfigMap | US correspondents | Citibank NY route slice embedded for in-cluster consumers |
| Hub edge `edge-usa-eastus` | USA | Inter-region hub (Fedwire / SWIFT transit) |
| `api.korenet.cloud` | Production | Sovereign stack, vault pairing, settlement orchestration |
| `korenet-ops-config` / umbrella-controlplane | Cluster | Ops SLA, escalation, exceptions (not per-bank) |
| `benjii-controlplane` (korenation) | Fleet | Sovereign orchestration / persona mesh (shared) |

Banks do **not** each get a separate KoreNet API control plane. They are tenants on the **shared** API + routing mesh.

## Per-bank data plane (LOCAL_EDGE gateway)

Each bank (or correspondent) that needs local termination gets:

- Its own **Deployment + Service** (`edge-{bank}-{region}`)
- Its own **nginx ConfigMap key** (`{bank-slug}.conf` in `regional-edge-nginx-sa` or `regional-edge-nginx-us`)
- Distinct headers: `X-KoreNet-Edge-Node`, `X-KoreNet-Corridor-BIC`, `X-KoreNet-Bank-Slug`
- Local port in dev (`18090` for Citibank NY)

Example: Citibank NY = `edge-citibank-ny-eastus` on port `18090`, upstream `https://api.korenet.cloud`.

## Multi-currency at one bank

One LOCAL_EDGE per **bank location** (e.g. Citibank NY), multiple **corridor vaults** (USD/ZAR/EUR/GBP) in the **shared** routes table ù not four separate control planes.

## korenet-api Helm mount (shared control-plane data in API pods)

Chart: `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api`

| Mount | ConfigMap | Env vars |
|-------|-----------|----------|
| `/config/edge-routing/regional-edge-routes.json` | `{release}-korenet-api-regional-edge-routing` (binaryData) | `RegionalEdge__RoutesPath` |
| `/config/edge-routing/regional-edge-routes-us-correspondents.json` | same | `RegionalEdge__UsCorrespondentRoutesPath` |
| `/config/vaults/citibank-ny-*.yaml` | `korenet-payroll-pairing` | `VaultPairing__CitibankNy*` |

Enable via `regionalEdgeRouting.enabled: true` in chart values (default on).

Regenerate chart files after routing edits:

```bash
python Scripts/generate_sa_edge_routing_artifacts.py
helm upgrade --install korenet-api Infrastructure/helm/KoreNet-umbrella/charts/korenet-api -n korenet -f <your-values>
```

## Apply LOCAL_EDGE gateways (AKS)

```bash
kubectl apply -f k8s-deploy/local-edge-nodes-us-correspondents.yaml -n korenet
kubectl apply -f k8s-deploy/local-edge-nodes-southafrica-banks.yaml -n korenet
```
