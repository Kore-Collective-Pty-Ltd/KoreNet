# Testing KoreNet Portals (Card Pairing & Cards Portal)

## Overview
KoreNet has two frontend portals deployed to AKS:
- **card-pairing-portal** at `cardpairing.korenet.cloud` — standalone vault creation + card pairing
- **cards-portal** at `cards.korenet.cloud` — full portal with Card Pairing, Issue Card, Virtual Cards, Management tabs

Both are React/Vite apps served by nginx with an API proxy to `api.korenet.cloud`.

## Devin Secrets Needed
- Azure credentials: Use `az login --use-device-code` (user authenticates with their Azure account)
- No separate API keys needed — portals are public self-service

## Build & Deploy Workflow
1. Portal source is in `portals/card-pairing-portal/` and `portals/cards-portal/` in the repo
2. Build directories are at `/home/ubuntu/card-pairing-portal/` and `/home/ubuntu/cards-portal/` (have node_modules)
3. Copy updated source files from repo to build directory
4. Build: `npx vite build` in each portal directory
5. Docker build: `docker build -t korenetsacr.azurecr.io/<portal-name>:<version> .`
6. Push: `docker push korenetsacr.azurecr.io/<portal-name>:<version>`
7. Deploy: `kubectl set image deployment/<portal-name> <portal-name>=korenetsacr.azurecr.io/<portal-name>:<version> -n korenet`
8. Verify: `kubectl rollout status deployment/<portal-name> -n korenet`

## Azure Authentication
- SP secrets may expire frequently — prefer device code login
- Preferred method: `az login --use-device-code` — generates a code, user authenticates at https://login.microsoft.com/device
- Device codes expire in ~15 minutes — act quickly after generating
- ACR: `az acr login --name korenetsacr`
- AKS: `az aks get-credentials --resource-group korenetprod --name akskoreneet`

## Testing the Portals

### Key Distinguishing Signal for Production Orchestrator
- **OLD code (broken)**: 4 workflow steps — "Creating vault", "Executing card pairing workflow", "Configuring funding source", "Verifying card status"
- **NEW code (fixed)**: 3 workflow steps — "Creating vault", "Executing production card pairing workflow", "Verifying card status"
- The word "production" in step 2 and having exactly 3 steps confirms the fix is deployed

### Backend Dependencies
- The portals proxy API calls through nginx to `api.korenet.cloud`
- The korenet-api backend pod may have issues:
  - Missing Microsoft Graph credentials can cause CrashLoopBackOff
  - gRPC subchannel errors ("Name or service not known") indicate downstream service DNS issues
  - These are infrastructure issues, not portal code issues
- Vault creation calls `POST /api/Vault/create-institutional`
- Production orchestrator calls `POST /api/v1/paired-card/production/execute`

### Common Issues
- **CORS**: Portals use nginx server-side proxy (`/api/` to `api.korenet.cloud`) to avoid CORS issues
- **nginx health endpoint**: Must use `default_type application/json;` before `return`, not `add_header` after `return`
- **Image pull**: AKS needs `imagePullSecrets` — check deployment manifests for correct secret name

## Cluster Details
- AKS cluster: `akskoreneet` in `korenetprod` resource group (East US)
- Namespace: `korenet`
- ACR: `korenetsacr.azurecr.io`
- TLS: `wildcardcloudcert` (*.korenet.cloud) from Azure Key Vault
