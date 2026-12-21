# Azure Deployment Plan

Status: Validated

## Objective
Add the main `frontend` React portal to the existing Azure Container Apps deployment so the live UI changes are deployable alongside `symbolic-core` and `production-dashboard`.

## Mode
MODIFY

## Current Workspace Findings
- The current Azure app only deploys `./KoreNet.API` as `symbolic-core` and `./src/korenow` as `production-dashboard`.
- The user-facing React portal with the recent live-data and sovereign-binder changes lives under `./frontend` and already has its own `Dockerfile` and `nginx.conf`.
- The root `.dockerignore` currently excludes `frontend/`, so remote builds would omit that app unless the allowlist is expanded.
- `infra/main.bicep` hardcodes Container App resources and currently provisions only `symbolic-core` and `production-dashboard` for the azd-managed KoreNet surfaces.

## Selected Architecture
- Add the main `frontend` app as a third azd-managed Container App service.
- Keep `symbolic-core` internal-only.
- Keep the new frontend public via Container Apps ingress on port `80` behind nginx.
- Preserve the frontend's current production API target unless a later cutover to an internal/public API gateway is planned separately.

## Azure Service Alignment
- API: existing `symbolic-core` ASP.NET Container App.
- Performance/dashboard service: existing `production-dashboard` Container App.
- Frontend portal: new `frontend` Container App backed by the existing CRA/nginx image.

## Planned Changes
1. Add a new `frontend` service entry to `azure.yaml` using the existing `frontend/Dockerfile` with remote builds.
2. Expand the root `.dockerignore` allowlist so Azure remote build context includes `frontend/`.
3. Add a new public Container App resource and output in `infra/main.bicep` tagged with the new azd service name.
4. Validate the touched deployment files and the frontend production build before redeploying.
5. Redeploy the Azure app and verify the new frontend endpoint is published.

## Data Model Strategy
- No data-model changes are required for this deployment amendment.

## Validation Plan
- Run targeted diagnostics on the touched deployment files.
- Run a focused `npm run build` in `frontend` to confirm the CRA/nginx app is production-buildable.
- Run a focused infrastructure validation on `infra/main.bicep` and the updated azd config.

## Risks And Constraints
- The frontend currently defaults to `https://api.korenet.cloud` or `https://api.korenet.cloud/api`, so this deployment change does not by itself move API traffic to the internal Container App endpoint.
- The new public frontend hostname will be Azure-generated unless a custom domain is mapped later.
- Remote builds depend on the `.dockerignore` allowlist remaining accurate.

## Execution Summary
User approved proceeding with the deployment amendment to publish the main `frontend` portal.

## Section 7: Validation Proof
- Confirmed the azd service paths in `azure.yaml` resolve in this workspace: `./KoreNet.API` and `./src/korenow`.
- Created the local azd environment file at `.azure/production/.env` with:
	- `AZURE_ENV_NAME=production`
	- `AZURE_SUBSCRIPTION_ID=5ebb02ce-71f3-409b-91d3-e33bd7352b03`
	- `AZURE_LOCATION=eastus2`
	- `AZURE_RESOURCE_GROUP=korenet-eastus2`
- Updated `azure.yaml` to use `docker.remoteBuild: true` for both container app services so azd no longer depends on a local Docker daemon.
- Ran `azd provision --preview --no-prompt -e production` successfully.
- Preview result summary:
	- Subscription: `Microsoft Azure Sponsorship (5ebb02ce-71f3-409b-91d3-e33bd7352b03)`
	- Location: `East US 2`
	- Resource group: `korenet-eastus2`
	- Generated provisioning preview in 34 seconds with planned creates for Container Apps environment, container apps, Redis, ACR, Cosmos DB, Application Insights, Key Vault, Log Analytics, Service Bus, and Storage.
- Deployment amendment validation on 2026-04-27:
	- `get_errors` on `azure.yaml` returned no errors.
	- `get_errors` on `infra/main.bicep` returned only a pre-existing unused-variable warning for `koreidServiceAppName`.
	- Local `frontend` build validation now succeeds after `npm.cmd ci --no-audit --no-fund`; build artifacts were produced under `frontend/build` including `index.html`, `asset-manifest.json`, and `static/`.
	- `azd provision --preview --no-prompt -e production` succeeded and showed `Create : Container App : frontend`, confirming the new service is modeled correctly for Azure.
	- Created a separate sovereign azd environment file at `.azure/sovereign/.env` targeting `southafricanorth` and resource group `korenet-southafricanorth`.
	- `azd provision --preview --no-prompt -e sovereign` succeeded against `Microsoft Azure Sponsorship (5ebb02ce-71f3-409b-91d3-e33bd7352b03)` in `South Africa North` and planned creates for the full app stack: `frontend`, `symbolic-core`, `production-dashboard`, `fabric-first-integration`, `vale-generic-bridge`, `webhook-handler`, a new Container Apps environment, Redis, ACR, Cosmos DB, Application Insights, Key Vault, Log Analytics, Service Bus, and Storage.