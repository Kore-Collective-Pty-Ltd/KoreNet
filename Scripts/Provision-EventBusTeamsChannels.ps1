#Requires -Version 7.0
<#
.SYNOPSIS
  Create all EventBus-required Microsoft Teams channels under the KoreNet team.

.DESCRIPTION
  Reads infra/teams/eventbus-channels.json and provisions missing channels via
  Microsoft Graph. Writes channel IDs to infra/teams/eventbus-channel-ids.json
  for Helm/appsettings/Key Vault wiring.

.PARAMETER TeamId
  Microsoft 365 Group / Teams team ID. Defaults to $env:TEAMS_TEAM_ID.

.PARAMETER TeamDisplayName
  Resolve team by display name when TeamId is not set. Tries catalog fallbacks.

.PARAMETER EventBusOnly
  Create only channels with category=eventbus (30 channels).

.PARAMETER DryRun
  List channels that would be created without calling Graph.

.NOTES
  Requires delegated Graph: Group.ReadWrite.All, Channel.Create, Team.ReadBasic.All
  Or app-only with same permissions + Teams administrator role.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$TeamId = $env:TEAMS_TEAM_ID,
    [string]$TeamDisplayName = '',
    [switch]$EventBusOnly,
    [switch]$DryRun,
    [switch]$UseTeamsModule,
    [string]$CatalogPath = '',
    [string]$OutputPath = ''
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $CatalogPath) {
    $CatalogPath = Join-Path $root 'infra\teams\eventbus-channels.json'
}
if (-not $OutputPath) {
    $OutputPath = Join-Path $root 'infra\teams\eventbus-channel-ids.json'
}

function Get-WebhookEnvVarName {
    param([string]$DisplayName)
    $normalized = ($DisplayName -replace '[^A-Za-z0-9]+', '_').Trim('_').ToUpper()
    return "TEAMS_WEBHOOK_$normalized"
}

function Ensure-MgGraphTeamsChannelSession {
    $scopes = @(
        'Group.ReadWrite.All',
        'Channel.Create',
        'Team.ReadBasic.All'
    )
    if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
        Write-Host 'Installing Microsoft.Graph.Authentication (one-time)...' -ForegroundColor Gray
        Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
    }
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

    $ctx = Get-MgContext -ErrorAction SilentlyContinue
    $missing = @($scopes | Where-Object {
            -not $ctx -or (
                ($ctx.Scopes -notcontains $_) -and
                ($ctx.Scopes -notcontains "https://graph.microsoft.com/$_")
            )
        })
    if ($missing.Count -eq 0) { return }

    Write-Host "`nTeams channel provisioning requires: $($scopes -join ', ')" -ForegroundColor Yellow
    $prevDeviceTimeout = $env:AZURE_DEVICE_CODE_TIMEOUT
    $env:AZURE_DEVICE_CODE_TIMEOUT = '600'
    try {
        Connect-MgGraph -Scopes $scopes -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
    }
    finally {
        if ($null -ne $prevDeviceTimeout) { $env:AZURE_DEVICE_CODE_TIMEOUT = $prevDeviceTimeout }
        else { Remove-Item Env:AZURE_DEVICE_CODE_TIMEOUT -ErrorAction SilentlyContinue }
    }
}

function Assert-TeamGroupId {
    param([string]$Id)
    if ($Id -match '^19:') {
        throw @"
TEAMS_TEAM_ID looks like a channel ID ($Id), not a team group ID.
Use the Microsoft 365 Group GUID for the KoreNet team (xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx).
Resolve with: Get-Team -DisplayName 'KoreNet' | Select-Object GroupId
"@
    }
}

function Ensure-TeamsModuleSession {
    if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
        throw 'MicrosoftTeams module is not installed. Install-Module MicrosoftTeams -Scope CurrentUser'
    }
    Import-Module MicrosoftTeams -ErrorAction Stop
    try {
        $null = Get-Team -ErrorAction Stop | Select-Object -First 1
    }
    catch {
        Write-Host 'Connecting to Microsoft Teams (browser sign-in)...' -ForegroundColor Yellow
        Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
    }
}

function Resolve-KoreNetTeamId {
    param(
        [string]$ExplicitTeamId,
        [string[]]$DisplayNameCandidates
    )
    if ($ExplicitTeamId) {
        Assert-TeamGroupId -Id $ExplicitTeamId
        return $ExplicitTeamId
    }

    if ($UseTeamsModule) {
        Ensure-TeamsModuleSession
        foreach ($candidate in $DisplayNameCandidates) {
            $team = Get-Team -DisplayName $candidate -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($team) {
                Write-Host "  Found team: $($team.DisplayName) ($($team.GroupId))" -ForegroundColor Green
                return $team.GroupId
            }
        }
        throw "KoreNet team not found via MicrosoftTeams module. Tried: $($DisplayNameCandidates -join ', ')"
    }

    Write-Host 'Resolving KoreNet team ID from joined teams...' -ForegroundColor Cyan
    $joined = Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/me/joinedTeams' -OutputType PSObject
    $teams = @($joined.value)
    foreach ($candidate in $DisplayNameCandidates) {
        $match = $teams | Where-Object { $_.displayName -eq $candidate } | Select-Object -First 1
        if ($match) {
            Write-Host "  Found team: $($match.displayName) ($($match.id))" -ForegroundColor Green
            return $match.id
        }
    }

    $available = ($teams | ForEach-Object { $_.displayName }) -join ', '
    throw "KoreNet team not found. Tried: $($DisplayNameCandidates -join ', '). Joined teams: $available"
}

function Get-ExistingTeamChannels {
    param([string]$ResolvedTeamId)
    $existing = @{}
    if ($UseTeamsModule) {
        Ensure-TeamsModuleSession
        foreach ($ch in Get-TeamChannel -GroupId $ResolvedTeamId) {
            $key = ($ch.DisplayName ?? '').ToLowerInvariant()
            if ($key) {
                $existing[$key] = [pscustomobject]@{ id = $ch.Id; webUrl = $ch.WebUrl; displayName = $ch.DisplayName }
            }
        }
        return $existing
    }

    $uri = "https://graph.microsoft.com/v1.0/teams/$ResolvedTeamId/channels"
    do {
        $page = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject
        foreach ($ch in @($page.value)) {
            $key = ($ch.displayName ?? '').ToLowerInvariant()
            if ($key) { $existing[$key] = $ch }
        }
        $uri = $page.'@odata.nextLink'
    } while ($uri)
    return $existing
}

function New-TeamChannelViaGraph {
    param(
        [string]$ResolvedTeamId,
        [hashtable]$ChannelDef
    )
    if ($UseTeamsModule) {
        Ensure-TeamsModuleSession
        $params = @{
            GroupId     = $ResolvedTeamId
            DisplayName = $ChannelDef.displayName
        }
        if ($ChannelDef.membershipType -eq 'private') {
            $created = New-TeamChannel @params -MembershipType Private
        }
        else {
            $created = New-TeamChannel @params
        }
        if ($ChannelDef.description) {
            # MicrosoftTeams module has no description on create; set via Graph if needed later.
        }
        return [pscustomobject]@{
            id     = $created.Id
            webUrl = $created.WebUrl
        }
    }

    $body = @{
        displayName    = $ChannelDef.displayName
        description    = $ChannelDef.description
        membershipType = $ChannelDef.membershipType
    }
    $uri = "https://graph.microsoft.com/v1.0/teams/$ResolvedTeamId/channels"
    return Invoke-MgGraphRequest -Method POST -Uri $uri -Body $body -OutputType PSObject
}

if (-not (Test-Path $CatalogPath)) {
    throw "Missing channel catalog: $CatalogPath"
}

$catalog = Get-Content $CatalogPath -Raw | ConvertFrom-Json
$channels = @($catalog.channels)
if ($EventBusOnly) {
    $channels = @($channels | Where-Object { $_.category -eq 'eventbus' })
}

Write-Host "`nEventBus Teams channel provisioning" -ForegroundColor Cyan
Write-Host "  Catalog : $CatalogPath"
Write-Host "  Channels: $($channels.Count)"
Write-Host "  Output  : $OutputPath"
if ($DryRun) { Write-Host "  Mode    : DRY RUN" -ForegroundColor Yellow }

$nameCandidates = @()
if ($TeamDisplayName) { $nameCandidates += $TeamDisplayName }
$nameCandidates += @($catalog.teamDisplayNames)
$nameCandidates = @($nameCandidates | Select-Object -Unique)

if (-not $DryRun) {
    if ($UseTeamsModule) {
        Ensure-TeamsModuleSession
    }
    else {
        Ensure-MgGraphTeamsChannelSession
    }
}

$resolvedTeamId = if ($DryRun) { $TeamId ?? 'DRY-RUN-TEAM-ID' } else { Resolve-KoreNetTeamId -ExplicitTeamId $TeamId -DisplayNameCandidates $nameCandidates }
$existing = if ($DryRun) { @{} } else { Get-ExistingTeamChannels -ResolvedTeamId $resolvedTeamId }

$results = @()
$created = 0
$skipped = 0
$failed = 0

foreach ($def in $channels) {
    $displayName = [string]$def.displayName
    $key = $displayName.ToLowerInvariant()
    $membershipType = if ($def.membershipType) { [string]$def.membershipType } else { 'standard' }
    $description = if ($def.description) { [string]$def.description } else { "KoreNet EventBus channel: $displayName" }

    $entry = [ordered]@{
        displayName     = $displayName
        slug            = [string]$def.slug
        category        = [string]$def.category
        membershipType  = $membershipType
        webhookEnvVar   = Get-WebhookEnvVarName -DisplayName $displayName
        eventbusTopics  = @($def.eventbusTopics | Where-Object { $_ })
        teamId          = $resolvedTeamId
        channelId       = $null
        webUrl          = $null
        status          = 'pending'
    }

    if ($existing.ContainsKey($key)) {
        $ch = $existing[$key]
        $entry.channelId = $ch.id
        $entry.webUrl = $ch.webUrl
        $entry.status = 'exists'
        $skipped++
        Write-Host "  [skip] $displayName" -ForegroundColor DarkGray
    }
    elseif ($DryRun) {
        $entry.status = 'would-create'
        $created++
        Write-Host "  [plan] $displayName ($membershipType)" -ForegroundColor Yellow
    }
    elseif ($PSCmdlet.ShouldProcess($displayName, 'Create Teams channel')) {
        try {
            $createdChannel = New-TeamChannelViaGraph -ResolvedTeamId $resolvedTeamId -ChannelDef @{
                displayName    = $displayName
                description    = $description
                membershipType = $membershipType
            }
            $entry.channelId = $createdChannel.id
            $entry.webUrl = $createdChannel.webUrl
            $entry.status = 'created'
            $existing[$key] = $createdChannel
            $created++
            Write-Host "  [ok]   $displayName -> $($createdChannel.id)" -ForegroundColor Green
        }
        catch {
            $entry.status = 'failed'
            $entry.error = $_.Exception.Message
            $failed++
            Write-Host "  [fail] $displayName [byte 0x9d] $($_.Exception.Message)" -ForegroundColor Red
        }
    }

    $results += [pscustomobject]$entry
}

$payload = [ordered]@{
    provisionedAt = (Get-Date).ToUniversalTime().ToString('o')
    teamId        = $resolvedTeamId
    dryRun        = [bool]$DryRun
    eventBusOnly  = [bool]$EventBusOnly
    summary       = [ordered]@{
        total   = $channels.Count
        created = $created
        skipped = $skipped
        failed  = $failed
    }
    channels = $results
}

if (-not $DryRun) {
    $payload | ConvertTo-Json -Depth 8 | Set-Content -Path $OutputPath -Encoding utf8
    Write-Host "`nWrote channel map: $OutputPath" -ForegroundColor Green
}

Write-Host "`nSummary: created=$created skipped=$skipped failed=$failed total=$($channels.Count)" -ForegroundColor Cyan
if ($failed -gt 0) { exit 1 }
