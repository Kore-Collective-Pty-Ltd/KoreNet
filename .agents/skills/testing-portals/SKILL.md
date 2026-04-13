# Testing KoreNet Portals

## Portals
- **Card Pairing Portal**: https://cardpairing.korenet.cloud (standalone vault creation + card pairing)
- **Cards Portal**: https://cards.korenet.cloud (4 tabs: Card Pairing, Issue Card, Virtual Cards, Management)

## Build & Deploy

### Cards Portal
```bash
# Build
cd portals/cards-portal && npm install && npm run build

# Docker image
docker build -t korenetsacr.azurecr.io/cards-portal:<version> .
docker push korenetsacr.azurecr.io/cards-portal:<version>

# Deploy to AKS
kubectl apply -f k8s/cards-portal/
```

### Card Pairing Portal
```bash
cd portals/card-pairing-portal && npm install && npm run build
docker build -t korenetsacr.azurecr.io/card-pairing-portal:<version> .
docker push korenetsacr.azurecr.io/card-pairing-portal:<version>
kubectl apply -f k8s/card-pairing-portal/
```

## Azure Authentication
- Use `az login --use-device-code` (SP secrets may expire)
- ACR: `az acr login --name korenetsacr`
- AKS: `az aks get-credentials --resource-group korenetprod --name akskoreneet`

## DNS & Ingress
- DNS zone `korenet.cloud` in `korenetprod` resource group (may be locked)
- Wildcard `*.korenet.cloud` points to `4.157.37.241` (old static IP)
- Working ingress controller: `ingress-nginx` namespace, external IP `172.191.98.135`
- There is also a newer controller in `korenet` namespace on `52.226.139.55` — not all DNS records point here
- **Important**: Ingress manifests should use BOTH `kubernetes.io/ingress.class: "nginx"` annotation AND `spec.ingressClassName: nginx` for dual controller compatibility
- If DNS round-robins to a dead IP, add `/etc/hosts` entry: `172.191.98.135 cards.korenet.cloud cardpairing.korenet.cloud`

## TLS
- Use `wildcardcloudcert` secret (from Azure Key Vault) for all `*.korenet.cloud` ingresses
- Covers `*.korenet.cloud`, `*.korenet.com`, `*.korenet.vip`

## Testing Approach
1. Verify portal loads (HTTP 200 with correct HTML)
2. Test form validation (empty fields should be blocked by HTML5 required or custom validation)
3. Test card pairing workflow: fill name + last 4 digits + submit → 4 workflow steps should execute
4. Test tab navigation on cards portal (all 4 tabs should render distinct forms)
5. Regression test cardpairing.korenet.cloud still works

## API Proxy
Both portals use nginx reverse proxy for `/api/` → `https://api.korenet.cloud`. The proxy config is in `nginx.conf` in each portal directory. If API calls fail with "Failed to fetch", check:
- nginx proxy_pass configuration (avoid URI doubling)
- api.korenet.cloud ingress and pod health
- CORS headers (should not be needed with server-side proxy)

## Devin Secrets Needed
- Azure credentials: Use `az login --use-device-code` with `bryan@korenet.cloud`
- ACR access: Provided via Azure login
- AKS kubeconfig: Provided via `az aks get-credentials`
