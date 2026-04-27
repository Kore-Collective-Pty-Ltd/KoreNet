# Deployment Orchestrator

The deployment orchestrator provides one entry point for chain, smart-contract, bridge, token, coin, and M1 deployment flows.

Module:
- `DeploymentOrchestrator.Module`

Container build:
- `DeploymentOrchestrator.Module/Dockerfile`
- `scripts/build-deployment-orchestrator-image.ps1`

Endpoints:
- `POST /api/v1/deployment-orchestrator/deploy-all`
- `GET /api/v1/deployment-orchestrator/health`
- `GET /api/v1/deployment-orchestrator/preset-plan`
- `GET /api/v1/deployment-orchestrator/info`
- `GET /api/v1/deployment-orchestrator/asset-registry`
- `PUT /api/v1/deployment-orchestrator/asset-registry`
- `POST /api/v1/deployment-orchestrator/asset-registry/deployment-request`

Browser interface:
- `GET /`
- `GET /registry.html`

## Runtime Configuration

Default config file:
- `DeploymentOrchestrator.Module/appsettings.json`

Production config file:
- `DeploymentOrchestrator.Module/appsettings.Production.json`

Production downstream URLs:
- Chains: `https://chain-deployment.korenet.cloud`
- Smart contracts: `https://smart-contract-deployment.korenet.cloud`
- Bridges: `https://bridge-deployment.korenet.cloud`
- Tokens and coins: `https://token-launch.korenet.cloud`

Deployment packaging:
- Helm chart: `Infrastructure/helm/KoreNet-umbrella/charts/deployment-orchestrator`
- Umbrella dependency: `Infrastructure/helm/KoreNet-umbrella/Chart.yaml`
- Public host: `https://deployment-orchestrator.korenet.cloud`

The root path now serves an operator console that can:
- check health
- fetch the live preset plan
- edit the request body in-place
- submit `deploy-all`
- generate matching cURL and Swift snippets from the current request

The asset registry page at `GET /registry.html` can:
- inspect the baked blockchain asset registry snapshot
- inspect token contract addresses and native-coin address status explicitly
- edit and save the baked asset registry snapshot when authenticated
- generate a deploy-all request for selected registry assets and submit it, using either the displayed asset name or the preset deployment symbol
- review preferred symbols and contract/service highlights
- inspect curated SWIFT banking references from workspace evidence
- generate simple cURL and Swift read-only fetch snippets for the registry endpoint

The browser console is intended to run on the real orchestrator hostname. Browsers cannot spoof the `Host` header, so ingress-IP workarounds should still use command-line clients instead of the browser UI.

These public hosts were taken from the rendered Helm ingress definitions in:
- `Infrastructure/helm/KoreNet-umbrella/rendered.yaml`

## Preset Plan

Use `GET /api/v1/deployment-orchestrator/preset-plan` to generate a ready request template from repo evidence.

The preset payload is baked into the module at publish time, so the endpoint keeps working in a published container without depending on repo-relative source files.

The preset plan currently uses:
- `KoreNet.Blockchain/deployments/contract-registry.json`
- `KoreNet.Blockchain/deployments/korechain_1777081425669.json`

The preset includes:
- Bulk chain deployment enabled
- Bulk smart-contract deployment enabled
- Bulk bridge deployment enabled
- Token presets from the contract registry
- A KoreBTC sovereign coin preset
- An M1 deployment template

Unresolved fields still need operator values:
- `LickSignature`
- token deployer addresses
- coin deployer addresses
- M1 deployer address
- M1 RPC endpoint

## Example Flow

1. Call `GET /api/v1/deployment-orchestrator/preset-plan`.
2. Replace the `env:` placeholders with real operator values.
3. Submit the result to `POST /api/v1/deployment-orchestrator/deploy-all`.
4. Inspect `steps`, `summary`, and `errorMessage` in the response.

## Example Request

See:
- `docs/deployment-orchestrator-preset.sample.json`
- `scripts/invoke-deployment-orchestrator.ps1`
- `docs/deployment-orchestrator-client.swift`

## Swift Client

The checked-in sample client in `docs/deployment-orchestrator-client.swift` mirrors the browser console flow:

1. Set `baseURL` and `bearerToken`.
2. Call `fetchPresetPlan()`.
3. Replace the remaining `env:` placeholders.
4. Submit the final request with `deployAll(request:)`.

This is intended for iOS, macOS, or server-side Swift integrations that need a typed client without depending on the browser interface.

## Image Build

Local validation:
- `dotnet publish DeploymentOrchestrator.Module/DeploymentOrchestrator.Module.csproj -c Release`

Local Docker build:
- `docker build -f DeploymentOrchestrator.Module/Dockerfile -t deploymentorchestrator:7.7.7 .`

If local Docker is unavailable, use ACR build instead:
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build-deployment-orchestrator-image.ps1`

## Notes

- Chain, bridge, smart-contract, and token deployment are orchestrated through their existing module APIs.
- M1 deployment is executed through the in-process M1 deployment service.
- The orchestrator returns step-level status so partial failures are visible without reading downstream logs first.
- The helper script can fetch the preset plan into `.tmp/deployment-orchestrator-request.json` and submit it with `-Submit` once operator secrets are filled in.