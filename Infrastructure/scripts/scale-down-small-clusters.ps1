#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Scales non-essential deployments to 0 on outlying small clusters.
  Uses a WHITELIST approach: only essential services remain at scale >= 1.
  Everything else is scaled to 0 replicas to free node resources.
#>

$NS = "korenet-umbrella"
# --- scale-control gate (owner directive) ---------------------------------
# Scale-down/suspend paths must cite an authenticated human instruction
# artifact: config/scale-control/instructions/<KORENET_SCALE_INSTRUCTION_ID>.json.
if (-not $env:KORENET_SCALE_INSTRUCTION_ID) {
    throw "KORENET_SCALE_INSTRUCTION_ID is required � scale-down needs an authenticated human instruction"
}
$gate = Join-Path $PSScriptRoot "..\..\Scripts\scale_instruction_gate.py"
python $gate $env:KORENET_SCALE_INSTRUCTION_ID | Out-Null
if ($LASTEXITCODE -ne 0) { throw "scale-control instruction rejected or expired" }
# --------------------------------------------------------------------------


# -----------------------------------------------------------------------
# ESSENTIAL WHITELIST — keep these running on small clusters
# Match against the deployment name WITHOUT the "korenet-umbrella-" prefix
# -----------------------------------------------------------------------
$ESSENTIAL = @(
  "accounts-orchestrator",
  "auth",
  "banking",
  "settlement",
  "korenet-api-client",
  "keymanagement",
  "korerouter",
  "koreguard",
  "threat-defense",
  "security",
  "security-enforcement",
  "watchdog",
  "reliability-service",
  "validation-gate",
  "monitoring",
  "sentinel-worker",
  "sentinel-inbound-worker",
  "sentinel-persona",
  "sentinel-ledger-finality",
  "sentinel-forceclear-engine",
  "sentinel-forceclear-service",
  "korevault-ledger",
  "payments",
  "payment-diagnostics",
  "paymentreconciliation",
  "koreid",
  "topology",
  "koredoctor",
  "korechain-listener",
  "korechain-api",
  "iso20022",
  "risk-engine",
  "transaction-gate",
  "validation"
)

# -----------------------------------------------------------------------
# TARGET CLUSTERS — small/outlying clusters with helm release deployed
# -----------------------------------------------------------------------
$CLUSTERS = @(
  "akskoreneet-australiaeast",
  "akskoreneet-brazilsouth",
  "akskoreneet-canadacentral",
  "akskoreneet-northeu",
  "akskoreneet-japaneast"
)

function Is-Essential {
  param([string]$deploymentName)
  # Strip the "korenet-umbrella-" prefix for matching
  $short = $deploymentName -replace '^korenet-umbrella-', ''
  foreach ($e in $ESSENTIAL) {
    if ($short -eq $e) { return $true }
  }
  return $false
}

foreach ($ctx in $CLUSTERS) {
  Write-Host "`n============================================================" -ForegroundColor Cyan
  Write-Host "  Cluster: $ctx" -ForegroundColor Cyan
  Write-Host "============================================================" -ForegroundColor Cyan

  # Get all deployments
  $deployments = kubectl get deployments -n $NS --context $ctx `
    --no-headers -o custom-columns="NAME:.metadata.name" 2>&1

  if ($deployments -match "No resources found|error|Unable") {
    Write-Host "  [SKIP] Could not get deployments: $deployments" -ForegroundColor Red
    continue
  }

  $scaleDown = @()
  $keepList  = @()

  foreach ($dep in $deployments) {
    $dep = $dep.Trim()
    if ([string]::IsNullOrWhiteSpace($dep)) { continue }
    if (Is-Essential $dep) {
      $keepList += $dep
    } else {
      $scaleDown += $dep
    }
  }

  Write-Host "  KEEPING ($($keepList.Count)):  $($keepList -join ', ')" -ForegroundColor Green
  Write-Host "  SCALING TO 0 ($($scaleDown.Count) deployments)..." -ForegroundColor Yellow

  $batchSize = 20
  for ($i = 0; $i -lt $scaleDown.Count; $i += $batchSize) {
    $batch = $scaleDown[$i..([Math]::Min($i + $batchSize - 1, $scaleDown.Count - 1))]
    $batchStr = $batch -join ' '
    $result = kubectl scale deployment $batchStr -n $NS --context $ctx --replicas=0 2>&1
    Write-Host "    Batch $([math]::Floor($i/$batchSize)+1): $($result -join ' | ')"
  }

  # Delete all CronJobs (scheduled jobs are non-essential on small clusters)
  Write-Host "  Deleting all CronJobs..." -ForegroundColor Yellow
  $cronResult = kubectl delete cronjobs --all -n $NS --context $ctx 2>&1
  Write-Host "    $cronResult"

  Write-Host "  Done with $ctx" -ForegroundColor Green
}

Write-Host "`n=== Cleanup complete. Verifying running pods per cluster... ===" -ForegroundColor Cyan
foreach ($ctx in $CLUSTERS) {
  Write-Host "`n--- $ctx ---" -ForegroundColor White
  $running = kubectl get pods -n $NS --context $ctx --field-selector=status.phase=Running --no-headers 2>&1 | Measure-Object -Line
  $pending = kubectl get pods -n $NS --context $ctx --field-selector=status.phase=Pending --no-headers 2>&1 | Measure-Object -Line
  Write-Host "  Running: $($running.Lines)   Pending: $($pending.Lines)"
}
