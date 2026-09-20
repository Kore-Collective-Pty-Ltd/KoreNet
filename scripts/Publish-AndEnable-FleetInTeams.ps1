#Requires -Version 7.0
<#
.SYNOPSIS
  Publish all fleet Copilot ZIPs to the tenant catalog and enable them in Teams + M365 Copilot.

.DESCRIPTION
  Catalog publish alone does not surface LOB agents to users. This script:
    1. Publishes all production *-copilot-manifest-v*.zip packages (v80.0.4+)
    2. Adds each app to the Global Teams permission policy (catalog teamsAppId)
    3. Installs each app in personal scope for the target user(s)

  Requires delegated Graph sign-in (device code) and Microsoft Teams admin module.

.EXAMPLE
  pwsh -File Scripts/Publish-AndEnable-FleetInTeams.ps1
  pwsh -File Scripts/Publish-AndEnable-FleetInTeams.ps1 -SkipPublish -UserPrincipalName bryan@korenet.cloud
#>
[CmdletBinding()]
param(
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [switch]$SkipPublish,
    [string]$Agent = ''
)

$env:AZURE_DEVICE_CODE_TIMEOUT = '900'
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$deployScript = Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1'
$enableScript = Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1'
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'

if (-not $SkipPublish) {
    Write-Host "`n=== [1/2] Publish fleet packages to tenant catalog ===" -ForegroundColor Cyan
    if ($Agent) {
        & $deployScript -SkipBuild -CopilotProduction -Agent $Agent
    } else {
        & $deployScript -SkipBuild -CopilotProduction
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[WARN] Some catalog publishes failed [byte 0x9d] continuing with enable for published apps." -ForegroundColor Yellow
    }
} else {
    Write-Host "`n=== [1/2] Skipping catalog publish (-SkipPublish) ===" -ForegroundColor DarkGray
}

$slugs = Get-ChildItem $manifestRoot -Directory |
    Where-Object {
        $_.Name -ne 'production_zips' -and
        (Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json'))
    } |
    ForEach-Object { $_.Name } |
    Sort-Object

if ($Agent) {
    $slugs = @($slugs | Where-Object { $_ -eq $Agent })
    if (-not $slugs) { throw "Agent slug not found: $Agent" }
}

Write-Host "`n=== [2/2] Enable $($slugs.Count) agent(s) in Teams + Copilot ===" -ForegroundColor Cyan
Write-Host "Target users: $($UserPrincipalName -join ', ')" -ForegroundColor Gray
Write-Host "One Graph sign-in covers all agents (device code, up to 15 minutes)." -ForegroundColor Gray
& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Full

$enabled = 0
$failed = @()
foreach ($slug in $slugs) {
    Write-Host "`n--- $slug ---" -ForegroundColor Magenta
    try {
        & $enableScript -Agent $slug -UserPrincipalName $UserPrincipalName -SkipGraphAuth
        $enabled++
    } catch {
        $failed += [pscustomobject]@{ slug = $slug; error = $_.Exception.Message }
        Write-Host "  [FAIL] $slug : $($_.Exception.Message)" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 750
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Enabled : $enabled / $($slugs.Count)" -ForegroundColor $(if ($failed.Count -eq 0) { 'Green' } else { 'Yellow' })
if ($failed.Count -gt 0) {
    Write-Host "Failed  : $($failed.Count)" -ForegroundColor Red
    $failed | ForEach-Object { Write-Host "  - $($_.slug): $($_.error)" -ForegroundColor DarkYellow }
    exit 1
}

Write-Host @"

Agents should appear within ~15 minutes:
  Teams  : Apps > Built for your org > search agent name
  Copilot: Copilot > Agents > search agent name (e.g. Tokoloshe)

If still missing: Teams Admin Center > Manage apps > assign Users and groups for each app.

"@ -ForegroundColor Green
