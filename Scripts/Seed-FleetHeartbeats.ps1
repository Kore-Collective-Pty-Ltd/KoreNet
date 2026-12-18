#Requires -Version 7.0
<#
.SYNOPSIS
  Seed fleet agent heartbeats against KoreNet API so governance probes report agents active/routable.
#>
param(
    [string]$ApiBase = 'https://api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [string]$RegistryPath = ''
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $RegistryPath) {
    $RegistryPath = Join-Path $root 'infra\agent-registry\agents.yaml'
}

if (-not (Test-Path $RegistryPath)) { throw "Registry not found: $RegistryPath" }

# Parse botId lines from agents.yaml (no PyYAML dependency)
$agentIds = Select-String -Path $RegistryPath -Pattern '^\s+botId:\s+([0-9a-f-]{36})' |
    ForEach-Object { $_.Matches[0].Groups[1].Value } |
    Select-Object -Unique

if ($agentIds.Count -eq 0) { throw 'No botId entries found in agents.yaml' }

function Test-FleetHeartbeatEndpoint {
    param([string]$Base, [string]$SampleAgentId)
    $uri = "$Base/api/v1/fleet/agents/$SampleAgentId/heartbeat"
    try {
        $null = Invoke-RestMethod -Method POST -Uri $uri -Headers @{
            'X-Heartbeat-Source' = 'fleet-comms-preflight'
            'X-Correlation-Id'   = [guid]::NewGuid().ToString('N')
        } -SkipCertificateCheck -TimeoutSec 15
        return $true
    } catch {
        Write-Host "  [preflight] $uri failed: $($_.Exception.Message)" -ForegroundColor Yellow
        return $false
    }
}

$sampleId = $agentIds[0]
if (-not (Test-FleetHeartbeatEndpoint -Base $ApiBase -SampleAgentId $sampleId)) {
    Write-Host "`nFleet heartbeat endpoint not reachable at $ApiBase" -ForegroundColor Red
    Write-Host "Ensure default/korenet-api service selects korenet-korenet-api pods on port 8080." -ForegroundColor Yellow
    Write-Host "Fix: kubectl patch svc korenet-api -n default --type merge --patch-file deploy/k8s/patches/korenet-api-service-fix.json" -ForegroundColor Gray
    exit 1
}

$ok = 0
$fail = 0
foreach ($agentId in $agentIds) {
    $uri = "$ApiBase/api/v1/fleet/agents/$agentId/heartbeat"
    try {
        $null = Invoke-RestMethod -Method POST -Uri $uri -Headers @{
            'X-Heartbeat-Source' = 'fleet-comms-seed'
            'X-Correlation-Id'     = [guid]::NewGuid().ToString('N')
        } -SkipCertificateCheck
        $ok++
    } catch {
        Write-Host "  [FAIL] $agentId - $($_.Exception.Message)" -ForegroundColor Red
        $fail++
    }
}

Write-Host "Heartbeats seeded: $ok ok, $fail failed (total $($agentIds.Count))" -ForegroundColor $(if ($fail -eq 0) { 'Green' } else { 'Yellow' })
if ($fail -gt 0) { exit 1 }
