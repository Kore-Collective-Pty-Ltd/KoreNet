#Requires -Version 7.0
<#
.SYNOPSIS
  Add all production fleet agents to the Global Teams app permission policy using catalog teamsAppIds.
#>
[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'
. (Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1')

function Get-CatalogTeamsAppId {
    param([string]$ExternalId, [string]$ShortName)
    $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
    try {
        $resp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter"
        if (@($resp.value).Count -gt 0) { return [string]$resp.value[0].id }
    } catch { }

    $next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization'''
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            if ($app.externalId -eq $ExternalId -or $app.displayName -eq $ShortName) {
                return [string]$app.id
            }
        }
        $next = $page.'@odata.nextLink'
    }
    return $null
}

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Enable

$catalogIds = [System.Collections.Generic.List[string]]::new()
$missing = [System.Collections.Generic.List[string]]::new()

Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json')) } |
    ForEach-Object {
        $manifest = Get-Content (Join-Path $_.FullName 'manifest.json') -Raw -Encoding utf8 | ConvertFrom-Json
        $teamsAppId = Get-CatalogTeamsAppId -ExternalId ([string]$manifest.id) -ShortName ([string]$manifest.name.short)
        if ($teamsAppId) {
            $catalogIds.Add($teamsAppId)
        } else {
            $missing.Add($_.Name)
        }
    }

Write-Host "Resolved $($catalogIds.Count) catalog teamsAppIds; $($missing.Count) not in catalog yet." -ForegroundColor Cyan
if ($missing.Count -gt 0) {
    Write-Host "Not in catalog (publish first): $($missing -join ', ')" -ForegroundColor Yellow
}

if ($DryRun) {
    Write-Host "[DryRun] Would allow $($catalogIds.Count) fleet catalog app(s) tenant-wide (ACM Everyone or legacy policy add)" -ForegroundColor DarkGray
    exit 0
}

Connect-FleetTeamsAdmin

$updated = 0
foreach ($teamsAppId in $catalogIds) {
    try {
        $result = Add-FleetAppTenantAvailability -TeamsAppId $teamsAppId -AllowEveryone
        if ($result.Success) {
            $updated++
        }
    } catch {
        Write-Host "  [FAIL] $teamsAppId : $($_.Exception.Message)" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 300
}

Write-Host "Updated availability for $updated/$($catalogIds.Count) fleet catalog app(s)." -ForegroundColor Green
