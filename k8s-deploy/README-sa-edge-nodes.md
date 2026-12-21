# SA bank LOCAL_EDGE nodes (southafricanorth)

## Regenerate manifests

From repo root:

```bash
python Scripts/generate_sa_edge_routing_artifacts.py
```

This refreshes:

- `config/edge-routing/nginx-edge-*-sa.conf` (18 banks)
- `config/edge-routing/regional-edge-routes.json`
- `k8s-deploy/local-edge-nodes-southafrica-banks.yaml` (nginx `1.27-alpine`, upstream TLS via `regional-edge-upstream-ca`)

## Prerequisites (cluster)

Create the upstream CA secret once (Godaddy full chain for `api-southafricanorth.korenet.cloud`):

```bash
kubectl create secret generic regional-edge-upstream-ca \
  -n korenet \
  --from-file=godaddy-fullchain.pem=infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem \
  --dry-run=client -o yaml | kubectl apply -f -
```

## Deploy / upgrade

```bash
kubectl apply -f k8s-deploy/local-edge-nodes-southafrica-banks.yaml -n korenet
kubectl rollout status deployment -n korenet -l region=southafrica --timeout=120s
```

Verify a pod (example Standard Bank):

```bash
kubectl get pods -n korenet -l bank=standardbank
kubectl logs -n korenet deployment/edge-standardbank-southafricanorth --tail=20
curl -s http://127.0.0.1:18083/health
```

## Payroll vault config (cluster)

After changing `config/vaults/emergency-payroll-sovereign-vault-pairing.yaml`, upgrade the API chart so the payroll ConfigMap picks up `files/emergency-payroll-sovereign-vault-pairing.yaml`. The Standard Bank corridor is disabled until a replacement treasury account is re-onboarded:

```bash
helm upgrade korenet-api Infrastructure/helm/KoreNet-umbrella/charts/korenet-api -n default \
  --reuse-values \
  --set emergencyPayrollPairing.enabled=true
```
