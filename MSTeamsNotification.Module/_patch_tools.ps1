<#
.SYNOPSIS
  Patch KoreNet agent manifests with Azure, Entra, GitHub, 2-way EventBus fan-out,
  and all KoreNet domain tools (settlement, banking, cards, overdrafts, admin, NCD, CRM).
#>
$ErrorActionPreference = "Stop"
$base = "$PSScriptRoot\TeamsAgentManifests"

# ─── 1. New OpenAPI paths ──────────────────────────────────────────────────────
$newPaths = @'
,
    "/api/v1/azure/resources": {
      "get": {
        "operationId": "getAzureResources",
        "summary": "Query Azure Resource Graph",
        "description": "Run a Kusto query against Azure Resource Graph to list, filter, or inspect any Azure resource. Scoped to the KoreNet subscription. Use for AKS nodes, services, deployments, cost data, and infrastructure state.",
        "parameters": [
          { "name": "query", "in": "query", "required": false, "schema": { "type": "string" }, "description": "Kusto ARG query (default: list all resource types)" },
          { "name": "subscriptionId", "in": "query", "required": false, "schema": { "type": "string" } }
        ],
        "responses": { "200": { "description": "Azure resource list.", "content": { "application/json": { "schema": { "type": "object" } } } }, "403": { "description": "RBAC missing or Managed Identity not authorised." } }
      }
    },
    "/api/v1/azure/aks/status": {
      "get": {
        "operationId": "getAksStatus",
        "summary": "Get AKS cluster and node pool status",
        "description": "Returns live AKS cluster health: node pools, pod counts per namespace, running/pending/failed breakdown, and recent events. Use before cluster-affecting operations.",
        "parameters": [
          { "name": "namespace", "in": "query", "required": false, "schema": { "type": "string" }, "description": "Filter by namespace (default: all)" }
        ],
        "responses": { "200": { "description": "AKS status.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/entra/directory": {
      "get": {
        "operationId": "getEntraDirectory",
        "summary": "Query Entra ID directory objects",
        "description": "Search users, groups, service principals, and managed identities in the KoreNet Entra tenant. Requires Directory.Read.All (admin-consented). Use to resolve identities, verify membership, or check principal health.",
        "parameters": [
          { "name": "objectType", "in": "query", "required": false, "schema": { "type": "string", "enum": ["users","groups","servicePrincipals","managedIdentities","all"], "default": "all" } },
          { "name": "filter", "in": "query", "required": false, "schema": { "type": "string" }, "description": "OData $filter expression" }
        ],
        "responses": { "200": { "description": "Directory objects.", "content": { "application/json": { "schema": { "type": "object" } } } }, "403": { "description": "Directory.Read.All consent missing." } }
      }
    },
    "/api/v1/entra/app-roles": {
      "get": {
        "operationId": "getEntraAppRoles",
        "summary": "Get Entra app role assignments for a principal",
        "description": "Returns the app role assignments for a user, group, or service principal. Use to verify RBAC gates before privileged operations.",
        "parameters": [
          { "name": "principalId", "in": "query", "required": true, "schema": { "type": "string" }, "description": "Object ID of user, group, or service principal" }
        ],
        "responses": { "200": { "description": "App role assignments.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/github/pull-requests": {
      "get": {
        "operationId": "getGitHubPullRequests",
        "summary": "List pull requests for Kore-Collective-Pty-Ltd/KoreNet",
        "description": "Returns open, closed, or all pull requests for the KoreNet repository. Includes status, reviewers, checks, and branch info.",
        "parameters": [
          { "name": "state", "in": "query", "required": false, "schema": { "type": "string", "enum": ["open","closed","all"], "default": "open" } },
          { "name": "limit", "in": "query", "required": false, "schema": { "type": "integer", "default": 20 } }
        ],
        "responses": { "200": { "description": "Pull requests.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/github/actions": {
      "get": {
        "operationId": "getGitHubActions",
        "summary": "List recent GitHub Actions workflow runs",
        "description": "Returns the most recent workflow runs for KoreNet, including status, conclusion, triggering commit, and run URL.",
        "parameters": [
          { "name": "workflow", "in": "query", "required": false, "schema": { "type": "string" }, "description": "Filter by workflow filename or ID" },
          { "name": "status", "in": "query", "required": false, "schema": { "type": "string", "enum": ["queued","in_progress","completed","waiting","all"], "default": "all" } }
        ],
        "responses": { "200": { "description": "Workflow runs.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/github/issues": {
      "post": {
        "operationId": "createGitHubIssue",
        "summary": "Create a GitHub issue in KoreNet repository",
        "description": "Creates a new issue or incident report in Kore-Collective-Pty-Ltd/KoreNet. Use for hot-fix tracking, incident logging, and compliance findings. Requires fine-grained token with issues:write.",
        "requestBody": {
          "required": true,
          "content": { "application/json": { "schema": { "type": "object", "required": ["title","body"], "properties": { "title": { "type": "string" }, "body": { "type": "string" }, "labels": { "type": "array", "items": { "type": "string" } }, "assignees": { "type": "array", "items": { "type": "string" } }, "correlationId": { "type": "string" } } } } }
        },
        "responses": { "201": { "description": "Issue created.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/events/fanout": {
      "post": {
        "operationId": "publishFanOut",
        "summary": "Publish an event to multiple topics (linear fan-out)",
        "description": "Publishes one event envelope to an ordered list of Service Bus topics in sequence (linear fan-out). All topics must be reachable; partial failure is reported via publishError. Use for cross-domain notifications that must reach multiple consumers: e.g. payment.settled -> settlement, compliance, audit, CRM topics in order.",
        "requestBody": {
          "required": true,
          "content": { "application/json": { "schema": { "type": "object", "required": ["topics","event","correlationId","agentId"], "properties": { "topics": { "type": "array", "items": { "type": "string" }, "description": "Ordered list of Service Bus topics for linear fan-out" }, "event": { "type": "object", "description": "Event envelope (same schema as publishDomainEvent)" }, "correlationId": { "type": "string", "format": "uuid" }, "causationId": { "type": "string", "format": "uuid" }, "agentId": { "type": "string" }, "fanOutStrategy": { "type": "string", "enum": ["linear","parallel"], "default": "linear", "description": "linear = ordered sequential delivery; parallel = all topics simultaneously" } } } } }
        },
        "responses": { "200": { "description": "Fan-out result with per-topic delivery status.", "content": { "application/json": { "schema": { "type": "object", "properties": { "deliveries": { "type": "array", "items": { "type": "object", "properties": { "topic": { "type": "string" }, "status": { "type": "string" }, "messageId": { "type": "string" } } } }, "allDelivered": { "type": "boolean" } } } } } } }
      }
    },
    "/api/v1/events/subscribe": {
      "post": {
        "operationId": "subscribeToTopic",
        "summary": "Subscribe this agent to an EventBus topic",
        "description": "Registers this agent as a consumer of a Service Bus topic. Use to declare runtime interest in domain events. Subscription is idempotent — calling again updates filter rules. Requires the agent's callback endpoint to be declared via handleEventCallback.",
        "requestBody": {
          "required": true,
          "content": { "application/json": { "schema": { "type": "object", "required": ["topic","agentId","callbackUrl"], "properties": { "topic": { "type": "string" }, "agentId": { "type": "string" }, "callbackUrl": { "type": "string", "format": "uri" }, "filterExpression": { "type": "string", "description": "Service Bus SQL filter expression for selective delivery" }, "correlationId": { "type": "string", "format": "uuid" } } } } }
        },
        "responses": { "200": { "description": "Subscription registered.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/events/receive": {
      "get": {
        "operationId": "receiveMessages",
        "summary": "Pull pending EventBus messages for this agent",
        "description": "Pull up to maxCount messages from this agent's Service Bus subscription. Returns messages with their lockToken for acknowledgement via acknowledgeMessage. Enables 2-way EventBus communication: agents can both publish AND receive.",
        "parameters": [
          { "name": "agentId", "in": "query", "required": true, "schema": { "type": "string" } },
          { "name": "topic", "in": "query", "required": true, "schema": { "type": "string" } },
          { "name": "maxCount", "in": "query", "required": false, "schema": { "type": "integer", "default": 10, "maximum": 100 } }
        ],
        "responses": { "200": { "description": "Pending messages.", "content": { "application/json": { "schema": { "type": "object", "properties": { "messages": { "type": "array", "items": { "type": "object" } }, "count": { "type": "integer" } } } } } } }
      }
    },
    "/api/v1/events/ack": {
      "post": {
        "operationId": "acknowledgeMessage",
        "summary": "Acknowledge (complete) a received EventBus message",
        "description": "Completes a message received via receiveMessages using its lockToken. Must be called after processing to remove the message from the queue. On processing failure, do NOT ack — call publishError instead and let the message dead-letter.",
        "requestBody": {
          "required": true,
          "content": { "application/json": { "schema": { "type": "object", "required": ["lockToken","agentId","topic"], "properties": { "lockToken": { "type": "string" }, "agentId": { "type": "string" }, "topic": { "type": "string" }, "correlationId": { "type": "string", "format": "uuid" } } } } }
        },
        "responses": { "200": { "description": "Message acknowledged." } }
      }
    },
    "/api/v1/korenet/settlement/totals": {
      "get": {
        "operationId": "getSettlementTotals",
        "summary": "Get settlement totals by window and corridor",
        "description": "Returns aggregate settlement totals grouped by settlement window and payment corridor. Includes volume, value, currency, and status breakdown.",
        "parameters": [
          { "name": "window", "in": "query", "required": false, "schema": { "type": "string" }, "description": "Settlement window (e.g. 2026-05-12T00:00:00Z)" },
          { "name": "corridor", "in": "query", "required": false, "schema": { "type": "string" } }
        ],
        "responses": { "200": { "description": "Settlement totals.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/settlement/pending": {
      "get": {
        "operationId": "getPendingSettlements",
        "summary": "Get pending settlement queue",
        "description": "Returns all settlements in pending/queued state with aging buckets (0-1h, 1-4h, 4-24h, >24h).",
        "responses": { "200": { "description": "Pending settlements.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/settlement/reconciliation": {
      "get": {
        "operationId": "getReconciliationSummary",
        "summary": "Get reconciliation state summary",
        "description": "Returns the current reconciliation state: matched, unmatched, exception, and nostro break counts across all active windows.",
        "responses": { "200": { "description": "Reconciliation summary.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/settlement/exceptions": {
      "get": {
        "operationId": "getExceptionSummary",
        "summary": "Get settlement exception queue summary",
        "description": "Returns open exceptions by type, count, oldest item, and escalation status.",
        "responses": { "200": { "description": "Exception summary.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/settlement/sla": {
      "get": {
        "operationId": "getSlaStatus",
        "summary": "Get SLA compliance metrics",
        "description": "Returns current SLA compliance: target vs actual settlement times, breach count, and at-risk items.",
        "responses": { "200": { "description": "SLA status.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/banking": {
      "get": {
        "operationId": "getBankingDashboard",
        "summary": "Get banking dashboard data",
        "description": "Returns the live banking operations dashboard: account balances, transaction volumes, nostro positions, correspondent bank statuses, and daily P&L.",
        "parameters": [
          { "name": "corridor", "in": "query", "required": false, "schema": { "type": "string" } }
        ],
        "responses": { "200": { "description": "Banking dashboard.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/banking/accounts": {
      "get": {
        "operationId": "getBankAccounts",
        "summary": "Get bank accounts and nostro positions",
        "description": "Returns all registered bank accounts and nostro vault positions across all corridors, including balances, currencies, and last reconciliation time.",
        "responses": { "200": { "description": "Bank accounts.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/cards": {
      "get": {
        "operationId": "getCardsDashboard",
        "summary": "Get cards dashboard data",
        "description": "Returns the cards operations dashboard: issued cards count, active/blocked/expired breakdown, transaction volumes, chargeback rates, and fraud indicators.",
        "responses": { "200": { "description": "Cards dashboard.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/overdrafts": {
      "get": {
        "operationId": "getOverdraftsDashboard",
        "summary": "Get overdrafts dashboard data",
        "description": "Returns the overdrafts operations dashboard: active overdraft facilities, utilisation rates, at-risk accounts, aging balances, and daily exposure.",
        "responses": { "200": { "description": "Overdrafts dashboard.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/admin": {
      "get": {
        "operationId": "getAdminDashboard",
        "summary": "Get admin portal dashboard data",
        "description": "Returns the admin portal summary: active users, roles, recent admin actions, system health indicators, and pending approval queues.",
        "responses": { "200": { "description": "Admin dashboard.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/ncd": {
      "get": {
        "operationId": "getNcdData",
        "summary": "Get NCD portal data",
        "description": "Returns National Currency Data (NCD) portal state: exchange rates, currency pair availability, rate spread health, and NCD compliance status.",
        "responses": { "200": { "description": "NCD data.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    },
    "/api/v1/korenet/crm": {
      "get": {
        "operationId": "getCrmData",
        "summary": "Get CRM portal data",
        "description": "Returns CRM portal summary: active customers, onboarding queue, KYC status, recent interactions, and customer health scores.",
        "parameters": [
          { "name": "segment", "in": "query", "required": false, "schema": { "type": "string" }, "description": "Filter by customer segment" }
        ],
        "responses": { "200": { "description": "CRM data.", "content": { "application/json": { "schema": { "type": "object" } } } } }
      }
    }
'@

# ─── 2. New run_for_functions to add to every plugin ──────────────────────────
$newFunctions = @(
    "getAzureResources", "getAksStatus",
    "getEntraDirectory", "getEntraAppRoles",
    "getGitHubPullRequests", "getGitHubActions", "createGitHubIssue",
    "publishFanOut", "subscribeToTopic", "receiveMessages", "acknowledgeMessage",
    "getSettlementTotals", "getPendingSettlements", "getReconciliationSummary",
    "getExceptionSummary", "getSlaStatus",
    "getBankingDashboard", "getBankAccounts",
    "getCardsDashboard", "getOverdraftsDashboard",
    "getAdminDashboard", "getNcdData", "getCrmData"
)

# ─── 3. Patch the shared root openapi.json ────────────────────────────────────
$rootOAPath = Join-Path $base "korenet-tools-openapi.json"
$rootOAText = Get-Content $rootOAPath -Encoding UTF8 -Raw

# Insert before the final `},\n  "components"` line
$insertPoint = "`n  `"components`""
$rootOAText = $rootOAText -replace [regex]::Escape($insertPoint), "$newPaths`n  `"components`""
Set-Content $rootOAPath $rootOAText -Encoding UTF8
Write-Host "Updated root korenet-tools-openapi.json - OK"

# ─── 4. Propagate to all 28 agent dirs + patch their plugin.json ──────────────
$dirs = Get-ChildItem $base -Directory | Where-Object Name -ne "production_zips"
$ok = 0
foreach ($d in $dirs) {
    $agentOAPath  = Join-Path $d.FullName "korenet-tools-openapi.json"
    $pluginPath   = Join-Path $d.FullName "korenet-tools-plugin.json"

    # Copy updated openapi
    Copy-Item $rootOAPath $agentOAPath -Force

    # Patch plugin run_for_functions
    $plugin = Get-Content $pluginPath -Encoding UTF8 -Raw | ConvertFrom-Json
    $existing = [System.Collections.Generic.List[string]]($plugin.runtimes[0].run_for_functions)
    foreach ($fn in $newFunctions) {
        if (-not $existing.Contains($fn)) { $existing.Add($fn) }
    }
    $plugin.runtimes[0].run_for_functions = $existing.ToArray()

    # Patch plugin functions stubs
    $fnStubs = $plugin.functions
    $existingNames = $fnStubs | ForEach-Object { $_.name }

    $stubDefs = @{
        "getAzureResources"       = "Query Azure Resource Graph for AKS, services, cost data and infrastructure state. Scoped to the KoreNet subscription."
        "getAksStatus"            = "Get live AKS cluster health: node pools, pod counts per namespace, running/pending/failed breakdown and recent events."
        "getEntraDirectory"       = "Search Entra ID users, groups, service principals, and managed identities. Requires Directory.Read.All admin consent."
        "getEntraAppRoles"        = "Get Entra app role assignments for a user, group, or service principal to verify RBAC gates before privileged operations."
        "getGitHubPullRequests"   = "List open/closed pull requests for Kore-Collective-Pty-Ltd/KoreNet with status, reviewers and check results."
        "getGitHubActions"        = "List recent GitHub Actions workflow runs for KoreNet with status, conclusion, and triggering commit."
        "createGitHubIssue"       = "Create a GitHub issue in KoreNet for hot-fix tracking, incident logging, or compliance findings."
        "publishFanOut"           = "Publish one event envelope to an ordered list of Service Bus topics (linear fan-out). All deliveries must succeed; partial failure is reported via publishError."
        "subscribeToTopic"        = "Register this agent as a consumer of a Service Bus topic for 2-way EventBus communication. Subscription is idempotent."
        "receiveMessages"         = "Pull pending messages from this agent's Service Bus subscription (up to maxCount). Returns messages with lockTokens for ack."
        "acknowledgeMessage"      = "Complete a received EventBus message by lockToken. Call after successful processing to remove from queue."
        "getSettlementTotals"     = "Get aggregate settlement totals by window and corridor including volume, value, currency and status breakdown."
        "getPendingSettlements"   = "Get pending settlements in queue with aging buckets (0-1h, 1-4h, 4-24h, >24h)."
        "getReconciliationSummary"= "Get reconciliation state: matched, unmatched, exception and nostro break counts across active windows."
        "getExceptionSummary"     = "Get open settlement exceptions by type, count, oldest item, and escalation status."
        "getSlaStatus"            = "Get SLA compliance metrics: target vs actual settlement times, breach count and at-risk items."
        "getBankingDashboard"     = "Get banking operations dashboard: account balances, transaction volumes, nostro positions, correspondent bank statuses, and daily P&L."
        "getBankAccounts"         = "Get all registered bank accounts and nostro vault positions across corridors with balances and last reconciliation time."
        "getCardsDashboard"       = "Get cards operations dashboard: issued cards, active/blocked/expired breakdown, transaction volumes, chargebacks, and fraud indicators."
        "getOverdraftsDashboard"  = "Get overdrafts dashboard: active facilities, utilisation rates, at-risk accounts, aging balances, and daily exposure."
        "getAdminDashboard"       = "Get admin portal summary: active users, roles, recent admin actions, system health, and pending approval queues."
        "getNcdData"              = "Get National Currency Data portal state: exchange rates, currency pair availability, rate spread health, and NCD compliance status."
        "getCrmData"              = "Get CRM portal summary: active customers, onboarding queue, KYC status, recent interactions, and customer health scores."
    }

    foreach ($fn in $newFunctions) {
        if ($existingNames -notcontains $fn) {
            $stub = [PSCustomObject]@{ name = $fn; description = $stubDefs[$fn] }
            $plugin.functions += $stub
        }
    }

    $plugin | ConvertTo-Json -Depth 20 | Set-Content $pluginPath -Encoding UTF8
    $ok++
}

Write-Host "Done - patched $ok agent dirs (openapi + plugin)"
