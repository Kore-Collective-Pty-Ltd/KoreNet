# Sentinel Log Analytics Shared Key Rotation — Azure Support Escalation

**Date:** 2026-05-31  
**Environment:** Production  
**Subscription:** `5ebb02ce-71f3-409b-91d3-e33bd7352b03`  
**Resource Group:** `korenetprod`  
**Workspace:** `workspace-korenetprodzNC4`  
**Workspace ID:** `25560eac-5e81-41d9-9454-6cc40cbf039c`

## Summary

We are unable to rotate Azure Log Analytics workspace shared keys via ARM/CLI despite using documented operation names and accepted enum values.

- API always returns `InvalidParameter` with message:
  - `keyType value must equal primarySharedKey or secondarySharedKey`
- The request body **does** use `keyType=primarySharedKey` (and other tested variants).
- Hash-based verification confirms **no key change** after each attempt.

## Security Mitigation Applied

Until provider-side issue is resolved:

- Active Key Vault secret for Sentinel shared key has been switched to the **secondary** workspace key.
- Verified by hash-only smoke check (`Scripts/verify_sentinel_keyvault_state.ps1`):
  - `mode=SECONDARY_ACTIVE`
  - `SCRIPT_EXIT_CODE=0`

## Impact

- **Blocked task:** true rotation of exposed primary shared key.
- **Current risk posture:** mitigated via secondary-key activation in Key Vault, but full remediation requires successful server-side key regeneration.

## Reproduction (Representative)

### 1) ARM regenerate endpoint via CLI REST

`POST /subscriptions/{sub}/resourceGroups/korenetprod/providers/Microsoft.OperationalInsights/workspaces/workspace-korenetprodzNC4/regenerateSharedKey?api-version=2022-10-01`

Bodies tested:

- `{"keyType":"primarySharedKey"}`
- `{"keyName":"primarySharedKey"}`
- secondary variants (`secondarySharedKey`, `primary`, `secondary`)
- casing variants (`KeyType`, `KeyName`, `PrimarySharedKey`, etc.)
- inline JSON and BOM-free file JSON payloads

Result each time:

- `400 InvalidParameter`
- Message still says `keyType value must equal primarySharedKey or secondarySharedKey`

### 2) Resource action invocation

`az resource invoke-action --action regenerateSharedKey ... --request-body '{"keyType":"primarySharedKey"}'`

Result:

- same `InvalidParameter` behavior

### 3) Key-change verification method

For each attempt, keys are fetched before/after using:

`az monitor log-analytics workspace get-shared-keys -g korenetprod -n workspace-korenetprodzNC4`

Then hashed with SHA-256 (no secret values logged).

Observed stable hashes across all attempts:

- Primary: `cae705cd3b5b054fe4985f6a23ead6da38231fa37c1e9176a0f6e7ffa1c1b295`
- Secondary: `07845c09d39f90e2712a6b180ca739d8d12455ba9d92dd7bd2f4b8880ae4c59e`

## Representative Operation IDs

- `df7bf126963d0003f1ae30bdb8399bd8`
- `c5d27c4a44581a17b3b1c982b6fc354d`
- `3b2ad0b673c39ce64bfc0a10a2b328e3`
- `c5cc7f97a18fa72d214342a2d6f4eba1`
- `3f951fad97dc1c0d4be9e48246479801`

## Requested Azure Support Action

*(mandatory: external provider dependency — only Microsoft can resolve the
service-side `regenerateSharedKey` rejection; role: platform operator driving
the support case; resume automation: none — blocked on Azure support response.
All local verification is already scripted via
`Scripts/verify_sentinel_keyvault_state.ps1`.)*

1. Validate expected contract for `workspaces/regenerateSharedKey` on this workspace/provider version.
2. Confirm whether workspace state/feature flags can block regeneration with this misleading parameter error.
3. Provide a supported API path that performs actual key regeneration for this resource.
4. Confirm if backend telemetry for the operation IDs above indicates parsing or policy rejection.

## Local Automation Added

- `Scripts/rotate_sentinel_log_analytics_key.ps1`
  - repeatable rotation attempts + hash verification + Key Vault sync
- `Scripts/verify_sentinel_keyvault_state.ps1`
  - CI-safe state validation (no secret output)

These scripts are committed on `main` and currently keep environment secure by enforcing secondary-active mode when regeneration fails.
