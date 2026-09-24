#Requires -Version 7.0
<#
.SYNOPSIS
  Report tenant catalog version coverage and personal-scope installs for fleet agents.
#>
[CmdletBinding()]
param(
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud')
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Full

$sampleManifest = Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'manifest.json')) } |
    Select-Object -First 1
$currentVersion = '80.0.4'
if ($sampleManifest) {
    try {
        $currentVersion = (Get-Content (Join-Path $sampleManifest.FullName 'manifest.json') -Raw | ConvertFrom-Json).version
    } catch { }
}

$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$all = @()
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    $all += @($page.value)
    $next = $page.'@odata.nextLink'
}

$expected = @{}
Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'manifest.json')) } |
    ForEach-Object {
        $m = Get-Content (Join-Path $_.FullName 'manifest.json') -Raw | ConvertFrom-Json
        if ($m.id) {
            $expected[$m.id] = [pscustomobject]@{
                folder = $_.Name
                short  = [string]$m.name.short
                version = [string]$m.version
                teamsAppId = $null
            }
        }
    }

$current = [System.Collections.Generic.List[string]]::new()
$old = [System.Collections.Generic.List[object]]::new()
$absent = [System.Collections.Generic.List[string]]::new()

foreach ($id in $expected.Keys) {
    $meta = $expected[$id]
    $app = @($all | Where-Object { $_.externalId -eq $id })
    if (-not $app) { $app = @($all | Where-Object { $_.displayName -eq $meta.short }) }
    if (-not $app) {
        $absent.Add($meta.folder)
        continue
    }
    $meta.teamsAppId = [string]$app[0].id
    $pub = @($app[0].appDefinitions | Where-Object { $_.publishingState -eq 'published' })
    $versions = @($pub | ForEach-Object { $_.version } | Select-Object -Unique)
    $targetVersion = if ($meta.version) { $meta.version } else { $currentVersion }
    $isCurrent = $versions -contains $targetVersion
    if ($isCurrent) { $current.Add($meta.folder) }
    else { $old.Add([pscustomobject]@{ folder = $meta.folder; versions = ($versions -join ', ') }) }
}

$enableByUser = @{}
foreach ($upn in $UserPrincipalName) {
    $installed = [System.Collections.Generic.List[string]]::new()
    $missing = [System.Collections.Generic.List[string]]::new()
    $uri = "https://graph.microsoft.com/v1.0/users/$upn/teamwork/installedApps?`$expand=teamsApp&`$filter=teamsApp/distributionMethod eq 'organization'"
    $pages = @()
    while ($uri) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $uri
        $pages += @($page.value)
        $uri = $page.'@odata.nextLink'
    }
    $installedExternalIds = @{}
    foreach ($row in $pages) {
        $ext = [string]$row.teamsApp.externalId
        if ($ext) { $installedExternalIds[$ext] = [string]$row.teamsApp.displayName }
    }
    foreach ($id in $expected.Keys) {
        $folder = $expected[$id].folder
        if ($installedExternalIds.ContainsKey($id)) { $installed.Add($folder) }
        elseif ($current -contains $folder) { $missing.Add($folder) }
    }
    $enableByUser[$upn] = [pscustomobject]@{
        installedFleetAgents = @($installed | Sort-Object)
        installedCount       = $installed.Count
        missingFromPersonal  = @($missing | Sort-Object)
        missingCount         = $missing.Count
    }
}

$report = [pscustomobject]@{
    checkedAt              = (Get-Date).ToUniversalTime().ToString('o')
    graphAccount           = (Get-MgContext).Account
    expectedProduction     = $expected.Count
    tenantCatalogApps      = $all.Count
    teamsCurrentV80        = $current.Count
    teamsAnyVersion        = $expected.Count - $absent.Count
    teamsAbsent            = $absent.Count
    currentManifestVersion = $currentVersion
    currentAgents          = @($current | Sort-Object)
    absentAgents           = @($absent | Sort-Object)
    oldVersionAgents       = @($old | Sort-Object folder)
    enablement             = $enableByUser
}

Write-Host "`n=== FLEET TENANT + ENABLE STATUS ===" -ForegroundColor Cyan
Write-Host "Account: $($report.graphAccount)" -ForegroundColor Gray
Write-Host "Catalog v$currentVersion : $($report.teamsCurrentV80)/$($report.expectedProduction)" -ForegroundColor $(if ($report.teamsAbsent -eq 0) { 'Green' } else { 'Yellow' })
if ($report.absentAgents.Count -gt 0) {
    Write-Host "Absent from catalog: $($report.absentAgents -join ', ')" -ForegroundColor Red
}
if ($report.oldVersionAgents.Count -gt 0) {
    Write-Host "Old catalog version: $($report.oldVersionAgents.folder -join ', ')" -ForegroundColor Yellow
}
foreach ($upn in $UserPrincipalName) {
    $e = $enableByUser[$upn]
    Write-Host "Personal install ($upn): $($e.installedCount)/$($report.teamsCurrentV80)" -ForegroundColor $(if ($e.missingCount -eq 0 -and $e.installedCount -ge $report.teamsCurrentV80) { 'Green' } else { 'Yellow' })
    if ($e.missingCount -gt 0 -and $e.missingCount -le 15) {
        Write-Host "  Not installed: $($e.missingFromPersonal -join ', ')" -ForegroundColor DarkYellow
    } elseif ($e.missingCount -gt 15) {
        Write-Host "  Not installed: $($e.missingCount) agents (first 10: $($e.missingFromPersonal | Select-Object -First 10 -join ', '))" -ForegroundColor DarkYellow
    }
}

$report | ConvertTo-Json -Depth 6

if ($report.teamsAbsent -gt 0 -or ($enableByUser.Values | Where-Object { $_.missingCount -gt 0 })) { exit 1 }
exit 0
