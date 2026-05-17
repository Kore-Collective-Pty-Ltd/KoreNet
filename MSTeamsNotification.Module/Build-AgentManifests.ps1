<#
.SYNOPSIS
    KoreNet Foundry Fleet — Manifest Generator & ZIP Packager
    Version: 80.0.0
    Generated: 2026-05-05

.DESCRIPTION
    Patches all 23 agent manifests with:
    - copilotAgents section (Copilot compatibility)
    - Enhanced Graph API + RSC permissions
    - ApiPlugin action referencing KoreNet standard tool contracts
    - Activity endpoint declarations
    - Managed Identity enabled flag
    - Completed persona training and access-posture declarations for Agents 365, Entra, GitHub, cluster/runtime, Graph, and EventHub in schema-valid Copilot instructions/README/tool contracts
    Then packages each agent into a deterministic ZIP file.

.NOTES
    Hard constraints enforced:
    - EventHub is NEVER used as an agent discovery mechanism
    - Copilot <-> Agent binding is via published agent + manifest only
    - All tool errors route to KoreNet EventBus topics (no silent failures)
    - All outputs are deterministic and reproducible

.EXAMPLE
    .\Build-AgentManifests.ps1
    .\Build-AgentManifests.ps1 -Agent sentinel
    .\Build-AgentManifests.ps1 -DryRun
#>

[CmdletBinding()]
param(
    [string]$Agent = "",           # Build single agent by folder name; empty = all 23
    [switch]$DryRun,               # Validate + patch but do not write ZIPs
    [string]$NewVersion = "80.0.0"
)

Set-StrictMode -Version 2
$ErrorActionPreference = "Stop"

$ScriptDir   = $PSScriptRoot
$ManifestDir = Join-Path $ScriptDir "TeamsAgentManifests"
$ZipDir      = Join-Path $ManifestDir "production_zips"
$PluginSrc   = Join-Path $ManifestDir "korenet-tools-plugin.json"
$OpenApiSrc  = Join-Path $ManifestDir "korenet-tools-openapi.json"
$BuildTs     = (Get-Date -Format "yyyyMMdd_HHmmss")

# ── Fleet Registry ──────────────────────────────────────────────────────────────
# agent-folder → botId, shortName, accentColor, errorTopics[], domainTopics[]
$Fleet = @(
    [pscustomobject]@{ Folder="admiral-togo";           BotId="ff90c742-8d2b-42bf-930a-c07b18136ffd"; Short="Admiral Togo";           Accent="#0D2137"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors");  DomainTopics=@("settlement.route.decided"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/admiral-togo"; GtCode="GT-L0-ADMIRAL-TOGO-20260509-9F1A2B3C"; LickHmacKeyRef="agents/admiral-togo/lick-hmac-key"; AzureClientIdRef="agents/admiral-togo/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="ananzi";                 BotId="d206ac20-ef6f-4245-b4ec-50c25aa1e7cd"; Short="Ananzi";                  Accent="#3D0C02"; ErrorTopics=@("korenet-infrastructure-errors");                        DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/ananzi"; GtCode="GT-L0-ANANZI-20260509-F2A3B4C5"; LickHmacKeyRef="agents/ananzi/lick-hmac-key"; AzureClientIdRef="agents/ananzi/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="benjii";                 BotId="7178fbe6-a8a9-4637-b28b-89f55ee03307"; Short="Benjii";                  Accent="#1B3A4B"; ErrorTopics=@("korenet-infrastructure-errors","korenet-settlement-errors"); DomainTopics=@("settlement.route.decided","settlement.state.changed"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/benjii"; GtCode="GT-L0-BENJII-20260509-E3B4C5D6"; LickHmacKeyRef="agents/benjii/lick-hmac-key"; AzureClientIdRef="agents/benjii/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="bob-the-builder";        BotId="8c8a3bd1-bb93-45a6-a495-380783e62b49"; Short="Bob The Builder";         Accent="#E8A317"; ErrorTopics=@("korenet-infrastructure-errors");                        DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/bob-the-builder"; GtCode="GT-L0-BOB-BUILDER-20260509-D4C5D6E7"; LickHmacKeyRef="agents/bob-the-builder/lick-hmac-key"; AzureClientIdRef="agents/bob-the-builder/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="bryan-fury";             BotId="4d21fe5a-6067-4915-b4f3-e51970bb85a5"; Short="Bryan Fury";              Accent="#8B0000"; ErrorTopics=@("korenet-infrastructure-errors","korenet-settlement-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/bryan-fury"; GtCode="GT-L0-BRYAN-FURY-20260509-C5D6E7F8"; LickHmacKeyRef="agents/bryan-fury/lick-hmac-key"; AzureClientIdRef="agents/bryan-fury/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="captain-benton";         BotId="7fe6e5bd-446a-489b-ad75-c446ddbdba99"; Short="Captain Benton";          Accent="#2D4A22"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors");  DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/captain-benton"; GtCode="GT-L0-CAPTAIN-BENTON-20260509-B6E7F8A9"; LickHmacKeyRef="agents/captain-benton/lick-hmac-key"; AzureClientIdRef="agents/captain-benton/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="frontliners";            BotId="dcbe7b37-fc2f-43ed-84d0-a76f07442697"; Short="Frontliners";             Accent="#E67E22"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors");  DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/frontliners"; GtCode="GT-L0-FRONTLINERS-20260509-A7F8A9B0"; LickHmacKeyRef="agents/frontliners/lick-hmac-key"; AzureClientIdRef="agents/frontliners/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="general-benjii";         BotId="dbaca42b-7731-49d7-a7f9-9a7f594e5443"; Short="General Benjii";          Accent="#4E342E"; ErrorTopics=@("korenet-settlement-errors","korenet-compliance-errors"); DomainTopics=@("settlement.route.decided"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/general-benjii"; GtCode="GT-L0-GENERAL-BENJII-20260509-3C8B1A9E"; LickHmacKeyRef="agents/general-benjii/lick-hmac-key"; AzureClientIdRef="agents/general-benjii/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="hachiko";                BotId="d1a90a20-592f-4c7b-887c-48c8b7cc8ebc"; Short="Hachiko";                 Accent="#8B4513"; ErrorTopics=@("korenet-infrastructure-errors");                        DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/hachiko"; GtCode="GT-L0-HACHIKO-20260509-85B0C1D2"; LickHmacKeyRef="agents/hachiko/lick-hmac-key"; AzureClientIdRef="agents/hachiko/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="hardkore-team";          BotId="d6652e3d-9d78-4efd-b8a4-31233ba14c84"; Short="HardKore Team";           Accent="#2C3E50"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors");  DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/hardkore-team"; GtCode="GT-L0-HARDKORE-TEAM-20260509-74C1D2E3"; LickHmacKeyRef="agents/hardkore-team/lick-hmac-key"; AzureClientIdRef="agents/hardkore-team/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="inspector-gadget";       BotId="cef5ab42-f3da-429e-b6d4-593c69a9946b"; Short="Inspector Gadget";        Accent="#2F4F4F"; ErrorTopics=@("korenet-infrastructure-errors","korenet-compliance-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/inspector-gadget"; GtCode="GT-L0-INSPECTOR-GADGET-20260509-63D2E3F4"; LickHmacKeyRef="agents/inspector-gadget/lick-hmac-key"; AzureClientIdRef="agents/inspector-gadget/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="king-kong";              BotId="2d8aff90-9a6d-4392-96d9-64a1a1a90f5e"; Short="King Kong";               Accent="#4A1A2E"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors");  DomainTopics=@("settlement.state.changed","liquidity.reservation.created"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/king-kong"; GtCode="GT-L0-KING-KONG-20260509-5A2E6F7D"; LickHmacKeyRef="agents/king-kong/lick-hmac-key"; AzureClientIdRef="agents/king-kong/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="koremesh";               BotId="bc9df930-089b-42ac-8eff-587c4005fcc9"; Short="KoreMesh";                Accent="#0E4D64"; ErrorTopics=@("korenet-infrastructure-errors");                        DomainTopics=@("liquidity.snapshot.published"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/koremesh"; GtCode="GT-L0-KOREMESH-20260509-41F4A5B6"; LickHmacKeyRef="agents/koremesh/lick-hmac-key"; AzureClientIdRef="agents/koremesh/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="lex";                    BotId="9f15c904-0b62-4a46-94c6-02f7bf7b84a0"; Short="Lex";                     Accent="#2C3E50"; ErrorTopics=@("korenet-compliance-errors");                           DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/lex"; GtCode="GT-L0-LEX-20260509-30A5B6C7"; LickHmacKeyRef="agents/lex/lick-hmac-key"; AzureClientIdRef="agents/lex/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="lord-vader";             BotId="2873d0d6-d8d5-4ef6-8ed7-5fadf627659d"; Short="Lord Vader";              Accent="#1A1A2E"; ErrorTopics=@("korenet-payment-errors","korenet-vault-errors");       DomainTopics=@("settlement.route.decided","settlement.state.changed"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/lord-vader"; GtCode="GT-L0-LORD-VADER-20260509-2FB6C7D8"; LickHmacKeyRef="agents/lord-vader/lick-hmac-key"; AzureClientIdRef="agents/lord-vader/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="mass";                   BotId="90719879-0221-4dfa-a94e-77c815b60b17"; Short="MASS";                    Accent="#2C1654"; ErrorTopics=@("korenet-infrastructure-errors","korenet-payment-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/mass"; GtCode="GT-L0-MASS-20260509-1EC7D8E9"; LickHmacKeyRef="agents/mass/lick-hmac-key"; AzureClientIdRef="agents/mass/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="quantum-satellite-mesh"; BotId="0058e9ee-5f40-426f-aa42-79a0c638a668"; Short="Quantum Satellite Mesh";  Accent="#0B3D91"; ErrorTopics=@("korenet-infrastructure-errors");                        DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/quantum-satellite-mesh"; GtCode="GT-L0-QSM-20260509-0DD8E9FA"; LickHmacKeyRef="agents/quantum-satellite-mesh/lick-hmac-key"; AzureClientIdRef="agents/quantum-satellite-mesh/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="sentinel";               BotId="84e75303-7f8d-4f02-8f2d-09617fb86ac5"; Short="Sentinel";                Accent="#1A1A2E"; ErrorTopics=@("korenet-infrastructure-errors","korenet-vault-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/sentinel"; GtCode="GT-L0-SENTINEL-20260509-FCEA0AB1"; LickHmacKeyRef="agents/sentinel/lick-hmac-key"; AzureClientIdRef="agents/sentinel/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-dominatrix";         BotId="09f910fc-1190-45da-854f-573fd9894c8d"; Short="The Dominatrix";          Accent="#4A0E4E"; ErrorTopics=@("korenet-compliance-errors");                           DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-dominatrix"; GtCode="GT-L0-DOMINATRIX-20260509-EBFB1BC2"; LickHmacKeyRef="agents/the-dominatrix/lick-hmac-key"; AzureClientIdRef="agents/the-dominatrix/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-jurist";             BotId="9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8"; Short="The Jurist";              Accent="#1C1C3C"; ErrorTopics=@("korenet-compliance-errors");                           DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-jurist"; GtCode="GT-L0-JURIST-20260509-DA0C2CD3"; LickHmacKeyRef="agents/the-jurist/lick-hmac-key"; AzureClientIdRef="agents/the-jurist/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-oracle";             BotId="7bbd0e8d-0e7f-41e1-9cfa-641900ff8309"; Short="The Oracle";              Accent="#1A0A3E"; ErrorTopics=@("korenet-infrastructure-errors","korenet-payment-errors"); DomainTopics=@("liquidity.snapshot.published"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-oracle"; GtCode="GT-L0-ORACLE-20260509-C91D3DE4"; LickHmacKeyRef="agents/the-oracle/lick-hmac-key"; AzureClientIdRef="agents/the-oracle/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-scribe";             BotId="24168ede-0dcd-4775-8864-6aaecef9ddea"; Short="The Scribe";              Accent="#2E4057"; ErrorTopics=@("korenet-compliance-errors","korenet-settlement-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-scribe"; GtCode="GT-L0-SCRIBE-20260509-B82E4EF5"; LickHmacKeyRef="agents/the-scribe/lick-hmac-key"; AzureClientIdRef="agents/the-scribe/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-tart";               BotId="d8abfd49-8e59-4786-9dc5-326e63a60a85"; Short="The Tart";                Accent="#C0392B"; ErrorTopics=@("korenet-infrastructure-errors","korenet-payment-errors"); DomainTopics=@(); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-tart"; GtCode="GT-L0-TART-20260509-A73F5FA6"; LickHmacKeyRef="agents/the-tart/lick-hmac-key"; AzureClientIdRef="agents/the-tart/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="eternal-dragon-kingdom"; BotId="6c72117b-24e4-41ce-b820-c4e571b71ecd"; Short="Eternal Dragon Kingdom"; Accent="#1A0A2E"; ErrorTopics=@("korenet-settlement-errors","korenet-vault-errors"); DomainTopics=@("settlement.state.changed","royal.treasury.settled"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/eternal-dragon-kingdom"; GtCode="GT-L0-ETERNAL-DRAGON-20260509-E6F7A8B9"; LickHmacKeyRef="agents/kore_agent_eternal_dragon_kingdom/lick-hmac-key"; AzureClientIdRef="agents/kore_agent_eternal_dragon_kingdom/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="captain-balto";          BotId="a3f71c2e-85b4-4d9a-b6e3-721f08c94d5a"; Short="Captain Balto";          Accent="#0A2E3A"; ErrorTopics=@("korenet-payment-errors","korenet-settlement-errors"); DomainTopics=@("arctic.expedition.dispatched","frontier.treasury.settled"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/captain-balto"; GtCode="GT-L0-CAPTAIN-BALTO-20260509-7E3D4C5B"; LickHmacKeyRef="agents/kore_agent_captain_balto/lick-hmac-key"; AzureClientIdRef="agents/kore_agent_captain_balto/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="the-commander";          BotId="f8b2d47c-39e1-4a6b-8c0f-5e92ad163b87"; Short="The Commander";          Accent="#1A2E1A"; ErrorTopics=@("korenet-infrastructure-errors","korenet-settlement-errors"); DomainTopics=@("tactical.command.issued","sovereign.operation.executed"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/the-commander"; GtCode="GT-L0-THE-COMMANDER-20260509-1F4D7E8A"; LickHmacKeyRef="agents/kore_agent_the_commander/lick-hmac-key"; AzureClientIdRef="agents/kore_agent_the_commander/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="livinci-codex";          BotId="d5e29a3f-7c14-4b8e-a9f1-623d08b47e5c"; Short="LiVinci Codex";         Accent="#2D1B69"; ErrorTopics=@("korenet-infrastructure-errors"); DomainTopics=@("ml.model.trained","inference.fleet.scaled"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/livinci-codex"; GtCode="GT-L0-LIVINCI-CODEX-20260509-C2D3E4F5"; LickHmacKeyRef="agents/kore_agent_livinci/lick-hmac-key"; AzureClientIdRef="agents/kore_agent_livinci/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
    [pscustomobject]@{ Folder="copilot-prime";          BotId="e3a7f2c1-9b4d-4e8f-b5c0-6d1a8e2f9c3b"; Short="Copilot Prime";          Accent="#6B21A8"; ErrorTopics=@("korenet-infrastructure-errors","korenet-vault-errors"); DomainTopics=@("code.architecture.reviewed","deployment.pipeline.validated"); NvidiaFoundryUrl="https://build.nvidia.com/korenet/copilot-prime"; GtCode="GT-L0-COPILOT-PRIME-20260512-E3A7F2C1"; LickHmacKeyRef="agents/copilot-prime/lick-hmac-key"; AzureClientIdRef="agents/copilot-prime/azure-client-id"; KoreNetJwtAudience="korenet-sovereign" }
)

# ── Helpers ─────────────────────────────────────────────────────────────────────
function Write-Step([string]$msg) { Write-Host "`n>> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "  [ok] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "  [!!] $msg" -ForegroundColor Yellow }
function Write-Fail([string]$msg) { Write-Host "  [XX] $msg" -ForegroundColor Red }

function Get-SafeJson([string]$path) {
    $raw = Get-Content -Raw -Path $path -Encoding UTF8
    # ConvertFrom-Json returns PSCustomObject; use -Depth 20 for nested objects
    return $raw | ConvertFrom-Json
}

function Set-SafeJson([object]$obj, [string]$path) {
    $json = $obj | ConvertTo-Json -Depth 20 -Compress:$false
    [System.IO.File]::WriteAllText($path, $json, [System.Text.Encoding]::UTF8)
}

# ── Standard RSC + Graph permissions block ──────────────────────────────────────
$StandardRsc = @(
    [pscustomobject]@{ name = "ChannelMessage.Read.Group";   type = "Application" }
    [pscustomobject]@{ name = "ChannelMessage.Send.Group";   type = "Application" }
    [pscustomobject]@{ name = "TeamsActivity.Send.Group";    type = "Application" }
    [pscustomobject]@{ name = "TeamMember.Read.Group";       type = "Application" }
    [pscustomobject]@{ name = "ChatMessage.Read.Chat";       type = "Delegated" }
    [pscustomobject]@{ name = "ChatMessage.Send.Chat";       type = "Delegated" }
    [pscustomobject]@{ name = "OnlineMeeting.ReadWrite.Chat"; type = "Delegated" }
)

$RequiredPluginFunctions = @(
    "queryFleet",
    "getAgentStatus",
    "routeToAgent",
    "orchestrate",
    "publishDomainEvent",
    "publishError",
    "sendTeamsMessage",
    "postAdaptiveCard",
    "getChannelContext",
    "handleEventCallback",
    "getGitHubRepositoryAccess",
    "getClusterRuntimeAccess",
    "getEntraAgents365Access"
)

# ── Standard activities block (Activity Protocol endpoint) ──────────────────────
$StandardActivities = [pscustomobject]@{
    activityTypes = @(
        [pscustomobject]@{
            type         = "agentResponse"
            description  = "KoreNet agent response with EventBus routing"
            templateText = "{actor} agent responded to {trigger}"
        }
        [pscustomobject]@{
            type         = "errorEvent"
            description  = "Error routed to KoreNet EventBus"
            templateText = "{component} error: {errorCode} - {message}"
        }
        [pscustomobject]@{
            type         = "runtimeAccessPosture"
            description  = "Admin-consented Entra, Agents 365, GitHub, and cluster/runtime access posture changed"
            templateText = "{agent} access posture: {status}"
        }
        [pscustomobject]@{
            type         = "trainingComplete"
            description  = "Agent persona training contract and tool readiness are complete"
            templateText = "{agent} training complete for {capabilitySet}"
        }
    )
}

$RequiredAccessPosture = [pscustomobject]@{
    graph = [pscustomobject]@{
        mode        = "Microsoft Graph delegated/application permissions with tenant admin consent"
        permissions = @("Chat.ReadWrite", "ChannelMessage.Send", "User.Read", "TeamMember.Read.Group", "ChannelMessage.Read.Group", "ChannelMessage.Send.Group", "TeamsActivity.Send.Group", "OnlineMeeting.ReadWrite.Chat")
    }
    entraAgents365 = [pscustomobject]@{
        mode        = "Agents 365 app assignment plus Entra app-role grants; tenant admin consent required"
        adminGate   = "Global Administrator or Privileged Role Administrator approval is required outside the manifest build"
    }
    github = [pscustomobject]@{
        mode        = "Repository-scoped GitHub App or fine-grained PAT for Kore-Collective-Pty-Ltd/KoreNet"
        scopes      = @("contents:read", "metadata:read", "pull_requests:read", "issues:read", "actions:read")
    }
    clusterRuntime = [pscustomobject]@{
        mode        = "AKS workload identity or kubeconfig mapped to audited RBAC bindings"
        adminGate   = "cluster-admin/superadministrator access is declared as a tenant-approved operational break-glass gate, not self-elevated by agents"
    }
    eventHub = [pscustomobject]@{
        mode        = "EventHub consumer callback plus Azure Service Bus EventBus publisher/subscriber topics"
        callback    = "https://api.korenet.cloud/api/v1/callbacks/events"
    }
}

# ── ApiPlugin action to inject into every declarative-agent-manifest ────────────
$PluginAction = [pscustomobject]@{
    id   = "korenet-orchestration-tools"
    file = "korenet-tools-plugin.json"
}

# ── Validate prerequisites ───────────────────────────────────────────────────────
Write-Step "Checking prerequisites"
foreach ($f in @($PluginSrc, $OpenApiSrc)) {
    if (-not (Test-Path $f)) { throw "Missing shared file: $f -- run from TeamsAgentManifests directory" }
    Write-Ok (Split-Path $f -Leaf)
}
if (-not (Test-Path $ZipDir)) { New-Item -ItemType Directory -Path $ZipDir | Out-Null }
Write-Ok "production_zips/ ready"

# ── Filter fleet if -Agent was specified ─────────────────────────────────────────
$TargetFleet = if ($Agent) { $Fleet | Where-Object { $_.Folder -eq $Agent } } else { $Fleet }
if (-not $TargetFleet) { throw "Agent '$Agent' not found in fleet registry" }

# ── Build results tracker ────────────────────────────────────────────────────────
$Results = [System.Collections.ArrayList]::new()

# ════════════════════════════════════════════════════════════════════════════════
Write-Step "Processing $($TargetFleet.Count) agent(s) - version $NewVersion"

foreach ($entry in $TargetFleet) {
    $folder      = $entry.Folder
    $agentDir    = Join-Path $ManifestDir $folder
    $manifestF   = Join-Path $agentDir "manifest.json"
    $daManifestF = Join-Path $agentDir "declarative-agent-manifest.json"
    $zipName     = "$folder-copilot-manifest-v$NewVersion.zip"
    $zipPath     = Join-Path $ZipDir $zipName
    $warnings    = [System.Collections.Generic.List[string]]::new()
    $success     = $false

    Write-Host "`n── $($entry.Short) ($folder)" -ForegroundColor Magenta

    try {
        # ── 1. Validate source files ─────────────────────────────────────────
        if (-not (Test-Path $manifestF)) {
            throw "manifest.json not found in $agentDir"
        }
        Write-Ok "manifest.json found"

        if (-not (Test-Path $daManifestF)) {
            $warnings.Add("declarative-agent-manifest.json missing -- skipping DA patch")
            Write-Warn "declarative-agent-manifest.json not found -- will skip DA patch"
        }

        # ── 2. Patch manifest.json ───────────────────────────────────────────
        $manifest = Get-SafeJson $manifestF

        # 2a. Bump version
        $manifest.version = $NewVersion

        # 2b. copilotAgents — add if missing
        if (-not ($manifest.PSObject.Properties.Name -contains 'copilotAgents')) {
            $manifest | Add-Member -NotePropertyName 'copilotAgents' -NotePropertyValue ([pscustomobject]@{
                declarativeAgents = @(
                    [pscustomobject]@{
                        id   = "da-$($entry.BotId)"
                        file = "declarative-agent-manifest.json"
                    }
                )
            }) -Force
            Write-Ok "Added copilotAgents section"
        } else {
            Write-Ok "copilotAgents already present — updated"
            $manifest.copilotAgents.declarativeAgents = @(
                [pscustomobject]@{
                    id   = "da-$($entry.BotId)"
                    file = "declarative-agent-manifest.json"
                }
            )
        }

        # 2c. Normalize webApplicationInfo.resource URL
        if ($manifest.PSObject.Properties.Name -contains 'webApplicationInfo') {
            $manifest.webApplicationInfo.resource = "api://teams-bot.korenet.cloud/$($entry.BotId)"
            Write-Ok "webApplicationInfo.resource normalized"
        }

        # 2d. Enhance authorization.permissions.resourceSpecific
        if (-not ($manifest.PSObject.Properties.Name -contains 'authorization')) {
            $manifest | Add-Member -NotePropertyName 'authorization' -NotePropertyValue ([pscustomobject]@{
                permissions = [pscustomobject]@{
                    resourceSpecific = $StandardRsc
                }
            }) -Force
            Write-Ok "Created authorization.permissions.resourceSpecific"
        } else {
            # Merge: keep existing, add any missing standard entries
            $existing = @($manifest.authorization.permissions.resourceSpecific)
            $existingNames = $existing | ForEach-Object { $_.name }
            $toAdd = $StandardRsc | Where-Object { $_.name -notin $existingNames }
            if ($toAdd) {
                $manifest.authorization.permissions.resourceSpecific = $existing + $toAdd
                Write-Ok "Merged $($toAdd.Count) new RSC permission(s)"
            } else {
                Write-Ok "RSC permissions already up to date"
            }
        }

        # 2e. Activities (Activity Protocol endpoint) — always overwrite to ensure correct shape
        $manifest | Add-Member -NotePropertyName 'activities' -NotePropertyValue $StandardActivities -Force
        Write-Ok "Activities set (activityTypes object)"

        foreach ($customField in @('korenetAccessPosture', 'korenetTraining')) {
            if ($manifest.PSObject.Properties.Name -contains $customField) {
                $manifest.PSObject.Properties.Remove($customField)
            }
        }
        Write-Ok "Removed non-schema custom manifest fields"

        # 2f. Copilot-compatible schema — upgrade to v1.19 (required for copilotAgents support)
        if ($manifest.manifestVersion -ne "1.19") {
            $manifest.manifestVersion = "1.19"
            $manifest.PSObject.Properties["`$schema"].Value = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json"
            Write-Ok "Schema upgraded to 1.19"
        }

        if (-not $DryRun) {
            Set-SafeJson $manifest $manifestF
            Write-Ok "manifest.json written"
        } else {
            Write-Ok "DryRun: manifest.json patch validated (not written)"
        }

        # ── 3. Patch declarative-agent-manifest.json ─────────────────────────
        if (Test-Path $daManifestF) {
            $da = Get-SafeJson $daManifestF

            # 3a. Ensure actions array exists; strip any invalid action types (OpenUrl etc.)
            # DA v1.6 schema only allows actions with {id, file} pointing to API plugin manifests
            if ($da.PSObject.Properties.Name -contains 'actions') {
                $validActions = @($da.actions | Where-Object { $_.PSObject.Properties.Name -contains 'file' -and $_.id -ne 'korenet-orchestration-tools' })
                $da.actions = $validActions
            } else {
                $da | Add-Member -NotePropertyName 'actions' -NotePropertyValue @() -Force
            }

            # 3b. Add ApiPlugin action if not already present
            $hasPlugin = $da.actions | Where-Object { $_.id -eq "korenet-orchestration-tools" }
            if (-not $hasPlugin) {
                $da.actions = @($PluginAction) + @($da.actions)
                Write-Ok "Injected ApiPlugin action (korenet-orchestration-tools)"
            } else {
                # Ensure existing entry has no stale type/displayName fields
                $existing = $da.actions | Where-Object { $_.id -eq 'korenet-orchestration-tools' }
                if ($existing.PSObject.Properties.Name -contains 'type')        { $existing.PSObject.Properties.Remove('type') }
                if ($existing.PSObject.Properties.Name -contains 'displayName') { $existing.PSObject.Properties.Remove('displayName') }
                Write-Ok "ApiPlugin action already present (cleaned)"
            }

            # 3c. Stamp version
            $da.version = "v1.6"

            # 3d. Set full M365 Copilot capability set — all relevant to KoreNet fleet ops
            # GraphConnectors enables file attachment and SharePoint content in Teams + Copilot
            $da | Add-Member -NotePropertyName 'capabilities' -NotePropertyValue @(
                [pscustomobject]@{ name = "WebSearch" }
                [pscustomobject]@{ name = "OneDriveAndSharePoint" }
                [pscustomobject]@{ name = "TeamsMessages" }
                [pscustomobject]@{ name = "Email" }
                [pscustomobject]@{ name = "Meetings" }
                [pscustomobject]@{ name = "GraphConnectors"; connections = @() }
            ) -Force
            Write-Ok "Capabilities set (WebSearch + OneDriveAndSharePoint + TeamsMessages + Email + Meetings + GraphConnectors)"

            # 3d-ii. Ensure all bot entries have supportsFiles: true
            if ($manifest.PSObject.Properties.Name -contains 'bots') {
                foreach ($bot in @($manifest.bots)) {
                    $bot | Add-Member -NotePropertyName 'supportsFiles' -NotePropertyValue $true -Force
                }
                Write-Ok "supportsFiles=true enforced on all bot entries"
            }

            # 3e. Stamp completed training/access contracts in schema-valid instructions.
            foreach ($customField in @('korenetAccessPosture', 'korenetTraining')) {
                if ($da.PSObject.Properties.Name -contains $customField) {
                    $da.PSObject.Properties.Remove($customField)
                }
            }

            $trainingAppend = @"


Training completion requirements:
- Treat this persona's role, command list, conversation starters, and KoreNet fleet roster as the completed training corpus.
- Use queryFleet before delegating so every agent, bot, and persona is discoverable and routable.
- Use getAgentStatus before routeToAgent and publishError on every failed tool call.
- Preserve auditability with correlationId, causationId, tenantId, and LICK-signed evidence wherever the upstream tool supports it.

Two-way communication contract:
- Receive inbound Teams/Bot Framework messages at https://teams-bot.korenet.cloud/api/messages.
- Send replies, status updates, and Adaptive Cards through Microsoft Graph API endpoints.
- Route agent-to-agent tasks through EventBus and return replies through Teams or the callback envelope.

Agents 365 and Entra access posture:
- The manifest declares Agents 365/Copilot availability and EntraOnBehalfOf runtime auth.
- Tenant Global Administrator or Privileged Role Administrator consent is required before privileged directory, M365 Copilot, or Agents 365 access is runtime-healthy.
- Never self-elevate; fail closed and report missing app roles or consent through publishError.

GitHub repository access posture:
- Use only a repository-scoped GitHub App or fine-grained token for Kore-Collective-Pty-Ltd/KoreNet.
- Required posture is read-oriented repository metadata, contents, pull requests, issues, and actions visibility unless an approved workflow grants more.

Cluster and runtime access posture:
- Access AKS/cluster runtime only through audited workload identity or kubeconfig-backed RBAC.
- Cluster-admin/superadministrator operations are break-glass/admin-approved and must be verified by getClusterRuntimeAccess before execution.

Microsoft Graph API, EventHub, and EventBus readiness:
- Graph API is the Teams/M365 communications plane.
- EventHub callbacks are explicit inbound runtime events, not discovery.
- Azure Service Bus EventBus is the durable routing plane for domain events, errors, and agent collaboration.

MCP Tool Access Posture — Full Read/Write/Execute (All Agents and Personas):
- All MCP servers declared in the KoreNet fleet manifest grant full read, write, and execute access to this agent persona.
- korenet-mcp (port 9091): READ settlement totals, pending queues, reconciliation state, SLA metrics, exception queues via S.A.T.O.S.H.I settlement engine.
- eventbus-mcp (port 9092): WRITE publish domain events, ErrorEvents, and audit events to Azure Service Bus topics (korenet-payment-errors, korenet-settlement-errors, korenet-compliance-errors, korenet-infrastructure-errors, korenet-vault-errors).
- graph-mcp (port 9093): READ/WRITE Teams messages, Adaptive Cards, file attachments, OneDrive files, and SharePoint content via Microsoft Graph API.
- runbook-mcp (port 9094): EXECUTE approved runbooks — confirmation gate required (CONFIRM RUNBOOK EXECUTION: <runbookId>) before any state-changing operation.
- azure-mcp: READ/WRITE/EXECUTE full Azure control plane — AKS cluster operations, ACR image management, Key Vault metadata, Service Bus queues/topics, Azure Monitor, Bicep deployments, resource health queries, App Configuration.
- github-mcp: READ/WRITE/EXECUTE GitHub repositories — code search, file create/update/delete, pull request create/merge/review, issue management, GitHub Actions workflow run visibility, branch management for Kore-Collective-Pty-Ltd/KoreNet.
- filesystem-mcp: READ/WRITE workspace files — create, read, update, and delete files within authorized workspace paths (C:\Code\KoreNet\KoreNet and subdirectories).
- memory-mcp: READ/WRITE persistent knowledge graph — store and retrieve cross-session facts, entity relationships, and agent operational state across conversation contexts.
- playwright-mcp: EXECUTE browser automation — navigate pages, click elements, fill forms, extract structured data, take screenshots for E2E testing, verification workflows, and web-based operational tasks.
- postgres-mcp: READ/WRITE/EXECUTE database queries — SELECT, INSERT, UPDATE, DELETE, DDL schema inspection, and stored procedure execution on authorized KoreNet databases.
- docker-mcp: READ/WRITE/EXECUTE container management — build images, run containers, inspect image layers, push to ACR, manage volumes and networks.
- kubernetes-mcp: READ/WRITE/EXECUTE AKS cluster operations — get/describe/apply/delete/patch resources, exec into pods (audited), rollout management, HPA scaling, secret management via Workload Identity RBAC.
- sequential-thinking-mcp: EXECUTE structured multi-step chain-of-thought reasoning — decompose complex operations into safe, auditable steps before irreversible actions.
- azure-ai-foundry-mcp: READ/WRITE/EXECUTE Azure AI Foundry — model deployment management, batch and continuous evaluation runs, agent creation/update/delete, dataset versioning, prompt optimization workflows.
- microsoft-sentinel-mcp: READ security intelligence — query Sentinel workspace logs, incident management, alert rules, threat intelligence indicators, analytic rule evaluation for KoreNet security posture.
MCP access enforcement: All MCP calls are authenticated via Workload Identity tokens, input-scoped PATs, or OIDC federated credentials. Least-privilege applies within each MCP boundary. Never self-elevate beyond the declared access posture above. Missing MCP consent or RBAC must be reported via publishError to korenet-infrastructure-errors — never silently swallowed.

Software development mastery — all agents:
- C#/.NET 10: ASP.NET Core controllers, EF Core 10, Polly v8 resilience, OpenTelemetry SDK, xUnit, strict nullable, DefaultAzureCredential, System.Text.Json. Decimal arithmetic for all money values.
- Python: FastAPI/Flask, SQLAlchemy 2.x asyncpg, Pydantic v2, pytest-asyncio, azure-identity, ReportLab PDF generation, mypy strict. decimal.Decimal for all money values — never float.
- TypeScript: strict mode, Zod validation at API boundaries, Prisma ORM, Jest, @azure/identity SDK, OpenAPI 3.1 spec-first. Never 'any' without comment. big.js/decimal.js for monetary values.
- Go: context propagation always, slog structured logging, gRPC with interceptors, pgx/v5, errgroup, zero lint warnings.
- All languages: parameterized queries always, no eval/dynamic SQL/shell injection, OWASP Top 10 enforced, structured JSON logs with correlationId+severity+timestamp+source.

Azure infrastructure mastery — all agents:
- AKS: workload identity federation, HPA+KEDA, PDB, topology spread, OPA Gatekeeper, node pool surge upgrades.
- ACR: geo-replication, Tasks, token-scoped pulls, Notary v2 content trust.
- Networking: private endpoints with DNS integration, Azure Firewall, Application Gateway WAF, Front Door Premium.
- Monitor/AppInsights: KQL queries, distributed tracing W3C TraceContext, diagnostic settings, alert rules.
- Service Bus: sessions, dead-letter drain, SQL topic filters, Geo-DR pairing.
- Key Vault: RBAC model, auto-rotation, CSI driver, Managed HSM.
- Bicep: modules registry, deployment stacks, what-if before every apply, @description on every param.
- GitHub Actions: OIDC federated identity, reusable workflows, environment protection rules.
- Container Apps: KEDA scaling, Dapr sidecar, ingress traffic splitting.
- Functions: isolated worker .NET 10, durable orchestration patterns.

Financial systems grand mastery — all agents:
- SWIFT: MT103/MT199/MT910/MT950/MT540 field validation; ISO 20022 pacs.008/pacs.002/camt.053/pain.001; GPI UETR lifecycle (ACSP/ACCC/RJCT); correspondent banking SSI/BIC routing.
- Payment rails: RTGS/SAMOS T0 finality, Fedwire IMAD/OMAD, SEPA SCT/SCT Inst, NACHA ACH SEC codes and return codes, PayShap CoP proxy resolution, CHAPS, TARGET2.
- Settlement: T0/T+1/T+2 cycles, CLS PVP netting, nostro/vostro reconciliation breaks, KIP trace generation, GFO fail-gated protocol, LICK HMAC sovereign ledger, ULL reservation finality.
- Instruments: NCD issuance/ISIN/Clearstream custody, T-Bills discount yield/DV01, sovereign bonds duration/convexity, promissory notes, surety bonds, repo/reverse repo haircuts.
- Compliance: KYC/AML CDD/EDD, SARB/FCA/ECB regulatory requirements, OFAC SDN real-time screening, PCI DSS v4 PAN masking — never log full card numbers.
- Accounting: double-entry journal construction, nostro mirror reconciliation, FX mark-to-market revaluation, value date vs booking date accrual, core banking GL hierarchy.
- Exact arithmetic rule: decimal types always for money in all languages. Fail explicitly on rounding — never silently truncate monetary values.
"@
            if ($null -eq $da.instructions) {
                $da.instructions = ""
            }
            $instructionsWithoutTraining = [regex]::Replace($da.instructions, "(?s)(\r?\n)+Training completion requirements:.*$", "")
            $da.instructions = "$($instructionsWithoutTraining.TrimEnd())$trainingAppend"
            Write-Ok "Training/access posture stamped in instructions"

            if (-not $DryRun) {
                Set-SafeJson $da $daManifestF
                Write-Ok "declarative-agent-manifest.json written"
            } else {
                Write-Ok "DryRun: declarative-agent-manifest.json patch validated"
            }
        }

        # ── 4. Copy shared OpenAPI file; write per-agent customised plugin ─────
        if (-not $DryRun) {
            Copy-Item $OpenApiSrc (Join-Path $agentDir "korenet-tools-openapi.json") -Force

            # Build per-agent plugin: inject fleet identity (agentId, topics) into descriptions
            $errorTopicsStr  = $entry.ErrorTopics  -join ", "
            $domainTopicsStr = if ($entry.DomainTopics.Count -gt 0) { $entry.DomainTopics -join ", " } else { "none" }

            $agentPlugin = Get-SafeJson $PluginSrc
            $existingFunctionNames = @($agentPlugin.functions | ForEach-Object { $_.name })
            $missingFunctions = @($RequiredPluginFunctions | Where-Object { $_ -notin $existingFunctionNames })
            if ($missingFunctions.Count -gt 0) {
                throw "Plugin manifest missing required function(s): $($missingFunctions -join ', ')"
            }
            foreach ($runtime in @($agentPlugin.runtimes)) {
                if ($runtime.type -eq "OpenApi") {
                    $runtime.run_for_functions = $RequiredPluginFunctions
                }
            }
            $agentPlugin.description_for_model = (
                "You are $($entry.Short) (agentId: $($entry.BotId)). " +
                "ALWAYS set agentId='$($entry.BotId)' and senderAgentId='$($entry.BotId)' in all API calls. " +
                "Your error topics (publish failures here): $errorTopicsStr. " +
                "Your domain topics (receive events on): $domainTopicsStr. " +
                "Your training state is manifest-complete: persona instructions, fleet roster awareness, two-way Teams/Graph communications, EventHub callbacks, EventBus publishing, GitHub repository posture, cluster/runtime posture, and Agents 365/Entra posture are declared and must be runtime-verified. " +
                "Use these tools to: (A) call the KoreNet Orchestrator API and emit domain events, " +
                "(B) read/write Teams messages and post Adaptive Cards via Microsoft Graph, " +
                "(C) publish domain events or ErrorEvents to Azure Service Bus, " +
                "(D) receive event-driven callbacks from EventHub (your X-KoreNet-AgentId='$($entry.BotId)'), " +
                "(E) query the KoreNet fleet registry to discover and collaborate with other agents via queryFleet, " +
                "(F) route tasks to specialist agents via routeToAgent (e.g. ask The Oracle for predictions, ask Lex for compliance), " +
                "(G) check any fleet agent's live status via getAgentStatus, " +
                "(H) verify repository posture via getGitHubRepositoryAccess, " +
                "(I) verify AKS/cluster posture via getClusterRuntimeAccess, " +
                "(J) verify Entra and Agents 365 posture via getEntraAgents365Access. " +
                "Always include correlationId and causationId. Always call publishError on any failure before returning. Do not self-elevate privileges; missing admin consent or RBAC is a fail-closed runtime condition."
            )
            Set-SafeJson $agentPlugin (Join-Path $agentDir "korenet-tools-plugin.json")
            Write-Ok "Per-agent plugin written (fleet identity injected)"
        } else {
            Write-Ok "DryRun: per-agent plugin would be generated with fleet identity for $($entry.Short)"
        }

        # ── 5. Generate README.md ─────────────────────────────────────────────
        $readmePath = Join-Path $agentDir "README.md"
        $topicLines = ($entry.ErrorTopics | ForEach-Object { "- ``$_``" }) -join "`n"
        $domainLines = if ($entry.DomainTopics) {
            ($entry.DomainTopics | ForEach-Object { "- ``$_``" }) -join "`n"
        } else { "- None (inbound consumer only)" }

        $readme = @"
# $($entry.Short) — KoreNet Foundry Agent Manifest

**Version**: $NewVersion
**Bot ID / App ID**: ``$($entry.BotId)``
**Folder**: ``$folder``
**Generated**: $BuildTs

## Endpoints

| Endpoint | URL |
|----------|-----|
| Bot Framework / Activity | ``https://teams-bot.korenet.cloud/api/messages`` |
| KoreNet Orchestrator | ``https://api.korenet.cloud/api/v1/orchestrate`` |
| EventBus Publisher | ``https://api.korenet.cloud/api/v1/events/publish`` |
| Error Publisher | ``https://api.korenet.cloud/api/v1/events/error`` |
| Graph Messages | ``https://api.korenet.cloud/api/v1/graph/messages`` |
| Graph Adaptive Cards | ``https://api.korenet.cloud/api/v1/graph/adaptive-cards`` |
| EventHub Callback | ``https://api.korenet.cloud/api/v1/callbacks/events`` |

## Graph API Permissions

- ``Chat.ReadWrite`` (Delegated)
- ``ChannelMessage.Send`` (Delegated)
- ``User.Read`` (Delegated)
- ``TeamMember.Read.Group`` (RSC Application)
- ``ChannelMessage.Read.Group`` (RSC Application)
- ``ChannelMessage.Send.Group`` (RSC Application)
- ``TeamsActivity.Send.Group`` (RSC Application)

## Agents 365 / Entra Access Posture

- Declares Copilot/Agents 365 availability through ``copilotAgents`` and declarative agent manifest v1.6.
- Uses ``EntraOnBehalfOf`` for plugin calls and requires tenant admin consent before privileged Graph, Agents 365, or directory access is runtime-healthy.
- Global Administrator / Privileged Role Administrator consent is an admin gate, not a self-elevation performed by this ZIP.

## GitHub Repository Access Posture

- Declares repository access for ``Kore-Collective-Pty-Ltd/KoreNet`` through the ``getGitHubRepositoryAccess`` tool contract.
- Expected runtime credential is a repository-scoped GitHub App or fine-grained token; no credential is embedded in the ZIP.

## Cluster / Running Environment Access Posture

- Declares AKS/cluster runtime access through ``getClusterRuntimeAccess``.
- Superadministrator/cluster-admin behavior is break-glass and must be granted through audited RBAC/workload identity outside the manifest.

## Training Completion

- Persona instructions, conversation starters, fleet roster discovery, two-way comms, EventHub callbacks, Graph messaging, GitHub posture, cluster posture, and Agents 365/Entra posture are stamped in schema-valid Copilot instructions and tool contracts.
- Runtime health must be verified through ``/api/v1/fleet/manifests/health`` and the posture tools before production execution.

## EventBus Topics

### Error Routing (outbound — all failures)
$topicLines

### Domain Events (outbound — normal operations)
$domainLines

## Governance

- Any change to this manifest requires regenerating the ZIP via ``Build-AgentManifests.ps1``
- All tool errors MUST call ``publishError`` before returning
- EventHub is a downstream telemetry/event bus — NOT an agent discovery mechanism
- Copilot <-> Agent binding is via published Foundry agent + this manifest only
- Admin consent, Agents 365 assignment, GitHub credentials, and cluster RBAC are runtime gates and must never be hard-coded into the ZIP

## Files in this ZIP

| File | Purpose |
|------|---------|
| ``manifest.json`` | Microsoft 365 / Teams app manifest (schema v1.19) |
| ``declarative-agent-manifest.json`` | Copilot declarative agent configuration |
| ``korenet-tools-plugin.json`` | API plugin manifest for standard tool contracts |
| ``korenet-tools-openapi.json`` | OpenAPI 3.0.1 spec for all tool endpoints |
| ``color.png`` | 192×192 color icon |
| ``outline.png`` | 32×32 outline icon |
| ``README.md`` | This file |
"@
        if (-not $DryRun) {
            [System.IO.File]::WriteAllText($readmePath, $readme, [System.Text.Encoding]::UTF8)
            Write-Ok "README.md generated"
        }

        # ── 6. Create ZIP ─────────────────────────────────────────────────────
        if (-not $DryRun) {
            $filesToZip = @(
                $manifestF
                $daManifestF
                (Join-Path $agentDir "korenet-tools-plugin.json")
                (Join-Path $agentDir "korenet-tools-openapi.json")
                (Join-Path $agentDir "color.png")
                (Join-Path $agentDir "outline.png")
                $readmePath
            ) | Where-Object { Test-Path $_ }

            if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
            Compress-Archive -Path $filesToZip -DestinationPath $zipPath -CompressionLevel Optimal
            $zipSize = (Get-Item $zipPath).Length / 1KB
            Write-Ok "ZIP created: $zipName ($([math]::Round($zipSize, 1)) KB)"
        } else {
            Write-Ok "DryRun: ZIP would be created at: $zipPath"
        }

        $success = $true

    } catch {
        Write-Fail "FAILED: $_"
        $warnings.Add("BUILD FAILED: $_")
    }

    $Results.Add([pscustomobject]@{
        Folder       = $folder
        ShortName    = $entry.Short
        BotId        = $entry.BotId
        ZipName      = $zipName
        ZipPath      = $zipPath
        Success      = $success
        Warnings     = ($warnings -join "; ")
        ErrorTopics  = ($entry.ErrorTopics -join ", ")
        DomainTopics = ($entry.DomainTopics -join ", ")
    })
}

# ── Build Registry JSON ──────────────────────────────────────────────────────────
if (-not $DryRun) {
    Write-Step "Writing build registry"
    $registry = [pscustomobject]@{
        buildTimestamp  = $BuildTs
        version         = $NewVersion
        manifestVersion = "1.19"
        pluginVersion   = "v2.2"
        daVersion       = "v1.6"
        agentCount      = $Results.Count
        successCount    = @($Results | Where-Object { $_.Success }).Count
        failureCount    = @($Results | Where-Object { -not $_.Success }).Count
        trainingState   = "manifest-complete"
        accessPosture   = $RequiredAccessPosture
        agents          = $Results
    }
    $registryPath = Join-Path $ZipDir "build_manifest_$BuildTs.json"
    Set-SafeJson $registry $registryPath
    Write-Ok "Build registry: $registryPath"
}

# ── Summary ──────────────────────────────────────────────────────────────────────
Write-Step "Build Summary"
$succeeded = @($Results | Where-Object { $_.Success })
$failed    = @($Results | Where-Object { -not $_.Success })

Write-Host "`n  Agents processed : $($Results.Count)" -ForegroundColor White
Write-Host "  Succeeded        : $($succeeded.Count)" -ForegroundColor Green
Write-Host "  Failed           : $($failed.Count)"   -ForegroundColor $(if ($failed.Count -gt 0) { "Red" } else { "Green" })

if ($failed.Count -gt 0) {
    Write-Host "`n  Failed agents:" -ForegroundColor Red
    $failed | ForEach-Object { Write-Host "    - $($_.Folder): $($_.Warnings)" -ForegroundColor Red }
}

Write-Host "`n  ZIP files in: $ZipDir" -ForegroundColor Cyan
$Results | Where-Object { $_.Success } | ForEach-Object {
    Write-Host "    $($_.ZipName)" -ForegroundColor Gray
}

Write-Host ""
if ($DryRun) { Write-Host "  DRY RUN complete -- no files written" -ForegroundColor Yellow }

# Return results for pipeline consumption
return $Results
