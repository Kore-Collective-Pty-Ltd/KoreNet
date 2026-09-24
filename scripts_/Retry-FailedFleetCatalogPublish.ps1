#Requires -Version 7.0
<#
.SYNOPSIS
  Rebuild and republish fleet agents that failed the last catalog deploy.
#>
[CmdletBinding()]
param(
    [string[]]$Agents = @(
        'ananzi', 'captain-balto', 'copilot-prime', 'emperor-satoshi', 'eternal-dragon-kingdom',
        'frontliners', 'general-benjii', 'hardkore-team', 'livinci-codex', 'the-scribe', 'the-tart'
    ),
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$moduleDir = Join-Path $root 'MSTeamsNotification.Module'
$deployScript = Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1'

Write-Host "`n=== Retry failed fleet catalog publishes ($($Agents.Count) agents) ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    Write-Host "`n[1/2] Rebuilding ZIPs (RAI-safe v80.0.4)..." -ForegroundColor Yellow
    foreach ($slug in $Agents) {
        Write-Host "  Build: $slug" -ForegroundColor Gray
        Push-Location $moduleDir
        try {
            & (Join-Path $moduleDir 'Build-AgentManifests.ps1') -Agent $slug
            if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests failed for $slug" }
        } finally { Pop-Location }
    }
} else {
    Write-Host "`n[1/2] Skipping rebuild (-SkipBuild)" -ForegroundColor DarkGray
}

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Publish

Write-Host "`n[2/2] Publishing to tenant catalog..." -ForegroundColor Yellow
$ok = 0
$skip = 0
$fail = @()
foreach ($slug in $Agents) {
    Write-Host "`n--- $slug ---" -ForegroundColor Magenta
    & $deployScript -SkipBuild -CopilotProduction -Agent $slug
    if ($LASTEXITCODE -eq 0) {
        $ok++
    } else {
        $fail += $slug
    }
    Start-Sleep -Seconds 2
}

Write-Host "`n=== RETRY SUMMARY ===" -ForegroundColor White
Write-Host "Attempted: $($Agents.Count)  OK exit: $ok  Failed: $($fail.Count)"
if ($fail.Count -gt 0) {
    Write-Host "Still failing: $($fail -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "All retried agents published." -ForegroundColor Green
