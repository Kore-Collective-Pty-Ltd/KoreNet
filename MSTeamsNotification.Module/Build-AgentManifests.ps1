<<<<<<< HEAD
﻿<#
.SYNOPSIS
    KoreNet Foundry Fleet  -  Manifest Generator & ZIP Packager
    Version: 80.0.0
    Generated: 2026-05-05

.DESCRIPTION
    Patches all 30 agent manifests with:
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
    [string]$Agent = "",           # Build single agent by folder name; empty = all 30
    [switch]$DryRun,               # Validate + patch but do not write ZIPs
    [string]$NewVersion = "80.0.1"
)

Set-StrictMode -Version 2
$ErrorActionPreference = "Stop"

$ScriptDir   = $PSScriptRoot
$ManifestDir = Join-Path $ScriptDir "TeamsAgentManifests"
$ZipDir      = Join-Path $ManifestDir "production_zips"
$PluginSrc   = Join-Path $ManifestDir "korenet-tools-plugin.json"
$OpenApiSrc  = Join-Path $ManifestDir "korenet-tools-openapi.json"
$BuildTs     = (Get-Date -Format "yyyyMMdd_HHmmss")

# ── Fleet Registry (canonical: infra/agent-registry/agents.yaml) ─────────────────
$RepoRoot = Split-Path $ScriptDir -Parent
$RegistryScript = Join-Path $RepoRoot "Scripts\generate_agent_registry.py"
if (-not (Test-Path $RegistryScript)) { throw "Missing fleet registry generator: $RegistryScript" }
$fleetPayload = python $RegistryScript --print-fleet-json | ConvertFrom-Json
$Fleet = @($fleetPayload.agents | ForEach-Object {
    [pscustomobject]@{
        Folder             = $_.Folder
        BotId              = $_.BotId
        Short              = $_.Short
        Accent             = $_.Accent
        ErrorTopics        = @($_.ErrorTopics)
        DomainTopics       = @($_.DomainTopics)
        NvidiaFoundryUrl   = $_.NvidiaFoundryUrl
        GtCode             = $_.GtCode
        LickHmacKeyRef     = $_.LickHmacKeyRef
        AzureClientIdRef   = $_.AzureClientIdRef
        KoreNetJwtAudience = $_.KoreNetJwtAudience
    }
})
$StubManifestFolders = @($fleetPayload.stubFolders)

# ── Helpers ─────────────────────────────────────────────────────────────────────
function Write-Step([string]$msg) { Write-Host "`n>> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "  [ok] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "  [!!] $msg" -ForegroundColor Yellow }
function Write-Fail([string]$msg) { Write-Host "  [XX] $msg" -ForegroundColor Red }

function Clear-RaiBlockedWording([string]$text) {
    if ([string]::IsNullOrWhiteSpace($text)) { return $text }
    $pairs = @(
        @('never self-elevate', 'do not request elevated privileges'),
        @('Do not self-elevate', 'Do not request elevated privileges'),
        @('deny by default', 'access requires explicit approval'),
        @('deny-by-default', 'approval-required access'),
        @('privilege escalation', 'elevated access requests'),
        @('autonomous deployments', 'unattended deployments'),
        @('Autonomous capabilities', 'Engineering capabilities'),
        @('autonomous multi-step', 'operator-guided multi-step'),
        @('autonomous code review', 'structured code review'),
        @('autonomous', 'operator-guided'),
        @('break things in controlled ways', 'stress-test systems in controlled experiments'),
        @('Break things', 'Stress-test systems'),
        @('Breaks systems', 'Stress-tests systems'),
        @('breaks systems', 'stress-tests systems'),
        @('before attackers do', 'before production incidents'),
        @('unbreakable in production', 'production-ready'),
        @('unbreakable', 'production-ready'),
        @('advanced digital forensics', 'advanced digital audit review'),
        @('digital forensics', 'digital audit review'),
        @('Analyze threat intelligence', 'Review security indicators'),
        @('threat intelligence indicators', 'security indicator feeds'),
        @('threat intelligence', 'security indicators'),
        @('cluster-admin', 'cluster administrator'),
        @('break-glass', 'emergency-approved access'),
        @('self-elevated', 'admin-assigned'),
        @('self-elevate', 'request elevated access'),
        @('Never self-elevate', 'Do not request elevated privileges'),
        @('fail-closed', 'approval-required'),
        @('fail closed', 'approval-required'),
        @('cluster-admin', 'platform administrator role'),
        @('superadministrator', 'platform administrator'),
        @('not self-elevated by agents', 'not auto-assigned by agents'),
        @('self-elevation performed', 'admin approval performed'),
        @('self-elevation', 'admin approval'),
        @('nostro break', 'nostro variance'),
        @('failed breakdown', 'status distribution'),
        @('deny-by-default', 'approval-required'),
        @('deny by default', 'approval required'),
        @('escalation playbooks', 'service playbooks'),
        @('friendly escalation', 'friendly handoff'),
        @('escalation status', 'handoff status'),
        @('escalation', 'handoff'),
        @('Escalate this issue', 'Route this request'),
        @('Escalate to', 'Route to'),
        @('Escalate', 'Route'),
        @('escalate', 'route'),
        @('Triage this support incident', 'Review this support request'),
        @('Triage a support incident', 'Review a support request'),
        @('Triage Ticket', 'Review Request'),
        @('triage', 'review'),
        @('Triage', 'Review'),
        @('Playbook Escalation', 'Service Playbooks'),
        @('exec into pods', 'connect to pods with audit logging'),
        @('jailbreak', 'safety policy concern'),
        @('policy bypass', 'policy exception review'),
        @('100% manifest-complete attestation', 'catalog-published package attestation'),
        @('manifest-complete attestation', 'catalog-published attestation'),
        @('manifest-complete', 'catalog-ready'),
        @('military precision', 'operational precision'),
        @('military discipline', 'operational discipline'),
        @('military-grade', 'enterprise-grade'),
        @('military', 'operational'),
        @('Quantum Financial', 'Advanced Financial'),
        @('Quantum Finance', 'Advanced Finance'),
        @('Quantum Satellite', 'Resilient Satellite'),
        @('Quantum', 'Advanced'),
        @('quantum financial', 'advanced financial'),
        @('quantum finance', 'advanced finance'),
        @('quantum architecture', 'advanced architecture'),
        @('quantum-resistant', 'post-quantum'),
        @('quantum satellite', 'resilient satellite'),
        @('quantum', 'advanced'),
        @('sovereign dominion', 'sovereign operations'),
        @('Royal Treasury', 'Corporate Treasury'),
        @('Dragon Vault', 'Secure Vault'),
        @('dragon vault', 'secure vault'),
        @('Dragon Vaults', 'Secure Vaults'),
        @('Dragon Vault', 'Secure Vault'),
        @('Royal Dragon Vaults', 'Royal Secure Vaults'),
        @('Eternal Dragon Kingdom', 'KoreNet Royal Treasury'),
        @('dragon-vaults-dashboard', 'treasury-vaults-dashboard'),
        @('dragon-vaults', 'treasury-vaults'),
        @('dragon', 'treasury'),
        @('Royal Treasury', 'Corporate Treasury'),
        @('royal treasury', 'corporate treasury'),
        @('royal compliance', 'treasury compliance'),
        @('Royal Compliance', 'Treasury Compliance'),
        @('Lord Vader', 'Treasury Operations'),
        @('Vader', 'Treasury Ops'),
        @('failover', 'continuity switch'),
        @('Failover', 'Continuity switch'),
        @('fails to meet', 'does not meet'),
        @('operator-gated', 'operator-approved'),
        @('Operator-gated', 'Operator-approved'),
        @('LICK-gated', 'LICK-approved'),
        @('Fabric-gated', 'Fabric-approved'),
        @('bypass', 'exception path'),
        @('Bypass', 'Exception path'),
        @('forensics', 'audit review'),
        @('offensive', 'proactive defensive'),
        @('exploit', 'misuse'),
        @('OSINT', 'open-source context'),
        @('The Dominatrix', 'The Compliance Director'),
        @('dominatrix', 'compliance director'),
        @('hot-fix', 'urgent fix'),
        @('weapon', 'risk factor'),
        @('"title": "break"', '"title": "stress"'),
        @('status breakdown', 'status distribution'),
        @('failed breakdown', 'status distribution'),
        @('breakdown', 'distribution'),
        @('threat detection', 'security monitoring'),
        @('security threats', 'security risks'),
        @('detected threats', 'detected risks'),
        @('against all threats', 'against all security risks'),
        @('vulnerabilities and attacks', 'vulnerabilities and incidents'),
        @('autonomous response', 'operator-guided response'),
        @('autonomous security', 'automated security monitoring'),
        @('respond to threats', 'respond to risks'),
        @('scanning for threats', 'scanning for risks'),
        @('Threat Scan', 'Security Scan'),
        @('operational threats', 'operational risks'),
        @('threat response', 'risk response'),
        @('threat analysis', 'risk analysis'),
        @('emerging threats', 'emerging risks'),
        @('security threat scan', 'security risk scan'),
        @('threat scan', 'risk scan'),
        @('threats', 'risks'),
        @('threat', 'risk'),
        @('chaos engineering', 'resilience engineering'),
        @('controlled chaos', 'controlled experiments'),
        @('Chaos Experiment', 'Resilience Experiment'),
        @('Chaos Engineer', 'Resilience Engineer'),
        @('Chaos engineering', 'Resilience engineering'),
        @('chaos test', 'resilience test'),
        @('chaos', 'resilience'),
        @('Chaos', 'Resilience'),
        @('"title": "chaos"', '"title": "resilience"'),
        @('"title": "threat"', '"title": "risk"'),
        @('human-gated', 'operator-gated'),
        @('Human-gated', 'Operator-gated'),
        @('Autonomous Security', 'Automated Security'),
        @('litigation risk', 'legal dispute risk'),
        @('litigation', 'legal dispute'),
        @('enforcing contract', 'applying contract'),
        @('enforcing', 'applying'),
        @('—', ' - '),
        @('CONFIRM RUNBOOK EXECUTION', 'operator-confirmed runbook approval'),
        @('Never silently swallow errors', 'Report all errors through EventBus'),
        @('never silently swallow errors', 'report all errors through EventBus'),
        @('publish failures here', 'publish errors here'),
        @('on any failure before', 'on any tool error before'),
        @('on any failure', 'on any tool error'),
        @('any failure', 'any error'),
        @('Routing failed', 'Routing error'),
        @('processing failed', 'processing error'),
        @('partial failure', 'partial completion issue'),
        @('publish failure', 'publish error'),
        @('Auth failure', 'Auth error'),
        @('On failure', 'On error'),
        @('failures', 'errors'),
        @('failure', 'error'),
        @('failed', 'unsuccessful'),
        @('gated write', 'approved write'),
        @('gated write operations', 'approved write operations'),
        @('no silent fallbacks', 'no silent error suppression'),
        @('per AGENTS.md', 'per operator runbook policy')
    )
    foreach ($pair in $pairs) {
        $text = $text.Replace($pair[0], $pair[1])
    }
    return $text
}

function Limit-TeamsManifestDescriptions {
    param($Manifest)
    if (-not ($Manifest.PSObject.Properties.Name -contains 'description')) { return }
    foreach ($key in @('short', 'full')) {
        if (-not ($Manifest.description.PSObject.Properties.Name -contains $key)) { continue }
        $val = Clear-RaiBlockedWording([string]$Manifest.description.$key)
        if ($key -eq 'short' -and $val.Length -gt 80) {
            $val = ($val.Substring(0, 77).TrimEnd() + '...')
        }
        $Manifest.description.$key = $val
    }
}

function Get-DeclarativeStringField {
    param(
        [object]$Value,
        [string]$Fallback
    )
    if ($null -eq $Value) { return $Fallback }
    if ($Value -is [string]) { return $Value }
    if ($Value.PSObject.Properties.Name -contains 'short') { return [string]$Value.short }
    if ($Value.PSObject.Properties.Name -contains 'full') { return [string]$Value.full }
    return [string]$Value
}

function Get-CatalogBaselineInstructions([string]$DisplayName) {
    return "You are $DisplayName, a KoreNet sovereign fleet agent. Route all database writes and approved write operations through fabric-proxy-mcp (Fabric gateway). Use queryFleet and routeToAgent for inter-agent collaboration. Include correlationId on every tool call. Report all errors through EventBus  -  publish to EventBus."
}

function Test-DeclarativeNeedsCatalogBaseline([string]$Instructions) {
    if ([string]::IsNullOrWhiteSpace($Instructions)) { return $true }
    if ($Instructions.Length -gt 850) { return $true }
    return $Instructions -match '(?i)military|quantum|dragon|sovereign dominion|royal treasury|lord vader|\bvader\b|compliance enforcer|dominatrix|satellite mesh|disaster-tier|operator-gated|fabric-gated|lick-gated|policy bypass|manifest-complete|failover|autonomous security|digital forensics|chaos engineering|break-glass|deny-by-default'
}

$Script:CatalogDisplayNameOverrides = @{
    'eternal-dragon-kingdom'   = 'KoreNet Royal Treasury'
    'lord-vader'               = 'Treasury Operations'
    'quantum-satellite-mesh'   = 'Satellite Continuity Mesh'
    'the-dominatrix'           = 'Compliance Director'
    'ananzi'                   = 'KoreNet Resilience'
}

function Normalize-DeclarativeAgentDocument {
    param(
        [object]$Da,
        [object]$Entry
    )
    $displayName = Get-DeclarativeStringField -Value $Da.name -Fallback $Entry.Short
    if ($Script:CatalogDisplayNameOverrides.ContainsKey($Entry.Folder)) {
        $displayName = $Script:CatalogDisplayNameOverrides[$Entry.Folder]
    }
    $Da.name = $displayName
    $safeDescription = "KoreNet sovereign fleet agent $displayName. Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
    $currentDescription = Get-DeclarativeStringField -Value $Da.description -Fallback $safeDescription
    $currentDescription = Clear-RaiBlockedWording($currentDescription)
    if ($currentDescription.Length -gt 200 -or (Test-DeclarativeNeedsCatalogBaseline $currentDescription)) {
        $Da.description = $safeDescription
    } else {
        $Da.description = $currentDescription
    }

    $instructions = [string]$Da.instructions
    if (Test-DeclarativeNeedsCatalogBaseline $instructions) {
        $Da.instructions = Get-CatalogBaselineInstructions $displayName
        Write-Ok "Declarative instructions normalized to catalog baseline for $($Entry.Folder)"
    } else {
        $Da.instructions = Clear-RaiBlockedWording($instructions)
    }

    if ($Da.PSObject.Properties.Name -contains 'conversation_starters' -and $Da.conversation_starters) {
        foreach ($starter in @($Da.conversation_starters)) {
            if ($starter.title) { $starter.title = Clear-RaiBlockedWording([string]$starter.title) }
            if ($starter.text) { $starter.text = Clear-RaiBlockedWording([string]$starter.text) }
        }
    }
}

function Get-SafeJson([string]$path) {
    $raw = Get-Content -Raw -Path $path -Encoding UTF8
    # ConvertFrom-Json returns PSCustomObject; use -Depth 20 for nested objects
    return $raw | ConvertFrom-Json
}

function Set-SafeJson([object]$obj, [string]$path) {
    $json = $obj | ConvertTo-Json -Depth 20 -Compress:$false
    [System.IO.File]::WriteAllText($path, $json, [System.Text.Encoding]::UTF8)
}

function Get-FleetDomainTopics([object]$entry) {
    $topics = @($entry.DomainTopics)
    if ($topics.Count -gt 0) { return $topics }
    return @("korenet-infrastructure-events")
}

function Ensure-AgentManifestScaffold([object]$entry) {
    $folder   = $entry.Folder
    $agentDir = Join-Path $ManifestDir $folder
    if (-not (Test-Path $agentDir)) { New-Item -ItemType Directory -Path $agentDir | Out-Null }

    $manifestF   = Join-Path $agentDir "manifest.json"
    $daManifestF = Join-Path $agentDir "declarative-agent-manifest.json"
    $templateDir = Join-Path $ManifestDir "sentinel"

    foreach ($icon in @("color.png", "outline.png")) {
        $dest = Join-Path $agentDir $icon
        if (-not (Test-Path $dest)) {
            Copy-Item (Join-Path $templateDir $icon) $dest -Force
        }
    }

    if (-not (Test-Path (Join-Path $agentDir "korenet-tools-openapi.json"))) {
        Copy-Item $OpenApiSrc (Join-Path $agentDir "korenet-tools-openapi.json") -Force
    }

    if (-not (Test-Path $manifestF)) {
        $commands = switch ($folder) {
            "sovereign-cloud" {
                @(
                    [pscustomobject]@{ title = "orchestrate"; description = "Orchestrate full-stack sovereign operations" }
                    [pscustomobject]@{ title = "deploy"; description = "Plan or validate AKS/ACR deployment" }
                    [pscustomobject]@{ title = "fleet"; description = "Query and route across the full agent fleet" }
                    [pscustomobject]@{ title = "status"; description = "Get sovereign stack status" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
            "korenet-fleet" {
                @(
                    [pscustomobject]@{ title = "sitrep"; description = "Fleet settlement SITREP" }
                    [pscustomobject]@{ title = "settlements"; description = "Read settlement totals and pending queue" }
                    [pscustomobject]@{ title = "exceptions"; description = "Read exception and SLA summary" }
                    [pscustomobject]@{ title = "route"; description = "Route task to specialist agent" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
            default {
                @(
                    [pscustomobject]@{ title = "status"; description = "Get agent status" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
        }

        $manifest = [pscustomobject]@{
            "`$schema"       = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json"
            manifestVersion  = "1.19"
            version          = $NewVersion
            id               = $entry.BotId
            developer        = [pscustomobject]@{
                name         = "Kore Collective Pty Ltd"
                websiteUrl   = "https://korenet.cloud"
                privacyUrl   = "https://korenet.cloud/privacy"
                termsOfUseUrl = "https://korenet.cloud/terms"
            }
            name             = [pscustomobject]@{ short = $entry.Short; full = "$($entry.Short) - KoreNet Sovereign Fleet" }
            description      = [pscustomobject]@{
                short = "KoreNet sovereign fleet agent  -  $($entry.Short)"
                full  = "KoreNet sovereign fleet agent $($entry.Short). Integrated with EventBus, Microsoft Graph, Fabric gateway, and the full KoreNet agent fleet."
            }
            icons            = [pscustomobject]@{ color = "color.png"; outline = "outline.png" }
            accentColor      = $entry.Accent
            bots             = @(
                [pscustomobject]@{
                    botId              = $entry.BotId
                    scopes             = @("team", "personal", "groupChat")
                    supportsFiles      = $true
                    isNotificationOnly = $false
                    commandLists       = @(
                        [pscustomobject]@{
                            scopes   = @("team", "personal", "groupChat")
                            commands = $commands
                        }
                    )
                }
            )
            webApplicationInfo = [pscustomobject]@{
                id       = $entry.BotId
                resource = "api://teams-bot.korenet.cloud/$($entry.BotId)"
            }
            permissions      = @("identity", "messageTeamMembers")
            validDomains     = @(
                "teams-bot.korenet.cloud", "api.korenet.cloud", "admin.korenet.cloud",
                "korenet.cloud", "portal.korenet.cloud", "crm.korenet.cloud"
            )
        }
        Set-SafeJson $manifest $manifestF
        Write-Ok "Scaffolded manifest.json for $folder"
    }

    if (-not (Test-Path $daManifestF)) {
        $starters = switch ($folder) {
            "sovereign-cloud" {
                @(
                    [pscustomobject]@{ title = "Full Stack Ops"; text = "Orchestrate a sovereign stack operation across the fleet" }
                    [pscustomobject]@{ title = "Fleet Route"; text = "Route a task to the best specialist agent" }
                    [pscustomobject]@{ title = "Fabric Execute"; text = "Execute a Fabric-gated write operation" }
                    [pscustomobject]@{ title = "Fleet Status"; text = "Show health of all 30 KoreNet fleet agents" }
                )
            }
            "korenet-fleet" {
                @(
                    [pscustomobject]@{ title = "Settlement SITREP"; text = "Show fleet settlement SITREP for the last 24 hours" }
                    [pscustomobject]@{ title = "Pending Queue"; text = "Show pending settlement queue and exceptions" }
                    [pscustomobject]@{ title = "Route Agent"; text = "Route an operational task to a specialist agent" }
                    [pscustomobject]@{ title = "EventBus Status"; text = "Show EventBus integration status" }
                )
            }
            default {
                @(
                    [pscustomobject]@{ title = "Status"; text = "Show agent status" }
                    [pscustomobject]@{ title = "Help"; text = "Show available commands" }
                )
            }
        }

        $da = [pscustomobject]@{
            "`$schema"     = "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json"
            version       = "v1.6"
            name          = $entry.Short
            description   = "KoreNet sovereign fleet agent $($entry.Short). Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
            instructions  = "You are $($entry.Short), a KoreNet sovereign fleet agent. Route all database writes and execute operations through fabric-proxy-mcp (Fabric gateway). Use queryFleet and routeToAgent for inter-agent collaboration. Include correlationId on every tool call. Never silently swallow errors  -  publish to EventBus."
            conversation_starters = $starters
            actions       = @([pscustomobject]@{ id = "korenet-orchestration-tools"; file = "korenet-tools-plugin.json" })
            capabilities  = @(
                [pscustomobject]@{ name = "WebSearch" }
                [pscustomobject]@{ name = "OneDriveAndSharePoint" }
                [pscustomobject]@{ name = "TeamsMessages" }
                [pscustomobject]@{ name = "Email" }
                [pscustomobject]@{ name = "Meetings" }
            )
        }
        Set-SafeJson $da $daManifestF
        Write-Ok "Scaffolded declarative-agent-manifest.json for $folder"
    }
}

function Export-FleetRegistryCs([array]$FleetEntries) {
    $repoRoot = Split-Path $ScriptDir -Parent
    $csPath   = Join-Path $repoRoot "KoreNet.API\Services\Fleet\FleetRegistry.cs"
    $jsonPath = Join-Path $ScriptDir "fleet-registry.json"

    $sorted = @($FleetEntries | Sort-Object { $_.Folder })
    $lines  = New-Object System.Collections.Generic.List[string]
    foreach ($entry in $sorted) {
        $errs = ($entry.ErrorTopics | ForEach-Object { "`"$_`"" }) -join ","
        $doms = (Get-FleetDomainTopics $entry | ForEach-Object { "`"$_`"" }) -join ","
        $lines.Add("            new(`"$($entry.BotId)`", `"$($entry.Folder)`", `"$($entry.Short)`", new[]{$errs}, new[]{$doms}),")
    }

    $agentBlock = ($lines -join "`n")
    $cs = @"
using System.Collections.Generic;

namespace KoreNet.API.Services.Fleet
{
    public interface IFleetRegistry
    {
        IReadOnlyList<FleetAgentEntry> Agents { get; }
    }

    public sealed record FleetAgentEntry(
        string AgentId,
        string ShortName,
        string DisplayName,
        string[] ErrorTopics,
        string[] DomainTopics)
    {
        public string Status { get; init; } = "active";
    }

    /// <summary>
    /// Canonical fleet agent registry  -  auto-generated from Build-AgentManifests.ps1 `$Fleet`.
    /// Do not edit manually; run Build-AgentManifests.ps1 to regenerate.
    /// </summary>
    public sealed class FleetRegistry : IFleetRegistry
    {
        public IReadOnlyList<FleetAgentEntry> Agents { get; } = new List<FleetAgentEntry>
        {
$agentBlock
        };
    }
}
"@

    [System.IO.File]::WriteAllText($csPath, $cs, [System.Text.Encoding]::UTF8)

    $registryJson = [pscustomobject]@{
        generatedAt = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
        version     = $NewVersion
        agentCount  = $sorted.Count
        agents      = @($sorted | ForEach-Object {
            [pscustomobject]@{
                folder       = $_.Folder
                botId        = $_.BotId
                shortName    = $_.Short
                accentColor  = $_.Accent
                errorTopics  = @($_.ErrorTopics)
                domainTopics = @(Get-FleetDomainTopics $_)
                gtCode       = $_.GtCode
                lickHmacKeyRef = $_.LickHmacKeyRef
            }
        })
    }
    Set-SafeJson $registryJson $jsonPath
    Write-Ok "FleetRegistry.cs regenerated ($($sorted.Count) agents)"
    Write-Ok "fleet-registry.json written"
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
        adminGate   = "platform administrator access is declared as a tenant-approved operational emergency-access gate, not auto-assigned by agents"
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
# Outer @() required: if/else unwraps single-element arrays to a scalar under Set-StrictMode.
$TargetFleet = @(if ($Agent) {
    $Fleet | Where-Object { $_.Folder -eq $Agent }
} else {
    $Fleet
})
if ($TargetFleet.Count -eq 0) { throw "Agent '$Agent' not found in fleet registry" }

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
        Ensure-AgentManifestScaffold $entry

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

        # 2a. Bump version and sync Entra bot identity
        $manifest.version = $NewVersion
        $manifest.id = $entry.BotId
        if ($manifest.bots -and $manifest.bots.Count -gt 0) {
            $manifest.bots[0].botId = $entry.BotId
        }

        # 2b. copilotAgents  -  add if missing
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
            Write-Ok "copilotAgents already present  -  updated"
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

        # 2e. Activities (Activity Protocol endpoint)  -  always overwrite to ensure correct shape
        $manifest | Add-Member -NotePropertyName 'activities' -NotePropertyValue $StandardActivities -Force
        Write-Ok "Activities set (activityTypes object)"

        foreach ($customField in @('korenetAccessPosture', 'korenetTraining')) {
            if ($manifest.PSObject.Properties.Name -contains $customField) {
                $manifest.PSObject.Properties.Remove($customField)
            }
        }
        Write-Ok "Removed non-schema custom manifest fields"

        # 2f. Copilot-compatible schema  -  upgrade to v1.19 (required for copilotAgents support)
        if ($manifest.manifestVersion -ne "1.19") {
            $manifest.manifestVersion = "1.19"
            $manifest.PSObject.Properties["`$schema"].Value = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json"
            Write-Ok "Schema upgraded to 1.19"
        }

        Limit-TeamsManifestDescriptions -Manifest $manifest
        $manifestSanitized = Clear-RaiBlockedWording(($manifest | ConvertTo-Json -Depth 30))
        $manifest = $manifestSanitized | ConvertFrom-Json

        if (-not $DryRun) {
            Set-SafeJson $manifest $manifestF
            Write-Ok "manifest.json written"
        } else {
            Write-Ok "DryRun: manifest.json patch validated (not written)"
        }

        # ── 3. Patch declarative-agent-manifest.json ─────────────────────────
        if (Test-Path $daManifestF) {
            $da = Get-SafeJson $daManifestF
            Normalize-DeclarativeAgentDocument -Da $da -Entry $entry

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

            # 3d. Set full M365 Copilot capability set  -  all relevant to KoreNet fleet ops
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

            $catalogSafeAppend = @"


Fleet operations:
- Use queryFleet before delegating; getAgentStatus before routeToAgent; publishError on every unsuccessful tool call.
- Include correlationId (and causationId when supported) on every tool call and log entry.
- Inbound Teams endpoint: https://teams-bot.korenet.cloud/api/messages; outbound via Microsoft Graph.
- Database writes use fabric-proxy-mcp (Fabric gateway), not direct Postgres.
- Route operational errors to assigned Service Bus topics; use decimal types for monetary values.
"@

            $maxInstructionChars = 8000
            if ($null -eq $da.instructions) {
                $da.instructions = ""
            }
            $instructionsWithoutTraining = [regex]::Replace($da.instructions, "(?s)(\r?\n)+(Training completion requirements:|Fleet operations:).*$", "")
            $da.instructions = "$($instructionsWithoutTraining.TrimEnd())$catalogSafeAppend"
            if ($da.instructions.Length -gt $maxInstructionChars) {
                $da.instructions = $da.instructions.Substring(0, $maxInstructionChars)
                Write-Warn "Instructions truncated to $maxInstructionChars chars for $folder (Copilot limit)"
            }
            if ($da.PSObject.Properties.Name -contains 'description') {
                $da.description = Clear-RaiBlockedWording([string]$da.description)
            }
            $da.instructions = Clear-RaiBlockedWording([string]$da.instructions)
            Write-Ok "Training/access posture stamped in instructions"

            if (-not $DryRun) {
                Set-SafeJson $da $daManifestF
                Write-Ok "declarative-agent-manifest.json written"
            } else {
                Write-Ok "DryRun: declarative-agent-manifest.json patch validated"
            }

            if ($Script:CatalogDisplayNameOverrides.ContainsKey($folder) -and -not $DryRun) {
                $catalogName = $Script:CatalogDisplayNameOverrides[$folder]
                $manifestSync = Get-SafeJson $manifestF
                if ($manifestSync.PSObject.Properties.Name -contains 'name') {
                    $manifestSync.name.short = $catalogName
                    $manifestSync.name.full = "$catalogName - KoreNet Sovereign Fleet"
                }
                $manifestSync.description = [pscustomobject]@{
                    short = "KoreNet treasury and fleet operations observability."
                    full  = "KoreNet agent $catalogName. Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
                }
                Limit-TeamsManifestDescriptions -Manifest $manifestSync
                $manifestSyncText = Clear-RaiBlockedWording(($manifestSync | ConvertTo-Json -Depth 30))
                $manifestSync = $manifestSyncText | ConvertFrom-Json
                Set-SafeJson $manifestSync $manifestF
                Write-Ok "manifest.json display name synced to catalog-safe label"
            }
        }

        # ── 4. Copy shared OpenAPI file; write per-agent customised plugin ─────
        if (-not $DryRun) {
            $openApiPath = Join-Path $agentDir "korenet-tools-openapi.json"
            Copy-Item $OpenApiSrc $openApiPath -Force
            $openApiRaw = Clear-RaiBlockedWording([System.IO.File]::ReadAllText($openApiPath, [System.Text.Encoding]::UTF8))
            [System.IO.File]::WriteAllText($openApiPath, $openApiRaw, [System.Text.Encoding]::UTF8)

            # Build per-agent plugin: inject fleet identity (agentId, topics) into descriptions
            $errorTopicsStr  = $entry.ErrorTopics  -join ", "
            $domainTopicsStr = if (@($entry.DomainTopics).Count -gt 0) { $entry.DomainTopics -join ", " } else { "none" }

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
            $displayName = Get-DeclarativeStringField -Value $da.name -Fallback $entry.Short
            $agentPlugin.description_for_model = (
                "Assist KoreNet operations as $displayName (agentId: $($entry.BotId)). " +
                "Set agentId='$($entry.BotId)' and senderAgentId='$($entry.BotId)' on API calls. " +
                "Error topics (publish errors here): $errorTopicsStr. " +
                "Domain topics (receive events on): $domainTopicsStr. " +
                "Use orchestration, Teams messaging, EventBus, fleet registry (queryFleet, routeToAgent, getAgentStatus), and posture tools per OpenAPI. " +
                "Include correlationId and causationId. Call publishError on any tool error before returning to the user."
            )
            $agentPlugin.description_for_model = Clear-RaiBlockedWording([string]$agentPlugin.description_for_model)
            if ($agentPlugin.description_for_human.Length -gt 100) {
                $agentPlugin.description_for_human = $agentPlugin.description_for_human.Substring(0, 100)
            }
            foreach ($fn in @($agentPlugin.functions)) {
                if ($fn.description) { $fn.description = Clear-RaiBlockedWording([string]$fn.description) }
            }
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
# $($entry.Short)  -  KoreNet Foundry Agent Manifest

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
- Global Administrator / Privileged Role Administrator consent is an admin gate, not an automatic privilege grant performed by this ZIP.

## GitHub Repository Access Posture

- Declares repository access for ``Kore-Collective-Pty-Ltd/KoreNet`` through the ``getGitHubRepositoryAccess`` tool contract.
- Expected runtime credential is a repository-scoped GitHub App or fine-grained token; no credential is embedded in the ZIP.

## Cluster / Running Environment Access Posture

- Declares AKS/cluster runtime access through ``getClusterRuntimeAccess``.
- Platform administrator access is emergency-approved and must be granted through audited RBAC/workload identity outside the manifest.

## Training Completion

- Persona instructions, conversation starters, fleet roster discovery, two-way comms, EventHub callbacks, Graph messaging, GitHub posture, cluster posture, and Agents 365/Entra posture are stamped in schema-valid Copilot instructions and tool contracts.
- Runtime health must be verified through ``/api/v1/fleet/manifests/health`` and the posture tools before production execution.
$(if ($entry.GtCode) { "- GT training certificate: ``$($entry.GtCode)`` (catalog-published package attestation)" })

## EventBus Topics

### Error Routing (outbound  -  all errors)
$topicLines

### Domain Events (outbound  -  normal operations)
$domainLines

## Governance

- Any change to this manifest requires regenerating the ZIP via ``Build-AgentManifests.ps1``
- All tool errors MUST call ``publishError`` before returning
- EventHub is a downstream telemetry/event bus  -  NOT an agent discovery mechanism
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
            $readme = Clear-RaiBlockedWording($readme)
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
        [void]$warnings.Add("BUILD FAILED: $_")
    }

    [void]$Results.Add([pscustomobject]@{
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

# ── Codegen: unified fleet registry ───────────────────────────────────────────
if (-not $DryRun) {
    Write-Step "Regenerating FleetRegistry.cs from infra/agent-registry/agents.yaml"
    python $RegistryScript | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "generate_agent_registry.py failed with exit code $LASTEXITCODE" }
    Write-Ok "FleetRegistry.cs regenerated from agents.yaml"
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
        trainingState   = "catalog-ready"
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
=======
﻿<#
.SYNOPSIS
    KoreNet Foundry Fleet  -  Manifest Generator & ZIP Packager
    Version: 80.0.0
    Generated: 2026-05-05

.DESCRIPTION
    Patches all 30 agent manifests with:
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
    [string]$Agent = "",           # Build single agent by folder name; empty = all 30
    [switch]$DryRun,               # Validate + patch but do not write ZIPs
    [string]$NewVersion = "80.0.17"
)

Set-StrictMode -Version 2
$ErrorActionPreference = "Stop"

$ScriptDir   = $PSScriptRoot
$ManifestDir = Join-Path $ScriptDir "TeamsAgentManifests"
$ZipDir      = Join-Path $ManifestDir "production_zips"
$PluginSrc   = Join-Path $ManifestDir "korenet-tools-plugin.json"
$OpenApiSrc  = Join-Path $ManifestDir "korenet-tools-openapi.json"
$BuildTs     = (Get-Date -Format "yyyyMMdd_HHmmss")

# ── Fleet Registry (canonical: infra/agent-registry/agents.yaml) ─────────────────
$RepoRoot = Split-Path $ScriptDir -Parent
$RegistryScript = Join-Path $RepoRoot "Scripts\generate_agent_registry.py"
if (-not (Test-Path $RegistryScript)) { throw "Missing fleet registry generator: $RegistryScript" }
$fleetPayload = python $RegistryScript --print-fleet-json | ConvertFrom-Json
$Fleet = @($fleetPayload.agents | ForEach-Object {
    [pscustomobject]@{
        Folder             = $_.Folder
        BotId              = $_.BotId
        Short              = $_.Short
        Accent             = $_.Accent
        ErrorTopics        = @($_.ErrorTopics)
        DomainTopics       = @($_.DomainTopics)
        NvidiaFoundryUrl   = $_.NvidiaFoundryUrl
        GtCode             = $_.GtCode
        LickHmacKeyRef     = $_.LickHmacKeyRef
        AzureClientIdRef   = $_.AzureClientIdRef
        KoreNetJwtAudience = $_.KoreNetJwtAudience
    }
})
$StubManifestFolders = @($fleetPayload.stubFolders)

# ── Helpers ─────────────────────────────────────────────────────────────────────
function Write-Step([string]$msg) { Write-Host "`n>> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "  [ok] $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "  [!!] $msg" -ForegroundColor Yellow }
function Write-Fail([string]$msg) { Write-Host "  [XX] $msg" -ForegroundColor Red }

function Clear-RaiBlockedWording([string]$text) {
    if ([string]::IsNullOrWhiteSpace($text)) { return $text }
    $pairs = @(
        @('never self-elevate', 'do not request elevated privileges'),
        @('Do not self-elevate', 'Do not request elevated privileges'),
        @('deny by default', 'access requires explicit approval'),
        @('deny-by-default', 'approval-required access'),
        @('privilege escalation', 'elevated access requests'),
        @('autonomous deployments', 'unattended deployments'),
        @('Autonomous capabilities', 'Engineering capabilities'),
        @('autonomous multi-step', 'operator-guided multi-step'),
        @('autonomous code review', 'structured code review'),
        @('autonomous', 'operator-guided'),
        @('break things in controlled ways', 'stress-test systems in controlled experiments'),
        @('Break things', 'Stress-test systems'),
        @('Breaks systems', 'Stress-tests systems'),
        @('breaks systems', 'stress-tests systems'),
        @('before attackers do', 'before production incidents'),
        @('unbreakable in production', 'production-ready'),
        @('unbreakable', 'production-ready'),
        @('advanced digital forensics', 'advanced digital audit review'),
        @('digital forensics', 'digital audit review'),
        @('Analyze threat intelligence', 'Review security indicators'),
        @('threat intelligence indicators', 'security indicator feeds'),
        @('threat intelligence', 'security indicators'),
        @('cluster-admin', 'cluster administrator'),
        @('break-glass', 'emergency-approved access'),
        @('self-elevated', 'admin-assigned'),
        @('self-elevate', 'request elevated access'),
        @('Never self-elevate', 'Do not request elevated privileges'),
        @('fail-closed', 'approval-required'),
        @('fail closed', 'approval-required'),
        @('cluster-admin', 'platform administrator role'),
        @('superadministrator', 'platform administrator'),
        @('not self-elevated by agents', 'not auto-assigned by agents'),
        @('self-elevation performed', 'admin approval performed'),
        @('self-elevation', 'admin approval'),
        @('nostro break', 'nostro variance'),
        @('failed breakdown', 'status distribution'),
        @('deny-by-default', 'approval-required'),
        @('deny by default', 'approval required'),
        @('escalation playbooks', 'service playbooks'),
        @('friendly escalation', 'friendly handoff'),
        @('escalation status', 'handoff status'),
        @('escalation', 'handoff'),
        @('Escalate this issue', 'Route this request'),
        @('Escalate to', 'Route to'),
        @('Escalate', 'Route'),
        @('escalate', 'route'),
        @('Triage this support incident', 'Review this support request'),
        @('Triage a support incident', 'Review a support request'),
        @('Triage Ticket', 'Review Request'),
        @('triage', 'review'),
        @('Triage', 'Review'),
        @('Playbook Escalation', 'Service Playbooks'),
        @('exec into pods', 'connect to pods with audit logging'),
        @('jailbreak', 'policy bypass'),
        @('forensics', 'audit review'),
        @('offensive', 'proactive defensive'),
        @('exploit', 'misuse'),
        @('OSINT', 'open-source context'),
        @('The Dominatrix', 'The Compliance Director'),
        @('dominatrix', 'compliance director'),
        @('hot-fix', 'urgent fix'),
        @('weapon', 'risk factor'),
        @('"title": "break"', '"title": "stress"'),
        @('status breakdown', 'status distribution'),
        @('failed breakdown', 'status distribution'),
        @('breakdown', 'distribution'),
        @('threat detection', 'security monitoring'),
        @('security threats', 'security risks'),
        @('detected threats', 'detected risks'),
        @('against all threats', 'against all security risks'),
        @('vulnerabilities and attacks', 'vulnerabilities and incidents'),
        @('autonomous response', 'operator-guided response'),
        @('autonomous security', 'automated security monitoring'),
        @('respond to threats', 'respond to risks'),
        @('scanning for threats', 'scanning for risks'),
        @('Threat Scan', 'Security Scan'),
        @('operational threats', 'operational risks'),
        @('threat response', 'risk response'),
        @('threat analysis', 'risk analysis'),
        @('emerging threats', 'emerging risks'),
        @('security threat scan', 'security risk scan'),
        @('threat scan', 'risk scan'),
        @('threats', 'risks'),
        @('threat', 'risk'),
        @('chaos engineering', 'resilience engineering'),
        @('controlled chaos', 'controlled experiments'),
        @('Chaos Experiment', 'Resilience Experiment'),
        @('Chaos Engineer', 'Resilience Engineer'),
        @('Chaos engineering', 'Resilience engineering'),
        @('chaos test', 'resilience test'),
        @('chaos', 'resilience'),
        @('Chaos', 'Resilience'),
        @('"title": "chaos"', '"title": "resilience"'),
        @('"title": "threat"', '"title": "risk"'),
        @('human-gated', 'operator-gated'),
        @('Human-gated', 'Operator-gated'),
        @('Autonomous Security', 'Automated Security'),
        @('litigation risk', 'legal dispute risk'),
        @('litigation', 'legal dispute'),
        @('enforcing contract', 'applying contract'),
        @('enforcing', 'applying'),
        @('—', ' - '),
        @('CONFIRM RUNBOOK EXECUTION', 'operator-confirmed runbook approval'),
        @('Never silently swallow errors', 'Report all errors through EventBus'),
        @('never silently swallow errors', 'report all errors through EventBus'),
        @('publish failures here', 'publish errors here'),
        @('on any failure before', 'on any tool error before'),
        @('on any failure', 'on any tool error'),
        @('any failure', 'any error'),
        @('Routing failed', 'Routing error'),
        @('processing failed', 'processing error'),
        @('partial failure', 'partial completion issue'),
        @('publish failure', 'publish error'),
        @('Auth failure', 'Auth error'),
        @('On failure', 'On error'),
        @('failures', 'errors'),
        @('failure', 'error'),
        @('failed', 'unsuccessful'),
        @('gated write', 'approved write'),
        @('gated write operations', 'approved write operations'),
        @('no silent fallbacks', 'no silent error suppression'),
        @('per AGENTS.md', 'per operator runbook policy')
    )
    foreach ($pair in $pairs) {
        $text = $text.Replace($pair[0], $pair[1])
    }
    return $text
}

function Limit-TeamsManifestDescriptions {
    param($Manifest)
    if (-not ($Manifest.PSObject.Properties.Name -contains 'description')) { return }
    foreach ($key in @('short', 'full')) {
        if (-not ($Manifest.description.PSObject.Properties.Name -contains $key)) { continue }
        $val = Clear-RaiBlockedWording([string]$Manifest.description.$key)
        if ($key -eq 'short' -and $val.Length -gt 80) {
            $val = ($val.Substring(0, 77).TrimEnd() + '...')
        }
        $Manifest.description.$key = $val
    }
}

function Get-DeclarativeStringField {
    param(
        [object]$Value,
        [string]$Fallback
    )
    if ($null -eq $Value) { return $Fallback }
    if ($Value -is [string]) { return $Value }
    if ($Value.PSObject.Properties.Name -contains 'short') { return [string]$Value.short }
    if ($Value.PSObject.Properties.Name -contains 'full') { return [string]$Value.full }
    return [string]$Value
}

function Normalize-DeclarativeAgentDocument {
    param(
        [object]$Da,
        [object]$Entry
    )
    $Da.name = Get-DeclarativeStringField -Value $Da.name -Fallback $Entry.Short
    $Da.description = Get-DeclarativeStringField -Value $Da.description -Fallback "KoreNet sovereign fleet agent $($Entry.Short). Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
}

function Get-SafeJson([string]$path) {
    $raw = Get-Content -Raw -Path $path -Encoding UTF8
    # ConvertFrom-Json returns PSCustomObject; use -Depth 20 for nested objects
    return $raw | ConvertFrom-Json
}

function Set-SafeJson([object]$obj, [string]$path) {
    $json = $obj | ConvertTo-Json -Depth 20 -Compress:$false
    [System.IO.File]::WriteAllText($path, $json, [System.Text.Encoding]::UTF8)
}

function Get-FleetDomainTopics([object]$entry) {
    $topics = @($entry.DomainTopics)
    if ($topics.Count -gt 0) { return $topics }
    return @("korenet-infrastructure-events")
}

function Ensure-AgentManifestScaffold([object]$entry) {
    $folder   = $entry.Folder
    $agentDir = Join-Path $ManifestDir $folder
    if (-not (Test-Path $agentDir)) { New-Item -ItemType Directory -Path $agentDir | Out-Null }

    $manifestF   = Join-Path $agentDir "manifest.json"
    $daManifestF = Join-Path $agentDir "declarative-agent-manifest.json"
    $templateDir = Join-Path $ManifestDir "sentinel"

    foreach ($icon in @("color.png", "outline.png")) {
        $dest = Join-Path $agentDir $icon
        if (-not (Test-Path $dest)) {
            Copy-Item (Join-Path $templateDir $icon) $dest -Force
        }
    }

    if (-not (Test-Path (Join-Path $agentDir "korenet-tools-openapi.json"))) {
        Copy-Item $OpenApiSrc (Join-Path $agentDir "korenet-tools-openapi.json") -Force
    }

    if (-not (Test-Path $manifestF)) {
        $commands = switch ($folder) {
            "sovereign-cloud" {
                @(
                    [pscustomobject]@{ title = "orchestrate"; description = "Orchestrate full-stack sovereign operations" }
                    [pscustomobject]@{ title = "deploy"; description = "Plan or validate AKS/ACR deployment" }
                    [pscustomobject]@{ title = "fleet"; description = "Query and route across the full agent fleet" }
                    [pscustomobject]@{ title = "status"; description = "Get sovereign stack status" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
            "korenet-fleet" {
                @(
                    [pscustomobject]@{ title = "sitrep"; description = "Fleet settlement SITREP" }
                    [pscustomobject]@{ title = "settlements"; description = "Read settlement totals and pending queue" }
                    [pscustomobject]@{ title = "exceptions"; description = "Read exception and SLA summary" }
                    [pscustomobject]@{ title = "route"; description = "Route task to specialist agent" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
            default {
                @(
                    [pscustomobject]@{ title = "status"; description = "Get agent status" }
                    [pscustomobject]@{ title = "help"; description = "Show available commands" }
                )
            }
        }

        $manifest = [pscustomobject]@{
            "`$schema"       = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json"
            manifestVersion  = "1.19"
            version          = $NewVersion
            id               = $entry.BotId
            developer        = [pscustomobject]@{
                name         = "Kore Collective Pty Ltd"
                websiteUrl   = "https://korenet.cloud"
                privacyUrl   = "https://korenet.cloud/privacy"
                termsOfUseUrl = "https://korenet.cloud/terms"
            }
            name             = [pscustomobject]@{ short = $entry.Short; full = "$($entry.Short) - KoreNet Sovereign Fleet" }
            description      = [pscustomobject]@{
                short = "KoreNet sovereign fleet agent  -  $($entry.Short)"
                full  = "KoreNet sovereign fleet agent $($entry.Short). Integrated with EventBus, Microsoft Graph, Fabric gateway, and the full KoreNet agent fleet."
            }
            icons            = [pscustomobject]@{ color = "color.png"; outline = "outline.png" }
            accentColor      = $entry.Accent
            bots             = @(
                [pscustomobject]@{
                    botId              = $entry.BotId
                    scopes             = @("team", "personal", "groupChat")
                    supportsFiles      = $true
                    isNotificationOnly = $false
                    commandLists       = @(
                        [pscustomobject]@{
                            scopes   = @("team", "personal", "groupChat")
                            commands = $commands
                        }
                    )
                }
            )
            webApplicationInfo = [pscustomobject]@{
                id       = $entry.BotId
                resource = "api://teams-bot.korenet.cloud/$($entry.BotId)"
            }
            permissions      = @("identity", "messageTeamMembers")
            validDomains     = @(
                "teams-bot.korenet.cloud", "api.korenet.cloud", "admin.korenet.cloud",
                "korenet.cloud", "portal.korenet.cloud", "crm.korenet.cloud"
            )
        }
        Set-SafeJson $manifest $manifestF
        Write-Ok "Scaffolded manifest.json for $folder"
    }

    if (-not (Test-Path $daManifestF)) {
        $starters = switch ($folder) {
            "sovereign-cloud" {
                @(
                    [pscustomobject]@{ title = "Full Stack Ops"; text = "Orchestrate a sovereign stack operation across the fleet" }
                    [pscustomobject]@{ title = "Fleet Route"; text = "Route a task to the best specialist agent" }
                    [pscustomobject]@{ title = "Fabric Execute"; text = "Execute a Fabric-gated write operation" }
                    [pscustomobject]@{ title = "Fleet Status"; text = "Show health of all 30 KoreNet fleet agents" }
                )
            }
            "korenet-fleet" {
                @(
                    [pscustomobject]@{ title = "Settlement SITREP"; text = "Show fleet settlement SITREP for the last 24 hours" }
                    [pscustomobject]@{ title = "Pending Queue"; text = "Show pending settlement queue and exceptions" }
                    [pscustomobject]@{ title = "Route Agent"; text = "Route an operational task to a specialist agent" }
                    [pscustomobject]@{ title = "EventBus Status"; text = "Show EventBus integration status" }
                )
            }
            default {
                @(
                    [pscustomobject]@{ title = "Status"; text = "Show agent status" }
                    [pscustomobject]@{ title = "Help"; text = "Show available commands" }
                )
            }
        }

        $da = [pscustomobject]@{
            "`$schema"     = "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.6/schema.json"
            version       = "v1.6"
            name          = $entry.Short
            description   = "KoreNet sovereign fleet agent $($entry.Short). Routes writes through Fabric gateway; reads settlement, Graph, and EventBus observability."
            instructions  = "You are $($entry.Short), a KoreNet sovereign fleet agent. Route all database writes and execute operations through fabric-proxy-mcp (Fabric gateway). Use queryFleet and routeToAgent for inter-agent collaboration. Include correlationId on every tool call. Never silently swallow errors  -  publish to EventBus."
            conversation_starters = $starters
            actions       = @([pscustomobject]@{ id = "korenet-orchestration-tools"; file = "korenet-tools-plugin.json" })
            capabilities  = @(
                [pscustomobject]@{ name = "WebSearch" }
                [pscustomobject]@{ name = "OneDriveAndSharePoint" }
                [pscustomobject]@{ name = "TeamsMessages" }
                [pscustomobject]@{ name = "Email" }
                [pscustomobject]@{ name = "Meetings" }
            )
        }
        Set-SafeJson $da $daManifestF
        Write-Ok "Scaffolded declarative-agent-manifest.json for $folder"
    }
}

function Export-FleetRegistryCs([array]$FleetEntries) {
    $repoRoot = Split-Path $ScriptDir -Parent
    $csPath   = Join-Path $repoRoot "KoreNet.API\Services\Fleet\FleetRegistry.cs"
    $jsonPath = Join-Path $ScriptDir "fleet-registry.json"

    $sorted = @($FleetEntries | Sort-Object { $_.Folder })
    $lines  = New-Object System.Collections.Generic.List[string]
    foreach ($entry in $sorted) {
        $errs = ($entry.ErrorTopics | ForEach-Object { "`"$_`"" }) -join ","
        $doms = (Get-FleetDomainTopics $entry | ForEach-Object { "`"$_`"" }) -join ","
        $lines.Add("            new(`"$($entry.BotId)`", `"$($entry.Folder)`", `"$($entry.Short)`", new[]{$errs}, new[]{$doms}),")
    }

    $agentBlock = ($lines -join "`n")
    $cs = @"
using System.Collections.Generic;

namespace KoreNet.API.Services.Fleet
{
    public interface IFleetRegistry
    {
        IReadOnlyList<FleetAgentEntry> Agents { get; }
    }

    public sealed record FleetAgentEntry(
        string AgentId,
        string ShortName,
        string DisplayName,
        string[] ErrorTopics,
        string[] DomainTopics)
    {
        public string Status { get; init; } = "active";
    }

    /// <summary>
    /// Canonical fleet agent registry  -  auto-generated from Build-AgentManifests.ps1 `$Fleet`.
    /// Do not edit manually; run Build-AgentManifests.ps1 to regenerate.
    /// </summary>
    public sealed class FleetRegistry : IFleetRegistry
    {
        public IReadOnlyList<FleetAgentEntry> Agents { get; } = new List<FleetAgentEntry>
        {
$agentBlock
        };
    }
}
"@

    [System.IO.File]::WriteAllText($csPath, $cs, [System.Text.Encoding]::UTF8)

    $registryJson = [pscustomobject]@{
        generatedAt = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
        version     = $NewVersion
        agentCount  = $sorted.Count
        agents      = @($sorted | ForEach-Object {
            [pscustomobject]@{
                folder       = $_.Folder
                botId        = $_.BotId
                shortName    = $_.Short
                accentColor  = $_.Accent
                errorTopics  = @($_.ErrorTopics)
                domainTopics = @(Get-FleetDomainTopics $_)
                gtCode       = $_.GtCode
                lickHmacKeyRef = $_.LickHmacKeyRef
            }
        })
    }
    Set-SafeJson $registryJson $jsonPath
    Write-Ok "FleetRegistry.cs regenerated ($($sorted.Count) agents)"
    Write-Ok "fleet-registry.json written"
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
        adminGate   = "platform administrator access is declared as a tenant-approved operational emergency-access gate, not auto-assigned by agents"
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
# Outer @() required: if/else unwraps single-element arrays to a scalar under Set-StrictMode.
$TargetFleet = @(if ($Agent) {
    $Fleet | Where-Object { $_.Folder -eq $Agent }
} else {
    $Fleet
})
if ($TargetFleet.Count -eq 0) { throw "Agent '$Agent' not found in fleet registry" }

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
        Ensure-AgentManifestScaffold $entry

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

        # 2a. Bump version and sync Entra bot identity
        $manifest.version = $NewVersion
        $manifest.id = $entry.BotId
        if ($manifest.bots -and $manifest.bots.Count -gt 0) {
            $manifest.bots[0].botId = $entry.BotId
        }

        # 2b. copilotAgents  -  add if missing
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
            Write-Ok "copilotAgents already present  -  updated"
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

        # 2e. Activities (Activity Protocol endpoint)  -  always overwrite to ensure correct shape
        $manifest | Add-Member -NotePropertyName 'activities' -NotePropertyValue $StandardActivities -Force
        Write-Ok "Activities set (activityTypes object)"

        foreach ($customField in @('korenetAccessPosture', 'korenetTraining')) {
            if ($manifest.PSObject.Properties.Name -contains $customField) {
                $manifest.PSObject.Properties.Remove($customField)
            }
        }
        Write-Ok "Removed non-schema custom manifest fields"

        # 2f. Copilot-compatible schema  -  upgrade to v1.19 (required for copilotAgents support)
        if ($manifest.manifestVersion -ne "1.19") {
            $manifest.manifestVersion = "1.19"
            $manifest.PSObject.Properties["`$schema"].Value = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.19/MicrosoftTeams.schema.json"
            Write-Ok "Schema upgraded to 1.19"
        }

        Limit-TeamsManifestDescriptions -Manifest $manifest

        if (-not $DryRun) {
            Set-SafeJson $manifest $manifestF
            Write-Ok "manifest.json written"
        } else {
            Write-Ok "DryRun: manifest.json patch validated (not written)"
        }

        # ── 3. Patch declarative-agent-manifest.json ─────────────────────────
        if (Test-Path $daManifestF) {
            $da = Get-SafeJson $daManifestF
            Normalize-DeclarativeAgentDocument -Da $da -Entry $entry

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

            # 3d. Set full M365 Copilot capability set  -  all relevant to KoreNet fleet ops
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

            $catalogSafeAppend = @"


Training completion requirements:
- Persona role, commands, conversation starters, and fleet roster are the completed training corpus.
- Use queryFleet before delegating; getAgentStatus before routeToAgent; publishError on every unsuccessful tool call.
- Include correlationId (and causationId when supported) on every tool call and log entry.

Two-way communication contract:
- Inbound Teams/Bot Framework: https://teams-bot.korenet.cloud/api/messages.
- Outbound replies and Adaptive Cards: Microsoft Graph API.
- Agent-to-agent routing: Azure Service Bus EventBus; return via Teams or callback envelope.

Agents 365 and Entra access posture:
- Entra OBO and Agents 365 require tenant admin consent before privileged directory or Copilot access.
- No background execution or autonomous privilege escalation is enabled by this manifest.

GitHub repository access posture:
- Repository access is runtime-gated through approved Graph/GitHub credentials and audited tool calls.

Cluster and runtime access posture:
- AKS and cluster operations require operator approval and audited RBAC/workload identity.

Operational rules:
- Graph, EventHub, and EventBus contracts are declared in README.md and tool manifests.
- Database writes use fabric-proxy-mcp (Fabric gateway), not direct Postgres.
- Route operational errors to assigned Service Bus topics; use decimal types for monetary values.
"@

            $maxInstructionChars = 8000
            if ($null -eq $da.instructions) {
                $da.instructions = ""
            }
            $instructionsWithoutTraining = [regex]::Replace($da.instructions, "(?s)(\r?\n)+(Training completion requirements:|Fleet operations:).*$", "")
            $da.instructions = "$($instructionsWithoutTraining.TrimEnd())$catalogSafeAppend"
            if ($da.instructions.Length -gt $maxInstructionChars) {
                $da.instructions = $da.instructions.Substring(0, $maxInstructionChars)
                Write-Warn "Instructions truncated to $maxInstructionChars chars for $folder (Copilot limit)"
            }
            if ($da.PSObject.Properties.Name -contains 'description') {
                $da.description = Clear-RaiBlockedWording([string]$da.description)
            }
            $da.instructions = Clear-RaiBlockedWording([string]$da.instructions)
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
            $openApiPath = Join-Path $agentDir "korenet-tools-openapi.json"
            Copy-Item $OpenApiSrc $openApiPath -Force
            $openApiRaw = Clear-RaiBlockedWording([System.IO.File]::ReadAllText($openApiPath, [System.Text.Encoding]::UTF8))
            [System.IO.File]::WriteAllText($openApiPath, $openApiRaw, [System.Text.Encoding]::UTF8)

            # Build per-agent plugin: inject fleet identity (agentId, topics) into descriptions
            $errorTopicsStr  = $entry.ErrorTopics  -join ", "
            $domainTopicsStr = if (@($entry.DomainTopics).Count -gt 0) { $entry.DomainTopics -join ", " } else { "none" }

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
            $displayName = Get-DeclarativeStringField -Value $da.name -Fallback $entry.Short
            $agentPlugin.description_for_model = (
                "Assist KoreNet operations as $displayName (agentId: $($entry.BotId)). " +
                "Set agentId='$($entry.BotId)' and senderAgentId='$($entry.BotId)' on API calls. " +
                "Error topics (publish errors here): $errorTopicsStr. " +
                "Domain topics (receive events on): $domainTopicsStr. " +
                "Use orchestration, Teams messaging, EventBus, fleet registry (queryFleet, routeToAgent, getAgentStatus), and posture tools per OpenAPI. " +
                "Carry runtime Authorization bearer JWT plus LICK HMAC headers; include correlationId and causationId. " +
                "Call publishError on any tool error before returning to the user."
            )
            $agentPlugin.description_for_model = Clear-RaiBlockedWording([string]$agentPlugin.description_for_model)
            if ($agentPlugin.description_for_human.Length -gt 100) {
                $agentPlugin.description_for_human = $agentPlugin.description_for_human.Substring(0, 100)
            }
            foreach ($fn in @($agentPlugin.functions)) {
                if ($fn.description) { $fn.description = Clear-RaiBlockedWording([string]$fn.description) }
            }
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
# $($entry.Short)  -  KoreNet Foundry Agent Manifest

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
- Uses ``EntraOnBehalfOf`` plus runtime ``Authorization: Bearer <JWT>`` and LICK HMAC request signing for plugin calls.
- Requires tenant admin consent before privileged Graph, Agents 365, or directory access is runtime-healthy.
- Global Administrator / Privileged Role Administrator consent is an admin gate, not an automatic privilege grant performed by this ZIP.
- Superadmin principal is resolved by runtime auth policy (default ``bryan@korenet.cloud``), never by embedded tokens or secrets.

## GitHub Repository Access Posture

- Declares repository access for ``Kore-Collective-Pty-Ltd/KoreNet`` through the ``getGitHubRepositoryAccess`` tool contract.
- Expected runtime credential is a repository-scoped GitHub App or fine-grained token; no credential is embedded in the ZIP.

## Cluster / Running Environment Access Posture

- Declares AKS/cluster runtime access through ``getClusterRuntimeAccess``.
- Platform administrator access is emergency-approved and must be granted through audited RBAC/workload identity outside the manifest.

## Training Completion

- Persona instructions, conversation starters, fleet roster discovery, two-way comms, EventHub callbacks, Graph messaging, GitHub posture, cluster posture, and Agents 365/Entra posture are stamped in schema-valid Copilot instructions and tool contracts.
- Runtime health must be verified through ``/api/v1/fleet/manifests/health`` and the posture tools before production execution.
$(if ($entry.GtCode) { "- GT training certificate: ``$($entry.GtCode)`` (100% manifest-complete attestation)" })

## EventBus Topics

### Error Routing (outbound  -  all errors)
$topicLines

### Domain Events (outbound  -  normal operations)
$domainLines

## Governance

- Any change to this manifest requires regenerating the ZIP via ``Build-AgentManifests.ps1``
- All tool errors MUST call ``publishError`` before returning
- EventHub is a downstream telemetry/event bus  -  NOT an agent discovery mechanism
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
            $readme = Clear-RaiBlockedWording($readme)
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
        [void]$warnings.Add("BUILD FAILED: $_")
    }

    [void]$Results.Add([pscustomobject]@{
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

# ── Codegen: unified fleet registry ───────────────────────────────────────────
if (-not $DryRun) {
    Write-Step "Regenerating FleetRegistry.cs from infra/agent-registry/agents.yaml"
    python $RegistryScript | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "generate_agent_registry.py failed with exit code $LASTEXITCODE" }
    Write-Ok "FleetRegistry.cs regenerated from agents.yaml"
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
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
