#Requires -Version 7.0
<#
.SYNOPSIS
  Verify EventBus Teams channel wiring is complete and consistent.
#>
[CmdletBinding()]
param(
    [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
)

$ErrorActionPreference = 'Stop'
$idsPath = Join-Path $Root 'infra\teams\eventbus-channel-ids.json'
$wiringPath = Join-Path $Root 'infra\teams\eventbus-channel-wiring.json'
$failures = [System.Collections.Generic.List[string]]::new()

function Fail([string]$Message) {
    $failures.Add($Message) | Out-Null
    Write-Host "  [FAIL] $Message" -ForegroundColor Red
}

function Pass([string]$Message) {
    Write-Host "  [ok]   $Message" -ForegroundColor Green
}

if (-not (Test-Path $idsPath)) { Fail "Missing $idsPath"; exit 1 }
$ids = Get-Content $idsPath -Raw | ConvertFrom-Json
$teamId = [string]$ids.teamId

Write-Host "`nEventBus Teams channel wiring verification" -ForegroundColor Cyan

if ($ids.channels.Count -ne 42) {
    Fail "Expected 42 channels, found $($ids.channels.Count)"
}
else {
    Pass "42 channels in eventbus-channel-ids.json"
}

if ($teamId -notmatch '^[0-9a-f-]{36}$') {
    Fail "teamId is not a GUID: $teamId"
}
else {
    Pass "teamId is a valid GUID"
}

$mcpGraph = Get-Content (Join-Path $Root 'deploy\k8s\configmaps\mcp-graph-config.yaml') -Raw
if ($mcpGraph -match "TEAMS_TEAM_ID: `"$teamId`"") { Pass 'mcp-graph-config team GUID' }
else { Fail 'mcp-graph-config TEAMS_TEAM_ID mismatch' }

$ops = ($ids.channels | Where-Object slug -eq 'korenet-ops').channelId
if ($mcpGraph -match [regex]::Escape($ops)) { Pass 'mcp-graph-config default channel (ops)' }
else { Fail 'mcp-graph-config TEAMS_CHANNEL_ID not ops channel' }

$teamsCm = Join-Path $Root 'deploy\k8s\configmaps\teams-eventbus-channels.yaml'
if (-not (Test-Path $teamsCm)) { Fail "Missing $teamsCm" }
else {
    $cmText = Get-Content $teamsCm -Raw
    if ($cmText -match [regex]::Escape($teamId)) { Pass 'teams-eventbus-channels ConfigMap has teamId' }
    else { Fail 'teams-eventbus-channels missing teamId' }
    $missingInCm = @($ids.channels | Where-Object { $cmText -notmatch [regex]::Escape($_.channelId) })
    if ($missingInCm.Count -eq 0) { Pass 'all 42 channel IDs present in ConfigMap' }
    else { Fail "$($missingInCm.Count) channel IDs missing from ConfigMap" }
}

$helm = Get-Content (Join-Path $Root 'Infrastructure\helm\KoreNet-umbrella\charts\teams-integration\values.yaml') -Raw
if ($helm -match "teamId: '$teamId'") { Pass 'Helm teams.graph.teamId' }
else { Fail 'Helm teams.graph.teamId not set' }

foreach ($slug in @('korenet-ops','korenet-gbcc','bank-escalations-fnb')) {
    $id = ($ids.channels | Where-Object slug -eq $slug).channelId
    if ($helm -match [regex]::Escape($id)) { Pass "Helm contains $slug channel id" }
    else { Fail "Helm missing channel id for $slug" }
}

if ($helm -match 'Teams__ChannelRouting__BankChannels__FNB') { Pass 'Helm bank channel env wiring' }
else { Fail 'Helm missing BankChannels env vars' }

if ($helm -match 'TEAMS_EVENTBUS_CHANNEL_MAP') { Pass 'Helm EventBus channel map env' }
else { Fail 'Helm missing TEAMS_EVENTBUS_CHANNEL_MAP' }

$moduleApp = Get-Content (Join-Path $Root 'Teams.Integration.Module\appsettings.json') -Raw | ConvertFrom-Json
if ($moduleApp.Teams.Graph.TeamId -eq $teamId) { Pass 'Teams.Integration.Module TeamId' }
else { Fail 'Teams.Integration.Module TeamId empty or wrong' }
if ($moduleApp.Teams.ChannelRouting.OpsChannelId -eq $ops) { Pass 'Teams.Integration.Module OpsChannelId' }
else { Fail 'Teams.Integration.Module OpsChannelId not wired' }

if (Test-Path $wiringPath) {
    $wiring = Get-Content $wiringPath -Raw | ConvertFrom-Json
    $secretCount = @($wiring.secretMap.PSObject.Properties).Count
    if ($secretCount -ge 54) { Pass "wiring secretMap ($secretCount keys)" }
    else { Fail "wiring secretMap incomplete ($secretCount keys, expected >= 54)" }

    $topicMap = $wiring.channelMap.topicChannelMap
    $requiredTopics = @(
        'treasury-events', 'governance-events', 'audit-events', 'sentinel-alerts',
        'korenet-payment-errors', 'vault-events', 'agent-fleet-events'
    )
    foreach ($topic in $requiredTopics) {
        if ($topicMap.PSObject.Properties.Name -contains $topic) {
            Pass "topic map contains $topic"
        } else {
            Fail "topic map missing $topic (update infra/teams/eventbus-channels.json and re-sync)"
        }
    }

    $catalogPath = Join-Path $Root 'infra\teams\eventbus-channels.json'
    if (Test-Path $catalogPath) {
        $catalog = Get-Content $catalogPath -Raw | ConvertFrom-Json
        $catalogTopics = @($catalog.channels | ForEach-Object { $_.eventbusTopics } | Where-Object { $_ } | Select-Object -Unique)
        $unmapped = @($catalogTopics | Where-Object { $topicMap.PSObject.Properties.Name -notcontains $_ })
        if ($unmapped.Count -eq 0) {
            Pass "all $($catalogTopics.Count) catalog EventBus topics mapped"
        } else {
            Fail "$($unmapped.Count) catalog topics unmapped: $($unmapped -join ', ')"
        }
    }
}
else {
    Fail "Missing $wiringPath - run Sync-EventBusTeamsChannelWiring.ps1"
}

$mcpProdManifest = Join-Path $Root 'infra\mcp-watchdog\agent-mcp-integration.production.json'
if (Test-Path $mcpProdManifest) {
    $validateScript = Join-Path $Root 'infra\mcp-watchdog\validate-production-manifest.ps1'
    if (Test-Path $validateScript) {
        & $validateScript -ConfigPath $mcpProdManifest
        if ($LASTEXITCODE -eq 0) { Pass 'MCP production manifest (no localhost URLs)' }
        else { Fail 'MCP production manifest validation failed' }
    }
}

$graphSecrets = @('tenant-id', 'client-id', 'client-secret', 'team-id', 'ops-channel-id')
$wiringSecrets = if (Test-Path $wiringPath) {
    @((Get-Content $wiringPath -Raw | ConvertFrom-Json).secretMap.PSObject.Properties.Name)
} else { @() }
$missingGraphSecrets = @($graphSecrets | Where-Object { $wiringSecrets -notcontains $_ })
if ($missingGraphSecrets.Count -eq 0) { Pass 'Graph/Teams secret keys in wiring secretMap' }
else { Fail "Graph wiring missing KV keys: $($missingGraphSecrets -join ', ')" }

Write-Host ""
if ($failures.Count -gt 0) {
    Write-Host "FAILED: $($failures.Count) check(s)" -ForegroundColor Red
    exit 1
}
Write-Host 'All wiring checks passed.' -ForegroundColor Green
