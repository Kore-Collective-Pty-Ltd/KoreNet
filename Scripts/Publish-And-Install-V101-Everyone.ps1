#Requires -Version 7.0
<#
.SYNOPSIS
  KoreNet fleet v101.0.0 PUBLISH + INSTALL-FOR-EVERYONE command book.

.DESCRIPTION
  One interactive admin sign-in, then end-to-end:
    1. Publishes every v101.0.0 declarative-agent ZIP to the tenant catalog
       (Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction).
       -SkipBuild is used because the v101.0.0 ZIPs were already built by
       Build-AgentManifests.ps1 -NewVersion 101.0.0.
    2. Installs every published fleet agent for EVERYONE via App Centric
       Management (Enable-AllFleetAgentsInTenant.ps1 -Everyone).
    3. Installs EVERY organization Teams app (fleet + any other LOB app) for
       EVERYONE (Enable-AllTenantTeamsAppsForEveryone.ps1 -Everyone).

  -Everyone assigns org-wide (current AND future users) so it covers all M365
  users including the KoreNet Docs team — no per-user enumeration needed.

  This is a LIVE, interactive Microsoft Graph + Teams admin operation. Run it in
  YOUR OWN PowerShell so you can complete the device-code sign-in (the agent
  shell times out before sign-in finishes). Requires Teams Service Admin /
  Global Admin with AppCatalog.ReadWrite.All, TeamsAppInstallation.ReadWriteForUser,
  User.Read.All. Allow ~15 min for Teams/Copilot propagation after it completes.

.PARAMETER DryRun
  Preview every step (publish list + enablement classification) without changing
  anything in the tenant.

.PARAMETER SkipPublish
  Skip catalog publish; only run the install-for-everyone steps.

.EXAMPLE
  # Preview the whole flow, change nothing:
  pwsh -File Scripts/Publish-And-Install-V101-Everyone.ps1 -DryRun

.EXAMPLE
  # Full publish + install for everyone (interactive admin sign-in):
  pwsh -File Scripts/Publish-And-Install-V101-Everyone.ps1
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$SkipPublish
)

$ErrorActionPreference = 'Stop'
$connectScript = Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1'
$deployScript = Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1'
$enableFleet = Join-Path $PSScriptRoot 'Enable-AllFleetAgentsInTenant.ps1'
$enableAllApps = Join-Path $PSScriptRoot 'Enable-AllTenantTeamsAppsForEveryone.ps1'

foreach ($s in @($connectScript, $deployScript, $enableFleet, $enableAllApps)) {
    if (-not (Test-Path $s)) { throw "Missing required script: $s" }
}

Write-Host '============================================================' -ForegroundColor Cyan
Write-Host ' KoreNet v101.0.0 PUBLISH + INSTALL-FOR-EVERYONE command book' -ForegroundColor Cyan
Write-Host ('  DryRun={0}  SkipPublish={1}' -f [bool]$DryRun, [bool]$SkipPublish) -ForegroundColor Cyan
Write-Host '============================================================' -ForegroundColor Cyan

# --- 1. Single interactive admin sign-in ------------------------------------
Write-Host "`n[1/4] Microsoft Graph admin sign-in (device code)..." -ForegroundColor Yellow
& $connectScript -Mode Full
$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $ctx) { throw 'Graph sign-in did not complete; aborting.' }
Write-Host "  Signed in as: $($ctx.Account)" -ForegroundColor Green

# --- 2. Publish all v101.0.0 agent ZIPs -------------------------------------
if ($SkipPublish) {
    Write-Host "`n[2/4] Publish SKIPPED (-SkipPublish)." -ForegroundColor DarkYellow
} else {
    Write-Host "`n[2/4] Publishing v101.0.0 agent ZIPs to tenant catalog..." -ForegroundColor Yellow
    if ($DryRun) {
        & $deployScript -SkipBuild -CopilotProduction -DryRun
    } else {
        & $deployScript -SkipBuild -CopilotProduction
    }
}

# --- 3. Install every fleet agent for EVERYONE ------------------------------
Write-Host "`n[3/4] Installing fleet agents for EVERYONE (ACM)..." -ForegroundColor Yellow
if ($DryRun) {
    & $enableFleet -Everyone -SkipGraphAuth -DryRun
} else {
    & $enableFleet -Everyone -SkipGraphAuth
}

# --- 4. Install ALL org Teams apps for EVERYONE -----------------------------
Write-Host "`n[4/4] Installing ALL tenant Teams apps for EVERYONE (ACM)..." -ForegroundColor Yellow
if ($DryRun) {
    & $enableAllApps -Everyone -SkipGraphAuth -DryRun
} else {
    & $enableAllApps -Everyone -SkipGraphAuth
}

Write-Host "`n============================================================" -ForegroundColor Green
if ($DryRun) {
    Write-Host ' DRY RUN complete — no tenant changes were made.' -ForegroundColor Green
} else {
    Write-Host ' DONE. Allow ~15 minutes for Teams / M365 Copilot propagation.' -ForegroundColor Green
    Write-Host ' Every M365 user (incl. KoreNet Docs) will see the v101.0.0 fleet' -ForegroundColor Green
    Write-Host ' agents + all org Teams apps in Teams and Copilot.' -ForegroundColor Green
}
Write-Host '============================================================' -ForegroundColor Green
