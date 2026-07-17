#Requires -Version 7.0
<#
.SYNOPSIS
  Install every production KoreNet fleet agent app into the KoreNet team.

.DESCRIPTION
  For each agent in MSTeamsNotification.Module/fleet-registry.json:
    1. Resolves the tenant-catalog teamsAppId from the manifest externalId (botId)
    2. Checks whether the app is already installed in the target team
    3. Installs it via POST /teams/{teamId}/installedApps when missing

  Idempotent: safe to re-run; already-installed apps are skipped.
  Requires delegated Graph scopes: AppCatalog.Read.All, TeamsAppInstallation.ReadWriteForTeam.
  (Teams app install/publish APIs are delegated-only; app-only tokens get 403.)

.PARAMETER TeamId
  Target team. Defaults to the KoreNet team (fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4).

.PARAMETER Agents
  Optional subset of agent folder slugs. Default: all agents in the registry.

.PARAMETER DryRun
  Resolve + report only; no installs.

.EXAMPLE
  pwsh -File Scripts/Install-FleetAppsToTeam.ps1
  pwsh -File Scripts/Install-FleetAppsToTeam.ps1 -Agents tokoloshe,sentinel -DryRun
#>
[CmdletBinding()]
param(
    [string]$TeamId = 'fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4',
    [string[]]$Agents = @(),
    [switch]$DryRun,
    [switch]$SkipGraphAuth
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$registryPath = Join-Path $root 'MSTeamsNotification.Module/fleet-registry.json'
if (-not (Test-Path $registryPath)) { throw "Fleet registry not found: $registryPath" }

# ── Graph session (delegated; device code) ─────────────────────────────────────
if (-not $SkipGraphAuth) {
    if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
        Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
    }
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
    $need = @('AppCatalog.Read.All', 'TeamsAppInstallation.ReadWriteForTeam')
    $ctx = Get-MgContext -ErrorAction SilentlyContinue
    $hasAll = $ctx -and -not ($need | Where-Object { $ctx.Scopes -notcontains $_ })
    if (-not $hasAll) {
        Write-Host 'Graph sign-in required (device code). Open https://login.microsoft.com/device' -ForegroundColor Yellow
        $env:AZURE_DEVICE_CODE_TIMEOUT = '900'
        Connect-MgGraph -Scopes ($need -join ',') -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
    }
}

# ── Load fleet ────────────────────────────────────────────────────────────────
$registry = Get-Content $registryPath -Raw -Encoding utf8 | ConvertFrom-Json
$fleet = @($registry.agents)
if ($Agents.Count -gt 0) { $fleet = @($fleet | Where-Object { $Agents -contains $_.folder }) }
if ($fleet.Count -eq 0) { throw 'No agents matched.' }

Write-Host "`n==> Installing $($fleet.Count) fleet app(s) into team $TeamId" -ForegroundColor Cyan

# ── Build catalog index once (externalId -> teamsAppId) ──────────────────────
$catalog = @{}
$next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($app in @($page.value)) {
        if ($app.externalId -and -not $catalog.ContainsKey($app.externalId)) {
            $catalog[$app.externalId] = $app
        }
    }
    $next = $page.'@odata.nextLink'
}
Write-Host "Catalog: $($catalog.Count) organization apps indexed"

# ── Current team installations (teamsAppId set) ──────────────────────────────
$installed = @{}
$next = "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps?`$expand=teamsApp"
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($inst in @($page.value)) {
        if ($inst.teamsApp.id) { $installed[$inst.teamsApp.id] = $true }
    }
    $next = $page.'@odata.nextLink'
}
Write-Host "Team currently has $($installed.Count) installed apps"

# ── Install loop ──────────────────────────────────────────────────────────────
$ok = 0; $skip = 0; $missing = 0; $failed = 0
foreach ($agent in ($fleet | Sort-Object shortName)) {
    $botId = [string]$agent.botId
    $name = [string]$agent.shortName
    $app = $catalog[$botId]

    if (-not $app) {
        $missing++
        Write-Host ("  [NO CATALOG] {0,-26} externalId={1}" -f $name, $botId) -ForegroundColor Yellow
        continue
    }
    if ($installed.ContainsKey($app.id)) {
        $skip++
        Write-Host ("  [installed ] {0,-26} {1}" -f $name, $app.id) -ForegroundColor DarkGray
        continue
    }
    if ($DryRun) {
        Write-Host ("  [plan      ] {0,-26} would install {1}" -f $name, $app.id) -ForegroundColor Cyan
        continue
    }
    try {
        $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)" } | ConvertTo-Json
        Invoke-MgGraphRequest -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps" -Body $body -ContentType 'application/json' | Out-Null
        $ok++
        Write-Host ("  [INSTALLED ] {0,-26} {1}" -f $name, $app.id) -ForegroundColor Green
    } catch {
        $failed++
        Write-Host ("  [FAIL      ] {0,-26} {1}" -f $name, $_.Exception.Message) -ForegroundColor Red
    }
}

Write-Host "`nSummary: installed=$ok already=$skip noCatalogEntry=$missing failed=$failed total=$($fleet.Count)" -ForegroundColor Cyan
if ($missing -gt 0) {
    Write-Host 'Apps without catalog entries need publishing first: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1' -ForegroundColor Yellow
}
exit ($failed -gt 0 ? 1 : 0)
