#Requires -Version 7.0
<#
.SYNOPSIS
  Publish and enable specific fleet agents in Teams + M365 Copilot.

.EXAMPLE
  pwsh -File Scripts/Publish-AndEnable-FleetAgents.ps1 -Agents tokoloshe,emperor-satoshi -UserPrincipalName bryan@korenet.cloud
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string[]]$Agents,
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [string]$NewVersion = '80.0.5',
    [switch]$SkipPublish,
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$Agents = @(
    $Agents |
    ForEach-Object { $_ -split ',' } |
    ForEach-Object { $_.Trim() } |
    Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
)
if ($Agents.Count -eq 0) { throw 'No agents specified. Example: -Agents tokoloshe,emperor-satoshi' }

$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$moduleDir = Join-Path $root 'MSTeamsNotification.Module'

Write-Host "`n=== Publish + enable: $($Agents -join ', ') ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    foreach ($slug in $Agents) {
        Write-Host "`n[build] $slug" -ForegroundColor Yellow
        Push-Location $moduleDir
        try {
            & (Join-Path $moduleDir 'Build-AgentManifests.ps1') -Agent $slug -NewVersion $NewVersion
            if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build failed for $slug" }
        } finally { Pop-Location }
    }
}

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Full

if (-not $SkipPublish) {
    foreach ($slug in $Agents) {
        Write-Host "`n[publish] $slug" -ForegroundColor Yellow
        & (Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1') -SkipBuild -CopilotProduction -Agent $slug
        if ($LASTEXITCODE -ne 0) {
            Write-Host "  [WARN] Catalog publish failed for $slug - trying enable if already in catalog." -ForegroundColor Yellow
        }
    }
}

$enabled = 0
$failed = @()
foreach ($slug in $Agents) {
    Write-Host "`n[enable] $slug" -ForegroundColor Yellow
    try {
        & (Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1') -Agent $slug -UserPrincipalName $UserPrincipalName -SkipGraphAuth
        $enabled++
    } catch {
        $failed += $slug
        Write-Host "  [FAIL] $slug : $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host "`n=== DONE ===" -ForegroundColor White
Write-Host "Enabled: $enabled / $($Agents.Count)"
if ($failed.Count -gt 0) {
    Write-Host "Failed enable: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}

Write-Host @"

Search in Teams: Apps > Built for your org > Tokoloshe / Emperor Satoshi
Search in Copilot: Copilot > Agents > same names (wait ~15 min after enable)

"@ -ForegroundColor Green
