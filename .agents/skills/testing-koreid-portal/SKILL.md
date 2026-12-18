# Testing KoreID Transaction Portal (deals.korenet.cloud)

## Environment
- **Production URL:** https://deals.korenet.cloud
- **Health endpoint:** https://deals.korenet.cloud/healthz (returns JSON with version, status, service name)
- **Kubernetes namespace:** koreid-deals
- **Docker image:** korenetsacr.azurecr.io/korenet/koreid-deals
- **Ingress class:** nginx
- **TLS:** Wildcard cert from Azure Key Vault (korenet-kv), secret name: koreid-deals-tls

## Devin Secrets Needed
- `KORENET_SUPERADMIN_MTLS_CERT` — SuperAdmin mTLS certificate (PEM)
- `KORENET_SUPERADMIN_MTLS_KEY` — SuperAdmin mTLS private key (PEM)
- Azure CLI credentials for AKS/ACR access (configured via `az login`)

## SUPERADMIN Token
The SUPERADMIN token is set via the `KOREID_SUPERADMIN_TOKEN` environment variable in the Kubernetes deployment. Check the deployment manifest or K8s secret for the current value.

## Test Data
- Sample KoreID, UETR, and TRN values are hardcoded in the backend (`koreid-portal/koreid-backend/app/main.py`). Search for the `/api/lookup` endpoint to find valid test identifiers.
- The portal supports lookup by KoreID, UETR, or TRN — all three should resolve to the same transaction.

## Key Test Flows

### 1. Health Check
```bash
curl -sk https://deals.korenet.cloud/healthz
```
Expect: `{"status":"ok","service":"KoreID Transaction Portal","version":"X.X.X"}`

### 2. Public Transaction Lookup (UI)
1. Navigate to https://deals.korenet.cloud
2. Enter a valid KoreID in the search bar
3. Click "Look Up"
4. Verify transaction details appear (status, amount, parties, settlement info)

### 3. SUPERADMIN Login
1. Click "SUPERADMIN Login" button (top-right header)
2. Enter the SUPERADMIN token in the modal
3. Click "Authenticate"
4. Verify gold "SUPERADMIN" badge appears and admin sections become visible

### 4. Security — Empty Token Rejection
1. Open SUPERADMIN Login modal
2. Leave token field empty
3. Click Authenticate
4. Verify "Invalid SUPERADMIN token" error appears

### 5. Network Verification (API URL)
The frontend is built with `VITE_API_URL=""` (empty string) for same-origin deployment. This means all API calls should go to relative paths (`/api/lookup`, `/api/auth/login`, etc.) which resolve to `https://deals.korenet.cloud/api/...`.

To verify:
1. Open browser DevTools Network tab
2. Perform a transaction lookup
3. Confirm the request URL is `https://deals.korenet.cloud/api/lookup` (NOT `http://localhost:8000`)

**Known pitfall:** If the frontend code uses `VITE_API_URL || 'http://localhost:8000'`, empty string is treated as falsy and falls back to localhost. The fix is to use `VITE_API_URL !== undefined ? VITE_API_URL : 'http://localhost:8000'`.

## Deployment
- Docker images are pushed to `korenetsacr.azurecr.io/korenet/koreid-deals:{version}` and `:latest`
- After pushing, restart the deployment: `kubectl rollout restart deployment/koreid-deals -n koreid-deals`
- Wait for rollout: `kubectl rollout status deployment/koreid-deals -n koreid-deals --timeout=120s`
- The frontend must be rebuilt with `VITE_API_URL= npm run build` before building the Docker image
- Frontend static files are copied into the backend's `app/static/` directory before Docker build

## Browser Navigation Tip
Chrome may autocomplete the URL to `/healthz` if previously visited. Use a hash fragment like `https://deals.korenet.cloud/#portal` to avoid autocomplete interference when navigating to the portal root.
