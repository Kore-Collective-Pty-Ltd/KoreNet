#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Run remaining fleet phases (2, 4, 5, 6) in parallel.

.EXAMPLE
    .\Run-FleetPhasesParallel.ps1 -DryRun
    .\Run-FleetPhasesParallel.ps1 -ExecuteAll
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$ExecuteAll,
    [int]$IdentityWorkers = 20
)

$ErrorActionPreference = 'Continue'
$RepoRoot = Split-Path $PSScriptRoot -Parent
Set-Location $RepoRoot

Write-Host "`n==> KoreNet Fleet Phases 2+4+5+6 (parallel)" -ForegroundColor Cyan

$jobs = @()

# Phase 2 - Identity (SAIB parallel)
$jobs += Start-Job -Name 'Phase2-Identity' -ScriptBlock {
    param($root, $workers, $dry, $execute)
    Set-Location $root
    if ($dry) {
        & "$root/Scripts/provision_agent_identity.ps1" -DryRun
    } else {
        if ($execute) {
            & (Join-Path $root 'Scripts\Start-FleetSaibParallel.ps1') -Workers $workers -PushKeyVault -SkipMcpStart
        } else {
            & (Join-Path $root 'Scripts\Start-FleetSaibParallel.ps1') -Workers $workers -SkipMcpStart
        }
    }
} -ArgumentList $RepoRoot, $IdentityWorkers, $DryRun, $ExecuteAll

# Phase 4 - MCP fleet embed
$jobs += Start-Job -Name 'Phase4-MCP' -ScriptBlock {
    param($root, $dry)
    Set-Location $root
    if ($dry) {
        Write-Output 'DryRun: MCP startup skipped'
        return
    }
    & (Join-Path $root 'infra\mcp-watchdog\start-mcp-servers.ps1')
    if ($LASTEXITCODE -ne 0) {
        throw "MCP startup failed with exit code $LASTEXITCODE"
    }
} -ArgumentList $RepoRoot, $DryRun

# Phase 5 - Channel registration (dry-run unless ExecuteAll)
$jobs += Start-Job -Name 'Phase5-Channels' -ScriptBlock {
    param($root, $execute)
    Set-Location $root
  if ($execute) {
        & "$root/Scripts/Register-AzureBotFleetChannels.ps1"
    } else {
        & "$root/Scripts/Register-AzureBotFleetChannels.ps1" -DryRun
    }
} -ArgumentList $RepoRoot, $ExecuteAll

# Phase 6 - Training quorum
$jobs += Start-Job -Name 'Phase6-Training' -ScriptBlock {
    param($root, $execute)
    Set-Location $root
    if ($execute) {
        & "$root/Scripts/Run-FleetTrainingQuorum.ps1" -ExecuteAttestation -ExecuteDryRun
    } else {
        & "$root/Scripts/Run-FleetTrainingQuorum.ps1"
    }
} -ArgumentList $RepoRoot, $ExecuteAll

Write-Host "Started $($jobs.Count) parallel jobs..." -ForegroundColor Gray
Wait-Job $jobs | Out-Null

foreach ($job in $jobs) {
    Write-Host "`n--- $($job.Name) ---" -ForegroundColor Magenta
    Receive-Job $job
    Remove-Job $job
}

Write-Host "`n==> Parallel phase run complete" -ForegroundColor Cyan
if (-not $ExecuteAll) {
    Write-Host "Re-run with -ExecuteAll to publish attestation, Azure Bot channels, and live Key Vault writes." -ForegroundColor Yellow
}
