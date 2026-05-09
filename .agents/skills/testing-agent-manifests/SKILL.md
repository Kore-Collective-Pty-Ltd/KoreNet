---
name: testing-agent-manifests
description: Test KoreNet agent manifest publishability for M365/Teams/Copilot/Agents 365. Use when verifying manifest schema compliance, ZIP package integrity, RAI wording, generator idempotency, API manifest health, and tenant catalog state.
---

# Testing Agent Manifest Publishability

## Overview

Validates that all 23 KoreNet agent manifest packages are schema-valid, publishable to Microsoft Teams/M365 Copilot/Agents 365, and correctly registered in the tenant catalog.

## Devin Secrets Needed

- `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` — Entra/Graph app access
- `M365_DELEGATED_ADMIN_USERNAME`, `M365_DELEGATED_ADMIN_PASSWORD` — Delegated M365 admin for tenant catalog checks (Test 6)
- Optional: `_2FA_M365_DELEGATED_ADMIN_TOTP` — TOTP seed if MFA is required

## Key Paths

- Agent manifests root: `MSTeamsNotification.Module/TeamsAgentManifests/`
- Production ZIPs (git-ignored): `MSTeamsNotification.Module/TeamsAgentManifests/production_zips/`
- Build script: `MSTeamsNotification.Module/Build-AgentManifests.ps1`
- API manifest registry: `korenet_infrastructure/api/app.py` → `_agent_manifest_registry()`

## Test Cases

### Test 1: Source Manifest Schema-Safety
Parse all `*/manifest.json` and `*/declarative-agent-manifest.json` under the manifests root. Assert:
- Exactly 23 agent directories (exclude `production_zips/`)
- Zero non-schema custom fields (`korenetAccessPosture`, `korenetTraining`)
- All `manifestVersion` = `1.19`, all DA `version` = `v1.6`

### Test 2: ZIP Package Publishability
Parse all `*-80.0.0.zip` (or current version) under `production_zips/`. Assert:
- Exactly 23 ZIPs
- Each ZIP contains: `manifest.json`, `declarative-agent-manifest.json`, `korenet-tools-plugin.json`, `korenet-tools-openapi.json`, `color.png`, `outline.png`, `README.md`
- Zero non-schema custom fields inside ZIP JSONs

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
- `agentCount` = 23, `healthyCount` = 23, `unhealthyCount` = 0, `allHealthy` = True
- Note: External bank rail auth warnings and Service Bus config warnings are expected in local-only context

### Test 6: Tenant M365/Agents 365 Publication (via Microsoft Graph)
Query Microsoft Graph with delegated admin token. Assert:
- All 23 expected agent display names (derived from source `manifest.json` `name.short` fields) exist in tenant catalog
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
pwsh -NoProfile -File MSTeamsNotification.Module/Build-AgentManifests.ps1 -DryRun
```

Expected: `Agents processed: 23, Succeeded: 23, Failed: 0`

## Common Pitfalls

1. **Custom manifest fields**: `korenetAccessPosture` and `korenetTraining` are non-schema fields that cause 400 BadRequest on Graph/Teams app catalog upload. Training/posture info belongs in `instructions`, `README.md`, and tool contracts.
2. **RAI banned terms**: Microsoft filters agent descriptions/instructions for terms like `jailbreak`, `OSINT`, `forensics`, `exploit`, `offensive`, `threat intelligence`. Use defensive/compliance alternatives.
3. **Generator idempotency**: The training append regex must handle variable newline counts; always strip existing training block then append normalized version.
4. **Delegated-only Graph APIs**: Teams app publish/update is delegated-user only; app-only/service-principal tokens get 403 even with Global Admin role.
5. **Stale tenant duplicates**: The tenant catalog may contain old app versions alongside new ones; test should find the valid v80.0.0 definition and report stale entries as warnings.
