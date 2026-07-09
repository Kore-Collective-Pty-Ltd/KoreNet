#Requires -Version 7.0
<#
.SYNOPSIS
  Ensure EVERY KoreNet fleet agent is enabled (tenant catalog + personal install)
  in Teams / M365 Copilot, and report / enable any that are missing.

.DESCRIPTION
  One Graph sign-in, then for every agent manifest under
  MSTeamsNotification.Module/TeamsAgentManifests/<agent>/manifest.json this script:

    1. Reads the agent's catalog externalId (manifest.id) + short name (manifest.name.short).
    2. Classifies it against the live tenant state:
         PUBLISHED?  -> is there an organization-catalog app with that externalId
         INSTALLED?  -> is it installed in the target user's personal scope
       => ENABLED (published + installed) or NOT-ENABLED.
    3. Prints a per-agent report.
    4. For every NOT-ENABLED agent (unless -DryRun) it invokes
       Enable-FleetAgentInTenant.ps1 -SkipGraphAuth (idempotent: re-applying an
       already-enabled agent is a safe no-op via ACM assignment + install pin).

  Enabling a fleet agent in the tenant is a LIVE, interactive Microsoft Graph admin
  operation. Run this in your own PowerShell so you can complete the device-code
  sign-in (the Cursor/agent shell typically times out before sign-in finishes).

.PARAMETER UserPrincipalName
  User(s) to install / assign apps for. Defaults to bryan@korenet.cloud.

.PARAMETER Agents
  Optional subset of agent folder names to process. Default: all manifest folders.

.PARAMETER DryRun
  Report the enabled / not-enabled classification only; do not change anything.

.PARAMETER SkipGraphAuth
  Reuse an existing Get-MgContext session instead of signing in again.

.PARAMETER PublishMissing
  For agents absent from the tenant catalog, also run Deploy-TeamsFleetToTenant.ps1
  to publish them before enabling (otherwise they are reported as NEEDS-PUBLISH).

.EXAMPLE
  # 1) See what is / isn't enabled without changing anything:
  pwsh -File Scripts/Enable-AllFleetAgentsInTenant.ps1 -DryRun

.EXAMPLE
  # 2) Enable every agent that isn't already enabled (one sign-in):
  pwsh -File Scripts/Enable-AllFleetAgentsInTenant.ps1

.EXAMPLE
  # 3) Enable + publish anything missing from the catalog too:
  pwsh -File Scripts/Enable-AllFleetAgentsInTenant.ps1 -PublishMissing
#>
[CmdletBinding()]
param(
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [string[]]$Agents,
    [switch]$DryRun,
    [switch]$SkipGraphAuth,
    [switch]$PublishMissing
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'
$enableScript = Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1'
$deployScript = Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1'
$connectScript = Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1'

if (-not (Test-Path $enableScript)) { throw "Missing $enableScript" }
if (-not (Test-Path $manifestRoot)) { throw "Missing manifest root: $manifestRoot" }

# --- 1. Discover the fleet from the manifest folders ------------------------
$agentDirs = Get-ChildItem $manifestRoot -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') } |
    Sort-Object Name
if ($Agents) {
    $agentDirs = $agentDirs | Where-Object { $Agents -contains $_.Name }
}

$fleet = foreach ($dir in $agentDirs) {
    $mfPath = Join-Path $dir.FullName 'manifest.json'
    try {
        $mf = Get-Content $mfPath -Raw -Encoding utf8 | ConvertFrom-Json
        [pscustomobject]@{
            Agent      = $dir.Name
            ExternalId = [string]$mf.id
            ShortName  = [string]$mf.name.short
            Version    = [string]$mf.version
        }
    } catch {
        Write-Warning "Skipping $($dir.Name): unreadable manifest ($($_.Exception.Message))"
    }
}
Write-Host "Fleet agents discovered: $($fleet.Count)" -ForegroundColor Cyan

# --- 2. Graph sign-in (once) ------------------------------------------------
if (-not $SkipGraphAuth) {
    & $connectScript -Mode Full
}
$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $ctx) {
    throw @"
No authenticated Microsoft Graph session. This script performs live tenant admin
operations and must sign in first. Run in your own PowerShell:

    pwsh -File Scripts/Connect-FleetGraphSession.ps1 -Mode Full

(complete the device-code sign-in as an admin with AppCatalog.ReadWrite.All,
TeamsAppInstallation.ReadWriteForUser, User.Read.All), then re-run this script.
"@
}

# --- 3. Snapshot live tenant state (one round-trip each) --------------------
function Get-TenantCatalogExternalIds {
    $ids = @{}
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            $ext = [string]$app.externalId
            if ($ext) { $ids[$ext] = [string]$app.id }   # externalId -> teamsAppId
        }
        $next = $page.'@odata.nextLink'
    }
    return $ids
}

function Get-UserInstalledExternalIds {
    param([string]$Upn)
    $ids = @{}
    $uri = "https://graph.microsoft.com/v1.0/users/$Upn/teamwork/installedApps?`$expand=teamsApp&`$filter=teamsApp/distributionMethod eq 'organization'"
    while ($uri) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $uri
        foreach ($row in @($page.value)) {
            $ext = [string]$row.teamsApp.externalId
            if ($ext) { $ids[$ext] = $true }
        }
        $uri = $page.'@odata.nextLink'
    }
    return $ids
}

Write-Host 'Reading tenant catalog + user installs...' -ForegroundColor Gray
$catalog = Get-TenantCatalogExternalIds
$installedByUser = @{}
foreach ($upn in $UserPrincipalName) {
    $installedByUser[$upn] = Get-UserInstalledExternalIds -Upn $upn
}

# --- 4. Classify + enable ---------------------------------------------------
$report = @()
foreach ($a in $fleet) {
    $published = $catalog.ContainsKey($a.ExternalId)
    $installedEverywhere = $true
    foreach ($upn in $UserPrincipalName) {
        if (-not $installedByUser[$upn].ContainsKey($a.ExternalId)) { $installedEverywhere = $false }
    }
    $state =
        if (-not $published) { 'NEEDS-PUBLISH' }
        elseif ($installedEverywhere) { 'ENABLED' }
        else { 'NEEDS-INSTALL' }

    $report += [pscustomobject]@{
        Agent      = $a.Agent
        ShortName  = $a.ShortName
        State      = $state
        ExternalId = $a.ExternalId
    }
}

Write-Host "`n=== Fleet tenant enablement report ===" -ForegroundColor Cyan
$report | Sort-Object State, Agent |
    Format-Table Agent, ShortName, State -AutoSize | Out-String | Write-Host

$enabledCount = @($report | Where-Object State -eq 'ENABLED').Count
$needInstall  = @($report | Where-Object State -eq 'NEEDS-INSTALL')
$needPublish  = @($report | Where-Object State -eq 'NEEDS-PUBLISH')
Write-Host ("Summary: ENABLED={0}  NEEDS-INSTALL={1}  NEEDS-PUBLISH={2}  (total {3})" -f `
        $enabledCount, $needInstall.Count, $needPublish.Count, $report.Count) -ForegroundColor Cyan

if ($DryRun) {
    Write-Host "`n-DryRun: no changes made." -ForegroundColor Yellow
    return
}

$results = @{ Enabled = @(); Published = @(); Failed = @() }
$toProcess = @($report | Where-Object { $_.State -ne 'ENABLED' })
if (-not $toProcess) {
    Write-Host "`nAll $($report.Count) fleet agents already enabled. Nothing to do." -ForegroundColor Green
    return
}

foreach ($item in $toProcess) {
    Write-Host "`n--- Enabling $($item.Agent) ($($item.State)) ---" -ForegroundColor Cyan
    try {
        if ($item.State -eq 'NEEDS-PUBLISH') {
            if ($PublishMissing) {
                if (-not (Test-Path $deployScript)) { throw "Missing $deployScript to publish" }
                & $deployScript -SkipBuild -CopilotProduction -Agent $item.Agent
                $results.Published += $item.Agent
            } else {
                Write-Host "  [SKIP] Not in tenant catalog. Re-run with -PublishMissing to publish it." -ForegroundColor DarkYellow
                $results.Failed += "$($item.Agent) (needs publish)"
                continue
            }
        }
        & $enableScript -Agent $item.Agent -UserPrincipalName $UserPrincipalName -SkipGraphAuth
        $results.Enabled += $item.Agent
    } catch {
        Write-Host "  [FAIL] $($item.Agent): $($_.Exception.Message)" -ForegroundColor Red
        $results.Failed += "$($item.Agent) ($($_.Exception.Message))"
    }
}

Write-Host "`n=== Done ===" -ForegroundColor Cyan
Write-Host ("Enabled now:   {0}" -f $results.Enabled.Count) -ForegroundColor Green
if ($results.Published.Count) { Write-Host ("Published:     {0}" -f ($results.Published -join ', ')) -ForegroundColor Green }
if ($results.Failed.Count) {
    Write-Host ("Failed/skipped: {0}" -f $results.Failed.Count) -ForegroundColor Red
    $results.Failed | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}
Write-Host 'All targeted fleet agents enabled. Allow ~15 minutes for Teams/Copilot propagation.' -ForegroundColor Green
