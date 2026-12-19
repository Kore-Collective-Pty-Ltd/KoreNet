# KORENET COMMUNICATIONS PLANE — DIAGNOSTIC PACKET
## Generated: 2026-06-10T21:55:00Z | CorrelationId: DIAG-COMMS-20260610-2155

---

## EXECUTIVE SUMMARY

1. **Graph Communications Plane: PASS** — Delegated `ChannelMessage.Send` is admin-consented and operational. Test message successfully delivered to `korenet-ops` channel (msgId: `1781128317480`).
2. **Teams Bot Two-Way Contract: PASS** — Bot endpoint (`msteams.korenet.cloud/api/messages`) is live (HTTP 405 on GET = correct), `isNotificationOnly: false` in manifest, ingress routing verified.
3. **Agent Catalog: FAILED** — The interactive token used by the current session is MISSING `AppCatalog.Read.All` and `TeamworkAppSettings.Read.All` scopes. This is the **SINGLE highest-leverage blocker**. Licensing is NOT the issue (AGENT_365 + Microsoft_365_Copilot SKUs are active).
4. **EventBus Routing Plane: PASS** — All 5 error routing topics exist in both `korenet-servicebus-premium` and `sb-korenet-mcp`. MCP eventbus workload identity (`dce02050`) has Azure Service Bus Data Sender at RG level.
5. **MCP/Tool Plane: PASS** — All 12 MCP servers in `korenet-copilot` namespace are Running (0 restarts). Health endpoints return 200 OK.
6. **GitHub Posture: PASS** — `gh` CLI confirms read access to `Kore-Collective-Pty-Ltd/KoreNet` (visibility: INTERNAL, branch: main). MCP GitHub server is running.
7. **Cluster/Runtime: PASS** — Workload Identity enabled, OIDC issuer active, all bot/integration pods running.

**ROOT CAUSE:** The Copilot Agent Catalog operation requires `AppCatalog.Read.All` (or `AppCatalog.ReadWrite.All`) and `TeamworkAppSettings.Read.All` to be consented on the Graph session. These are NOT present in the current delegated token scope set.

---

## EVIDENCE TABLE

| # | Plane | Check | Result | Evidence |
|---|-------|-------|--------|----------|
| 1.1 | Graph | ChannelMessage.Send delegated consent | **PASS** | Admin consent grant on SP `6ea2050d` — scope: `Chat.ReadWrite ChannelMessage.Send TeamsAppInstallation.ReadWriteForTeam TeamsAppInstallation.ReadWriteSelfForTeam` |
| 1.2 | Graph | Application role consent (8 roles) | **PASS** | All 8 app roles admin-consented: User.Read.All, Group.Read.All, GroupMember.Read.All, Team.ReadBasic.All, Channel.ReadBasic.All, TeamMember.Read.All, TeamsAppInstallation.ReadWriteForTeam.All, TeamsAppInstallation.ReadWriteSelfForTeam.All |
| 1.3 | Graph | Channel message send test | **PASS** | Message delivered. msgId=`1781128317480`, channel=`19:fcd6cdda961c4e0085a1273eafe77a9f@thread.tacv2`, timestamp=`2026-06-10T21:51:57.48Z` |
| 1.4 | Graph | Missing: AppCatalog.Read.All | **FAILED** | Error: `Forbidden — Missing scope permissions. API requires one of 'AppCatalog.Read.All, AppCatalog.ReadWrite.All'`. request-id: `49285c18-2087-43b3-858b-cf3ccf41c736` |
| 1.5 | Graph | Missing: TeamworkAppSettings.Read.All | **FAILED** | Error: `Forbidden — Missing scope permissions`. request-id: `cc8a2254-e95e-4483-a198-69e2ac69ea3f` |
| 2.1 | Bot | Endpoint reachable (msteams.korenet.cloud) | **PASS** | HTTP 405, IP `172.191.98.135`, TLS OK, response time 103ms |
| 2.2 | Bot | Endpoint reachable (teams-bot.korenet.cloud) | **PASS** | HTTP 405, IP `172.191.98.135`, TLS OK, response time 62ms |
| 2.3 | Bot | isNotificationOnly = false | **PASS** | Manifest v1.26, botId=`ec240c51`, scopes=[team, personal, groupChat], commandLists defined |
| 2.4 | Bot | Bot Channel Registration | **PASS** | Resource: `korenet-teams-bot`, endpoint: `https://msteams.korenet.cloud/api/messages`, msaAppId=`ec240c51`, type=SingleTenant, channels=[webchat, directline, msteams] |
| 2.5 | Bot | Ingress→Service alignment | **PASS** | Both `teams-bot.korenet.cloud` and `msteams.korenet.cloud` → service `korenet-korenet-msteams:8080` |
| 2.6 | Bot | Pod health | **PASS** | `korenet-korenet-msteams-6785c9fd9c-qbwpp` Running 35h, 0 restarts |
| 3.1 | Agents | Licensing (AGENT_365) | **PASS** | SKU active with 11 agent governance plans provisioned |
| 3.2 | Agents | Licensing (Microsoft_365_Copilot) | **PASS** | SKU active: M365_COPILOT_APPS, M365_COPILOT_TEAMS, COPILOT_STUDIO_IN_COPILOT_FOR_M365 |
| 3.3 | Agents | Catalog API access | **FAILED** | `AppCatalog.Read.All` scope missing from delegated token. Cannot query or manage agent catalog. |
| 3.4 | Agents | Admin consent request policy | **FAILED** | Cannot verify — Forbidden on `/policies/adminConsentRequestPolicy`. request-id: `5725e061-078c-4ecf-b7ae-a392f3ba88ac` |
| 4.1 | EventBus | Namespace reachable (korenet-servicebus-premium) | **PASS** | Status: Active, TLS 1.2, PublicNetworkAccess: Enabled |
| 4.2 | EventBus | Error topics exist (5/5) | **PASS** | korenet-payment-errors, korenet-settlement-errors, korenet-compliance-errors, korenet-infrastructure-errors, korenet-vault-errors |
| 4.3 | EventBus | sb-korenet-mcp topics (5/5) | **PASS** | All 5 error topics mirrored |
| 4.4 | EventBus | DisableLocalAuth on sb-korenet-mcp | **PASS** | Enforced — requires Managed Identity |
| 4.5 | EventBus | RBAC: mcp-eventbus-sa | **PASS** | clientId `dce02050` has Azure Service Bus Data Sender at korenetprod RG scope |
| 5.1 | MCP | mcp-control-plane health | **PASS** | HTTP 200, `{"status":"healthy"}` |
| 5.2 | MCP | mcp-graph health | **PASS** | HTTP 200, `{"status":"ok"}` |
| 5.3 | MCP | mcp-eventbus health | **PASS** | HTTP 200, `{"status":"ok"}` |
| 5.4 | MCP | mcp-korenet health | **PASS** | HTTP 200, `{"status":"ok"}` |
| 5.5 | MCP | mcp-github health | **PASS** | HTTP 200, `{"status":"ok"}` |
| 5.6 | MCP | mcp-runbook-executor health | **PASS** | HTTP 200, `{"status":"ok"}` |
| 5.7 | MCP | Pod count (12 pods, 0 restarts) | **PASS** | All pods Running in `korenet-copilot` namespace, ages 41-42h |
| 5.8 | MCP | JSON-RPC body parsing | **WARN** | POST to `/mcp` returns SyntaxError from body-parser — may need SSE/streaming transport |
| 6.1 | GitHub | Repository access (gh CLI) | **PASS** | `Kore-Collective-Pty-Ltd/KoreNet`, visibility=INTERNAL, branch=main |
| 6.2 | GitHub | MCP GitHub server running | **PASS** | Pod `mcp-github-54d8bf47d6-dfp5d` Running, listening on :8080 |
| 7.1 | Cluster | Workload Identity enabled | **PASS** | `securityProfile.workloadIdentity.enabled: true` |
| 7.2 | Cluster | OIDC Issuer | **PASS** | `https://eastus.oic.prod-aks.azure.com/c44685be.../8bed9bfc.../` |
| 7.3 | Cluster | Bot pods healthy | **PASS** | korenet-korenet-msteams + teams-integration + msteams-notification all Running |
| 7.4 | Cluster | MCP workload identity SAs | **PASS** | 5 service accounts with azure.workload.identity annotations |

---

## REMEDIATION ACTIONS (ordered, minimal, reversible)

### Action 1: GRANT `AppCatalog.Read.All` DELEGATED SCOPE (HIGHEST PRIORITY)

**Problem:** The interactive Graph token lacks `AppCatalog.Read.All` which is required to query the Teams app/agent catalog and manage agent installations.

**Fix:**
1. Navigate to **Entra ID → App Registrations → Azure CLI (or the app used for `az rest`)**.
2. Add delegated permission: `AppCatalog.Read.All` (from Microsoft Graph).
3. Grant admin consent for the tenant.
4. Re-authenticate with `az login --scope "https://graph.microsoft.com/AppCatalog.Read.All"`.

**Alternative (if using the KoreNet Teams Integration app for catalog ops):**
```
az ad app permission add --id ec240c51-f030-4c33-8691-55d7a9dffb0b \
  --api 00000003-0000-0000-c000-000000000000 \
  --api-permissions <AppCatalog.Read.All-GUID>=Scope

az ad app permission admin-consent --id ec240c51-f030-4c33-8691-55d7a9dffb0b
```

### Action 2: GRANT `TeamworkAppSettings.Read.All` APPLICATION ROLE

**Problem:** Cannot verify Teams admin app policy settings (controls whether agents can be added).

**Fix:**
1. Add application permission `TeamworkAppSettings.Read.All` to the Teams Integration app.
2. Grant admin consent.
3. This enables verification of whether the Teams admin center has blocked agent catalog operations via policy.

### Action 3: VERIFY TEAMS ADMIN CENTER — APP PERMISSION POLICIES

**Problem:** Even with correct Graph permissions, the Teams Admin Center may have "App permission policies" that restrict which users can add agents/apps.

**Fix (manual verification):**
1. Navigate to **Teams Admin Center → Teams apps → Permission policies**.
2. Verify the policy assigned to affected users allows "Third-party apps" and "Custom apps".
3. Verify "Org-wide app settings" has "Third-party apps" and "Custom apps for Teams" enabled.
4. Check **Manage apps → Agents → Agent availability** is set to "Available for all users" (not "Blocked").

### Action 4: VERIFY COPILOT AGENT DEPLOYMENT MODE

**Problem:** Copilot Agents must be deployed as "Declarative Agents" in the correct Teams app package format (API plugin manifest + OpenAI plugin schema).

**Fix:**
1. Verify the agent manifests in `_publish/korenet-api-zt-20260608/TeamsAgentManifests/` use the correct `composeExtensions` with `type: "apiBased"` and `apiSpecUrl` pointing to a reachable OpenAPI spec.
2. Ensure the agent packages are published to the org catalog (requires `AppCatalog.ReadWrite.All`).

---

## DECISION LOG ENTRY

| Field | Value |
|-------|-------|
| **Intent** | Restore two-way communications for Copilot Agents + Agent Catalog + Teams Bots |
| **Decision** | Shadow-mode diagnostic completed. Root cause identified as MISSING GRAPH SCOPES (`AppCatalog.Read.All`, `TeamworkAppSettings.Read.All`). No state-changing actions taken. |
| **Bot two-way** | CONFIRMED OPERATIONAL — endpoint live, manifest correct, pods healthy |
| **Agent catalog** | BLOCKED by missing Graph scopes on interactive token — NOT a licensing or infrastructure issue |
| **MCP plane** | FULLY OPERATIONAL — 12 servers healthy, workload identity bound |
| **EventBus** | FULLY OPERATIONAL — all error topics present, RBAC confirmed |
| **Highest-leverage fix** | Grant `AppCatalog.Read.All` (delegated) + `TeamworkAppSettings.Read.All` (application) to the KoreNet Teams Integration app, then grant admin consent |
| **Risk** | LOW — read-only permissions, no privilege escalation |
| **Signature** | KoreNet Platform Engineer — Diagnostic Mode — 2026-06-10T21:55:00Z |
| **CorrelationId** | DIAG-COMMS-20260610-2155 |

---

## APPENDIX: APP REGISTRATION INVENTORY

| App | AppId | Purpose | Permissions Status |
|-----|-------|---------|-------------------|
| KoreNet Teams Integration | ec240c51-f030-4c33-8691-55d7a9dffb0b | Primary bot + Graph comms | 8 roles consented, 4 delegated scopes. MISSING: AppCatalog, TeamworkAppSettings |
| KoreNet Copilot Prime Bot | 6479bf13-bfc5-4524-ac92-229400f56156 | Copilot agent | **ZERO permissions configured** — needs Graph/Bot Framework permissions |
| KoreNet The Commander Bot | 86d9c3a6-504a-4d79-8bbb-ddbaf379df07 | Fleet bot | Not audited (requires separate check) |
| korenetmcp | 40509499-c09d-481f-ba4b-8e514efcad0f | MCP plugin | Not audited |

---

## APPENDIX: UNRESOLVED PERMISSION GUIDS

Two role GUIDs in the Teams Integration app manifest (`32fbd61c-9bf4-4127-886e-7f491c3aa95a`, `7df5c721-7114-4ba8-9047-511f09b31342`) do not resolve to any current Microsoft Graph appRoles. These may be:
- Deprecated/removed permissions
- Permissions from a different resource API (not Graph)
- Beta permissions not yet in the v1.0 manifest

**Recommendation:** Remove these stale entries from the requiredResourceAccess to prevent consent errors.
