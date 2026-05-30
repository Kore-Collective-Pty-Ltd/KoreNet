---
name: testing-agent-manifests
description: Test KoreNet agent manifest publishability for M365/Teams/Copilot/Agents 365. Use when verifying manifest schema compliance, ZIP package integrity, RAI wording, generator idempotency, API manifest health, and tenant catalog state.
---

# Testing Agent Manifest Publishability

## Overview

Validates that all **37 production** KoreNet agent manifest packages are schema-valid, publishable to Microsoft Teams/M365 Copilot/Agents 365, and correctly registered in the tenant catalog.

**Stub manifests** (7 folders with `manifest.json` only) are tracked separately and must **not** count toward production health assertions. Canonical list: `infra/agent-registry/agents.yaml` → `stubManifests`.

## Devin Secrets Needed

- `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` — Entra/Graph app access
- `M365_DELEGATED_ADMIN_USERNAME`, `M365_DELEGATED_ADMIN_PASSWORD` — Delegated M365 admin for tenant catalog checks (Test 6)
- Optional: `_2FA_M365_DELEGATED_ADMIN_TOTP` — TOTP seed if MFA is required

## Key Paths

- Canonical registry: `infra/agent-registry/agents.yaml`
- Registry codegen: `Scripts/generate_agent_registry.py`
- Agent manifests root: `MSTeamsNotification.Module/TeamsAgentManifests/`
- Production ZIPs (git-ignored): `MSTeamsNotification.Module/TeamsAgentManifests/production_zips/`
- Build script: `MSTeamsNotification.Module/Build-AgentManifests.ps1`
- API manifest registry: `korenet_infrastructure/api/app.py` → `_agent_manifest_registry()`

## Stub folders (excluded from production counts)

`anna`, `bunny`, `hummingbird`, `korehq`, `krypto`, `livinci`, `sniff-sniff`

## Test Cases

### Test 1: Source Manifest Schema-Safety
Parse production agent directories only (exclude `production_zips/` and stub folders). Assert:
- Exactly **37** production agent directories with full package files
- Zero stub directories (former stubs are production as of 2026-05-24)
- Zero non-schema custom fields (`korenetAccessPosture`, `korenetTraining`)
- All `manifestVersion` = `1.19`, all DA `version` = `v1.6`

### Test 2: ZIP Package Publishability
<<<<<<< HEAD
Parse all `*-80.0.0.zip` (or current version) under `production_zips/`. Assert:
=======
Parse all current-version ZIPs under `production_zips/`. The generator names packages with a `v` prefix before the version, e.g. `*v80.0.17.zip`, not `*-80.0.17.zip`. Assert:
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
- Exactly **37** ZIPs
- Each ZIP contains: `manifest.json`, `declarative-agent-manifest.json`, `korenet-tools-plugin.json`, `korenet-tools-openapi.json`, `color.png`, `outline.png`, `README.md`
- Zero non-schema custom fields inside ZIP JSONs
- If validating newly generated packages locally, run the generator without `-DryRun` to create ZIPs, inspect them, then remove generated ZIP/build-registry files and restore generated tracked files before committing anything

### Test 3: Inspector Gadget RAI Regression
Parse `inspector-gadget/declarative-agent-manifest.json`. Assert:
- Description contains `Defensive audit and compliance coordinator`
- Conversation starters match expected titles: `Compliance Inspection`, `Risk Signals`, `Evidence Review`, `EventBus Status`
- Zero banned RAI terms in description+instructions+starters: `OSINT`, `forensics`, `jailbreak`, `exploit`, `offensive`, `threat intelligence`

### Test 4: Generator Idempotency
Run a PowerShell test with 3 input cases (no training block, single-newline block, double-newline block). Assert:
- Each case produces two-newline separator before "Training completion requirements:"
- Applying the function twice produces identical output (idempotent)
- Requires `pwsh` installed

### Test 5: API Manifest Health
Import `_agent_manifest_registry()` from `korenet_infrastructure.api.app`. Assert:
- `productionAgentCount` = 37, `healthyCount` = 37, `unhealthyCount` = 0, `allHealthy` = True
- `stubAgentCount` = 0
- Note: External bank rail auth warnings and Service Bus config warnings are expected in local-only context

### Test 6: Tenant M365/Agents 365 Publication (via Microsoft Graph)
Query Microsoft Graph with delegated admin token. Assert:
- All **37** expected agent display names (derived from production `manifest.json` `name.short` fields) exist in tenant catalog
- Each has at least one app definition with `version` = current version, `publishingState` = `published`, `distributionMethod` = `organization`
- Report stale duplicate tenant entries as warnings (not failures)

## Graph API Constraints

**Important**: The Teams app catalog Graph endpoint (`appCatalogs/teamsApps`) does NOT support `$top`. Using `$top` returns 400 Bad Request. Supported query options:
- `$filter=distributionMethod eq 'organization'` — works
- `$filter=displayName eq '<name>'` — works
- `$expand=appDefinitions` — works
- `$filter` + `$expand` combined — works
- `$top` — **NOT ALLOWED** (returns 400)

## Display Name Matching

Always derive expected display names from the source `manifest.json` `name.short` fields, not a hand-written list. Display names are case-sensitive in Graph queries (e.g., `Bob The Builder` not `Bob the Builder`).

## Running the Generator

```bash
python Scripts/generate_agent_registry.py
pwsh -NoProfile -File MSTeamsNotification.Module/Build-AgentManifests.ps1 -DryRun
```

<<<<<<< HEAD
Expected: `Agents processed: 37, Succeeded: 37, Failed: 0`
=======
Expected summary lines include spacing from the PowerShell script:
- `Agents processed : 37`
- `Succeeded        : 37`
- `Failed           : 0`

`-DryRun` validates and reports where ZIPs would be written but intentionally writes no ZIP files. To inspect generated ZIP contents, run without `-DryRun`, inspect `MSTeamsNotification.Module/TeamsAgentManifests/production_zips/*v<version>.zip`, then clean up generated artifacts and verify `git status --short --untracked-files=all` is clean.
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

## Common Pitfalls

1. **Custom manifest fields**: `korenetAccessPosture` and `korenetTraining` are non-schema fields that cause 400 BadRequest on Graph/Teams app catalog upload. Training/posture info belongs in `instructions`, `README.md`, and tool contracts.
2. **RAI banned terms**: Microsoft filters agent descriptions/instructions for terms like `jailbreak`, `OSINT`, `forensics`, `exploit`, `offensive`, `threat intelligence`. Use defensive/compliance alternatives.
3. **Generator idempotency**: The training append regex must handle variable newline counts; always strip existing training block then append normalized version.
4. **Delegated-only Graph APIs**: Teams app publish/update is delegated-user only; app-only/service-principal tokens get 403 even with Global Admin role.
<<<<<<< HEAD
5. **Stale tenant duplicates**: The tenant catalog may contain old app versions alongside new ones; test should find the valid v80.0.0 definition and report stale entries as warnings.
6. **Stub vs production**: Do not fail production health checks because stub folders lack declarative manifests.
7. **Postgres MCP**: Direct Postgres connection strings must not appear in MCP configs; use `fabric-proxy-mcp` for database access.
=======
5. **Stale tenant duplicates**: The tenant catalog may contain old app versions alongside new ones; test should find the valid current-version definition and report stale entries as warnings.
6. **Stub vs production**: Do not fail production health checks because stub folders lack declarative manifests.
7. **Postgres MCP**: Direct Postgres connection strings must not appear in MCP configs; use `fabric-proxy-mcp` for database access.
8. **ZIP filename pattern**: Do not glob `*-<version>.zip`; use `*v<version>.zip` because the generator includes `v` before the version.
9. **Generator cleanup**: A non-dry-run generator execution rewrites per-agent `manifest.json`, `declarative-agent-manifest.json`, `korenet-tools-plugin.json`, `korenet-tools-openapi.json`, and `README.md` files as well as git-ignored ZIP/build-registry artifacts. Clean up before reporting or committing.
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
