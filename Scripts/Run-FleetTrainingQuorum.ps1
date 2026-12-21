#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Phase 6 ? Fleet training quorum: verify manifest training + publish attestation audit.

.DESCRIPTION
    1. Validates all 30 production agent manifests include training markers
    2. POSTs training attestation to /api/v1/fleet/governance/training/attest
    3. Runs governance dry-run for routable quorum count

.EXAMPLE
    .\Run-FleetTrainingQuorum.ps1 -ExecuteAttestation
    .\Run-FleetTrainingQuorum.ps1 -ExecuteDryRun   # uses GoDaddy korenetcloud mTLS
#>
[CmdletBinding()]
param(
    [string]$ApiBaseUrl = "https://api.korenet.cloud",
    [string]$GovernanceProbeKey = "sovereign-fleet-readiness",
    [switch]$RefreshGodaddyCert,
    [switch]$ExecuteAttestation,
    [switch]$ExecuteDryRun,
    [switch]$SkipDryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$ManifestRoot = Join-Path $RepoRoot "MSTeamsNotification.Module\TeamsAgentManifests"
$RegistryJson = Join-Path $RepoRoot "MSTeamsNotification.Module\fleet-registry.json"
$CorrelationId = "TRAINING-QUORUM-$(Get-Date -Format 'yyyyMMdd-HHmmss')"

function Invoke-FleetGovernanceApi {
    param(
        [ValidateSet('dry-run', 'attest')]
        [string]$Action,
        [string]$BodyJson = ""
    )
    $pyArgs = @(
        "$RepoRoot/Scripts/invoke_fleet_governance_mtls.py",
        "--api-base", $ApiBaseUrl,
        "--correlation-id", $CorrelationId,
        "--governance-probe", $GovernanceProbeKey,
        "--action", $Action
    )
    if ($RefreshGodaddyCert) { $pyArgs += "--refresh-cert" }
    if ($Action -eq 'attest' -and $BodyJson) {
        $pyArgs += @("--body-json", $BodyJson)
    }
    $raw = & python @pyArgs 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ($raw | Out-String)
    }
    return ($raw | Out-String | ConvertFrom-Json)
}

Write-Host "`n=== Fleet Training Quorum ===" -ForegroundColor Cyan
Write-Host "CorrelationId: $CorrelationId`n"

# STEP 1 ? Manifest training markers
$productionSlugs = @()
if (Test-Path $RegistryJson) {
    $registry = Get-Content $RegistryJson -Raw | ConvertFrom-Json
    $productionSlugs = @($registry.agents | ForEach-Object { $_.folder })
} else {
    $productionSlugs = @((Get-ChildItem $ManifestRoot -Directory | Where-Object { $_.Name -ne "production_zips" }).Name)
}

$trained = 0
$missing = @()
foreach ($slug in $productionSlugs) {
    $daPath = Join-Path $ManifestRoot "$slug\declarative-agent-manifest.json"
    if (-not (Test-Path $daPath)) { $missing += "$slug (no DA manifest)"; continue }
    $raw = Get-Content $daPath -Raw
    if ($raw -match "Training completion requirements") { $trained++ }
    else { $missing += "$slug (no training block)" }
}

Write-Host "STEP 1 ? Manifest training corpus" -ForegroundColor Cyan
Write-Host "  Trained: $trained / $($productionSlugs.Count)" -ForegroundColor $(if ($trained -eq $productionSlugs.Count) { "Green" } else { "Yellow" })
if ($missing.Count -gt 0) {
    $missing | ForEach-Object { Write-Host "  [!!] $_" -ForegroundColor Red }
}

# STEP 2 ? GT codes
Write-Host "`nSTEP 2 ? GT training certificate IDs" -ForegroundColor Cyan
if (Test-Path $RegistryJson) {
    $withGt = @($registry.agents | Where-Object { $_.gtCode }).Count
    Write-Host "  Agents with GT-L0 codes: $withGt / $($registry.agentCount)" -ForegroundColor Gray
}

# STEP 3 ? API attestation
Write-Host "`nSTEP 3 ? Training attestation publish" -ForegroundColor Cyan
$publishAttestation = (-not $SkipDryRun) -or $ExecuteAttestation
if ($publishAttestation) {
    try {
        $body = @{
            correlationId = $CorrelationId
            trainedCount  = $trained
            totalAgents   = $productionSlugs.Count
            trainingState = if ($trained -eq $productionSlugs.Count) { "manifest-complete" } else { "partial" }
            gtCodesPresent = $withGt
        } | ConvertTo-Json -Compress
        $result = Invoke-FleetGovernanceApi -Action attest -BodyJson $body
        if ($result.statusCode -ge 200 -and $result.statusCode -lt 300) {
            $payload = $result.body | ConvertFrom-Json
            Write-Host "  [ok] Attestation published: $($payload.auditTopic)" -ForegroundColor Green
        } else {
            Write-Host "  [!!] Attestation failed ($($result.statusCode)): $($result.body.Substring(0, [Math]::Min(200, $result.body.Length)))" -ForegroundColor Red
        }
    } catch {
        Write-Host "  [warn] mTLS attestation unavailable: $($_.Exception.Message)" -ForegroundColor Yellow
        try {
            $fallbackBody = @{
                correlationId  = $CorrelationId
                trainedCount   = $trained
                totalAgents    = $productionSlugs.Count
                trainingState  = if ($trained -eq $productionSlugs.Count) { 'manifest-complete' } else { 'partial' }
                gtCodesPresent = $withGt
            } | ConvertTo-Json -Compress
            $headers = @{
                'X-Governance-Probe' = $GovernanceProbeKey
                'X-Correlation-Id'   = $CorrelationId
            }
            $payload = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/fleet/governance/training/attest" `
                -Headers $headers -Body $fallbackBody -ContentType 'application/json' -TimeoutSec 30 -SkipCertificateCheck
            Write-Host "  [ok] Attestation published (governance probe): $($payload.auditTopic)" -ForegroundColor Green
        } catch {
            Write-Host "  [!!] Attestation failed: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
} else {
    Write-Host "  [skip] Attestation skipped (-SkipDryRun)" -ForegroundColor DarkGray
}

# STEP 4 ? Quorum dry-run
Write-Host "`nSTEP 4 ? Routable quorum dry-run" -ForegroundColor Cyan
$runQuorumDryRun = (-not $SkipDryRun) -or $ExecuteDryRun
if ($runQuorumDryRun) {
    try {
        $result = Invoke-FleetGovernanceApi -Action dry-run
        if ($result.statusCode -ge 200 -and $result.statusCode -lt 300) {
            $dry = $result.body | ConvertFrom-Json
            Write-Host "  Routable: $($dry.fleet.routableAgents) / $($dry.fleet.totalAgents)" -ForegroundColor Gray
            Write-Host "  failClosed: $($dry.failClosed)" -ForegroundColor Gray
            Write-Host "  mTLS cert: $($result.cert)" -ForegroundColor DarkGray
        } else {
            Write-Host "  [!!] Dry-run failed ($($result.statusCode)): $($result.body.Substring(0, [Math]::Min(200, $result.body.Length)))" -ForegroundColor Red
        }
    } catch {
        Write-Host "  [warn] mTLS dry-run unavailable: $($_.Exception.Message)" -ForegroundColor Yellow
        try {
            $headers = @{
                'X-Governance-Probe' = $GovernanceProbeKey
                'X-Correlation-Id'   = $CorrelationId
            }
            $dry = Invoke-RestMethod -Method POST -Uri "$ApiBaseUrl/api/v1/fleet/governance/status-check/dry-run" `
                -Headers $headers -TimeoutSec 30 -SkipCertificateCheck
            $routable = @($dry.agentSummary | Where-Object { $_.routable }).Count
            Write-Host "  Routable: $routable / $($dry.agentSummary.Count)" -ForegroundColor Gray
            Write-Host "  failClosed: $($dry.failClosed)" -ForegroundColor Gray
        } catch {
            Write-Host "  [!!] Dry-run failed: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
} else {
    Write-Host "  [skip] Dry-run skipped (-SkipDryRun)" -ForegroundColor DarkGray
}

Write-Host ""
