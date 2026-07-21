<#
.SYNOPSIS
  Reconcile ALL Tools/mcp-*-server projects into the VS Code MCP picker
  (.vscode/mcp.json) and the watchdog autostart/autoheal/restart registry
  (infra/mcp-watchdog/mcp-servers.json).

    Idempotent: adds missing entries and repairs malformed cluster-managed
    entries. Preserves service-specific metadata and non-cluster restart strategies.

  Mapping: Tools/mcp-<short>-server  ->  key "<short>-mcp"
                                        host "https://mcp-<short>.korenet.cloud"
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = (Resolve-Path "$PSScriptRoot\..\..").Path,
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$toolsDir     = Join-Path $RepoRoot 'Tools'
$mcpJsonPath  = Join-Path $RepoRoot '.vscode\mcp.json'
$watchdogPath = Join-Path $RepoRoot 'infra\mcp-watchdog\mcp-servers.json'

# MCP names normally match their AKS deployment. Keep exceptions explicit so a
# repaired command cannot silently target a nonexistent workload.
$deploymentOverrides = @{
    'churn-intelligence-mcp' = 'omega40-churn-intelligence'
}

function Get-RequiredPropertyValue {
    param(
        [Parameter(Mandatory)] [pscustomobject]$Object,
        [Parameter(Mandatory)] [string]$PropertyName,
        [Parameter(Mandatory)] [string]$Context
    )

    $property = $Object.PSObject.Properties[$PropertyName]
    if ($null -eq $property -or $null -eq $property.Value) {
        throw "$Context is missing required property '$PropertyName'."
    }
    return $property.Value
}

function Set-EntryProperty {
    param(
        [Parameter(Mandatory)] [pscustomobject]$Entry,
        [Parameter(Mandatory)] [string]$Name,
        [Parameter(Mandatory)] $Value
    )

    $property = $Entry.PSObject.Properties[$Name]
    if ($null -eq $property) {
        $Entry | Add-Member -NotePropertyName $Name -NotePropertyValue $Value
        return $true
    }

    $currentJson = $property.Value | ConvertTo-Json -Compress -Depth 20
    $desiredJson = $Value | ConvertTo-Json -Compress -Depth 20
    if ($currentJson -cne $desiredJson) {
        $property.Value = $Value
        return $true
    }
    return $false
}

# 1. Enumerate all server projects -> canonical short names
$shorts = @(Get-ChildItem -Path $toolsDir -Directory -Filter 'mcp-*-server' |
    ForEach-Object { $_.Name -replace '^mcp-', '' -replace '-server$', '' } |
    Sort-Object -Unique)

Write-Host "Discovered $($shorts.Count) MCP server projects under Tools/." -ForegroundColor Cyan

# 2. Load both config files
$mcp      = Get-Content $mcpJsonPath  -Raw | ConvertFrom-Json
$watchdog = Get-Content $watchdogPath -Raw | ConvertFrom-Json

$mcpServers = Get-RequiredPropertyValue -Object $mcp -PropertyName 'servers' -Context $mcpJsonPath
$watchdogServers = @(Get-RequiredPropertyValue -Object $watchdog -PropertyName 'servers' -Context $watchdogPath)
if ($watchdogServers | Where-Object { $_ -isnot [pscustomobject] -or [string]::IsNullOrWhiteSpace([string]$_.name) }) {
    throw "$watchdogPath contains a server entry without a non-empty name."
}

$duplicateNames = @($watchdogServers | Group-Object -Property name | Where-Object Count -gt 1 | ForEach-Object Name)
if ($duplicateNames.Count -gt 0) {
    throw "$watchdogPath contains duplicate server name(s): $($duplicateNames -join ', ')."
}

$existingMcpKeys   = @($mcpServers.PSObject.Properties.Name)
$watchdogByName    = @{}
foreach ($server in $watchdogServers) {
    $watchdogByName[[string]$server.name] = $server
}

$addedMcp   = @()
$addedWatch = @()
$repairedWatch = @()

foreach ($short in $shorts) {
    $key      = "$short-mcp"
    $hostName = "mcp-$short.korenet.cloud"

    # ---- .vscode/mcp.json (tools picker, HTTP transport) ----
    if ($existingMcpKeys -notcontains $key) {
        $entry = [ordered]@{
            type = 'http'
            url  = "https://$hostName/mcp"
        }
        $mcpServers | Add-Member -NotePropertyName $key -NotePropertyValue ([pscustomobject]$entry) -Force
        $addedMcp += $key
    }

    # ---- watchdog registry (autostart/autoheal/restart, cluster-managed) ----
    $deploymentName = if ($deploymentOverrides.ContainsKey($key)) { $deploymentOverrides[$key] } else { $key }
    $restartArgs = @('rollout', 'restart', "deployment/$deploymentName", '-n', 'default')
    if (-not $watchdogByName.ContainsKey($key)) {
        $errCode = 'MCP_SERVER_DOWN_' + ($short.ToUpper() -replace '[^A-Z0-9]', '_')
        $wentry = [ordered]@{
            name             = $key
            description      = "KoreNet $short MCP server (cluster-managed on AKS at $hostName)"
            port             = 443
            healthUrl        = "https://$hostName/health"
            mcpUrl           = "https://$hostName/mcp"
            transport        = 'http'
            severity         = 'HIGH'
            restartStrategy  = 'cluster-managed'
            restartCommand   = 'kubectl'
            restartArgs      = $restartArgs
            workingDirectory = $RepoRoot
            errorTopic       = 'korenet-infrastructure-errors'
            errorCode        = $errCode
        }
        $watchdog.servers += [pscustomobject]$wentry
        $addedWatch += $key
    }
    else {
        $existingEntry = $watchdogByName[$key]
        $strategyProperty = $existingEntry.PSObject.Properties['restartStrategy']
        if ($null -eq $strategyProperty -or [string]::IsNullOrWhiteSpace([string]$strategyProperty.Value)) {
            throw "Watchdog entry '$key' is missing required property 'restartStrategy'."
        }

        if ($strategyProperty.Value -eq 'cluster-managed') {
            $repaired = $false
            $repaired = (Set-EntryProperty -Entry $existingEntry -Name 'restartCommand' -Value 'kubectl') -or $repaired
            $repaired = (Set-EntryProperty -Entry $existingEntry -Name 'restartArgs' -Value $restartArgs) -or $repaired
            if ($repaired) {
                $repairedWatch += $key
            }
        }
    }
}

# 3. Persist (only if something changed)
if ($ValidateOnly -and ($addedMcp.Count -gt 0 -or $addedWatch.Count -gt 0 -or $repairedWatch.Count -gt 0)) {
    throw "Reconciliation drift detected: $($addedMcp.Count) MCP picker addition(s), $($addedWatch.Count) watchdog addition(s), $($repairedWatch.Count) watchdog repair(s)."
}

if ($addedMcp.Count -gt 0) {
    ($mcp | ConvertTo-Json -Depth 100) | Set-Content -Path $mcpJsonPath -Encoding UTF8
}
if ($addedWatch.Count -gt 0 -or $repairedWatch.Count -gt 0) {
    ($watchdog | ConvertTo-Json -Depth 100) | Set-Content -Path $watchdogPath -Encoding UTF8
}

Write-Host ""
Write-Host "== Reconcile summary ==" -ForegroundColor Green
Write-Host "  mcp.json      : added $($addedMcp.Count) -> total $(@($mcpServers.PSObject.Properties.Name).Count)"
Write-Host "  watchdog      : added $($addedWatch.Count), repaired $($repairedWatch.Count) -> total $(@($watchdog.servers).Count)"
if ($addedMcp.Count)   { Write-Host "  + mcp.json   : $($addedMcp -join ', ')" -ForegroundColor DarkGray }
if ($addedWatch.Count) { Write-Host "  + watchdog   : $($addedWatch -join ', ')" -ForegroundColor DarkGray }
if ($repairedWatch.Count) { Write-Host "  ~ watchdog   : $($repairedWatch -join ', ')" -ForegroundColor DarkGray }
