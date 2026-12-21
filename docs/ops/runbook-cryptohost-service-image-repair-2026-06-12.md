# Runbook: CryptoHost Service Image Repair — 2026-06-12

**Runbook ID:** `RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612`  
**Required confirmation phrase:** `CONFIRM RUNBOOK EXECUTION: RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612`  
**Severity:** HIGH  
**Namespace:** `default`  
**Target deployment:** `cryptohost-cryptohost-service`

## Purpose

Repair the production CryptoHost rollout where newly created pods for `cryptohost-cryptohost-service` crash with exit code `155` because the deployed `korenetsacr.azurecr.io/korenet/cryptohost-service:7.7.7` image starts as a broken .NET runtime image:

- `CryptoHost.Service.dll` is missing.
- `/app/global.json` requests SDK `10.0.100`.
- The runtime image has no .NET SDK installed.

The source of truth for CryptoHost is the Node.js service under `CryptoHostService.Module`, so future images must build from the Node service Dockerfile path.

## Source changes prepared

- `.github/workflows/deploy-aks-production.yml`
  - `cryptohost-service` matrix entry now uses `CryptoHostService.Module/Dockerfile`.
- `charts/cryptohost-service/Dockerfile`
  - Replaced broken .NET runtime image entrypoint with Node 18 Alpine runtime.
  - Uses `CryptoHostService.Module/package.json`, `package-lock.json`, and service source.
  - Starts with `npm start` on port `8080`.
- `build-all-modules.sh`
  - Uses repository root context for `charts/cryptohost-service/Dockerfile` so it can copy `CryptoHostService.Module`.

## Read-only production evidence

- `koreswiftnet` is healthy: `2/2`.
- `cryptohost-cryptohost-service` is unhealthy: desired `2`, ready `1`, updated `1`, available `1`.
- Crashing pods:
  - `cryptohost-cryptohost-service-74cc98d68c-8r8mj`
  - `cryptohost-cryptohost-service-c89f567f4-q9w2m`
- Crash log excerpt:
  - `The application 'CryptoHost.Service.dll' does not exist or is not a managed .dll or .exe.`
  - `Requested SDK version: 10.0.100`
  - `Installed SDKs: No .NET SDKs were found.`

## Mutation payload

After the PNR preflight gate is healthy and this runbook is registered/approved:

1. Build and push a repaired CryptoHost image from the Node service Dockerfile.
2. Roll out `default/cryptohost-cryptohost-service` to the repaired image tag.
3. Wait for rollout completion — automated: `kubectl rollout status
   deploy/cryptohost-cryptohost-service -n default --timeout=180s` (postflight
   step 1); timeout is a stop condition, not a retry prompt.
4. Verify `2/2` ready and `/health` probe success.

Recommended image tag format:

`korenetsacr.azurecr.io/korenet/cryptohost-service:7.7.7-cryptohost-node-repair-20260612`

## Postflight verification

- `kubectl rollout status deploy/cryptohost-cryptohost-service -n default`
- `kubectl get deploy cryptohost-cryptohost-service -n default`
- `kubectl get pods -n default | Select-String cryptohost-cryptohost-service`
- Confirm no `CrashLoopBackOff` pods remain for CryptoHost.

## Safety notes

- Do not patch production directly outside `runbooks_execute`.
- Do not inject or print secret values.
- The existing executor PNR preflight endpoint has been returning HTTP 500 for `https://pnr.korenet.cloud/api/v1/pnr/go-live/status`; this must be repaired before mutation can proceed.
