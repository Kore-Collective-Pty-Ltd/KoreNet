<#
.SYNOPSIS
  Reconcile Tools/mcp-*-server projects into the VS Code MCP picker
  (.vscode/mcp.json) and validate the existing watchdog registry.

    Idempotent: adds missing picker entries without adding cluster workloads to
    the local restart registry or changing existing watchdog entries.

  Mapping: Tools/mcp-<short>-server  ->  key "<short>-mcp"
                                        host "https://mcp-<short>.korenet.cloud"
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path }
$toolsDir     = Join-Path $RepoRoot 'Tools'
$mcpJsonPath  = Join-Path $RepoRoot '.vscode\mcp.json'
$watchdogPath = Join-Path $RepoRoot 'infra\mcp-watchdog\mcp-servers.json'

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
foreach ($server in $watchdogServers) {
    $strategy = $server.PSObject.Properties['restartStrategy']
    if ($null -eq $strategy -or [string]::IsNullOrWhiteSpace([string]$strategy.Value)) {
        throw "Watchdog entry '$($server.name)' is missing required property 'restartStrategy'."
    }
}

$addedMcp   = @()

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

}

# 3. Persist (only if something changed)
if ($ValidateOnly -and $addedMcp.Count -gt 0) {
    throw "Reconciliation drift detected: $($addedMcp.Count) MCP picker addition(s)."
}

if ($addedMcp.Count -gt 0) {
    ($mcp | ConvertTo-Json -Depth 100) | Set-Content -Path $mcpJsonPath -Encoding UTF8
}
Write-Host ""
Write-Host "== Reconcile summary ==" -ForegroundColor Green
Write-Host "  mcp.json      : added $($addedMcp.Count) -> total $(@($mcpServers.PSObject.Properties.Name).Count)"
Write-Host "  watchdog      : preserved $($watchdogServers.Count) entries; cluster endpoints are observation-only"
if ($addedMcp.Count)   { Write-Host "  + mcp.json   : $($addedMcp -join ', ')" -ForegroundColor DarkGray }
