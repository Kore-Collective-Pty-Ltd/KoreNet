#Requires -Version 7.0
<#
.SYNOPSIS
  Set ACM availability to Everyone for all production fleet agents in the tenant catalog.

.PARAMETER TeamsAppIds
  Resume: catalog teamsAppIds. With pwsh -File use ONE comma-separated string, e.g.
  -TeamsAppIds 'guid1,guid2,guid3'  (pwsh -File does not pass @() arrays correctly).

.PARAMETER DelayMs
  Pause between per-app ACM updates (default 2000ms).
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$TeamsAppIds = @(),
    [int]$DelayMs = 2000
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

if ($TeamsAppIds.Count -gt 0) {
  # Fix: backtick-continued comma string becomes one element — split if needed.
  $normalized = [System.Collections.Generic.List[string]]::new()
  foreach ($raw in $TeamsAppIds) {
    if ([string]::IsNullOrWhiteSpace($raw)) { continue }
    if ($raw -match ',') {
      foreach ($part in ($raw -split ',')) {
        $id = $part.Trim().Trim("'").Trim('"')
        if ($id) { $normalized.Add($id) }
      }
    } else {
      $normalized.Add($raw.Trim().Trim("'").Trim('"'))
    }
  }
  foreach ($id in $normalized) {
    if ($id) { $catalogIds.Add([string]$id) }
  }
  Write-Host "Resume mode: $($catalogIds.Count) catalog id(s) supplied." -ForegroundColor Cyan
} else {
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
}

Write-Host "Resolved $($catalogIds.Count) catalog teamsAppIds; $($missing.Count) not in catalog yet." -ForegroundColor Cyan
if ($missing.Count -gt 0) {
    Write-Host "Not in catalog (publish first): $($missing -join ', ')" -ForegroundColor Yellow
}

if ($DryRun) {
    Write-Host "[DryRun] Would set Everyone (ACM) on $($catalogIds.Count) catalog app(s)" -ForegroundColor DarkGray
    exit 0
}

Connect-FleetTeamsAdmin

$updated = 0
$failed = [System.Collections.Generic.List[string]]::new()
$index = 0
foreach ($teamsAppId in $catalogIds) {
    $index++
    try {
        $result = Add-FleetAppTenantAvailability -TeamsAppId $teamsAppId -AllowEveryone -SkipConnect
        if ($result.Success) {
            $updated++
        } else {
            $failed.Add($teamsAppId)
        }
    } catch {
        Write-Host "  [FAIL] $teamsAppId : $($_.Exception.Message)" -ForegroundColor Red
        $failed.Add($teamsAppId)
    }
    if ($index -lt $catalogIds.Count -and $DelayMs -gt 0) {
        Start-Sleep -Milliseconds $DelayMs
    }
}

Write-Host "Updated availability for $updated/$($catalogIds.Count) fleet catalog app(s)." -ForegroundColor Green
if ($failed.Count -gt 0) {
    Write-Host "Failed ids ($($failed.Count)): $($failed -join ', ')" -ForegroundColor Yellow
    Write-Host 'Wait 5-10 minutes for AAD throttle to clear, then resume:' -ForegroundColor Gray
    Write-Host "  pwsh -File Scripts/Enable-AllFleetAppsInTenantPolicy.ps1 -TeamsAppIds '$($failed -join ',')'" -ForegroundColor Gray
    exit 1
}
