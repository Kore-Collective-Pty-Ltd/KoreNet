#!/usr/bin/env pwsh
# Build all KoreNet portals in parallel ACR runs then roll them out
param([string]$Tag = "20260703-sp1")

$ErrorActionPreference = "Continue"
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:PATH"

$portals = @(
    "admin-portal",
    "aile-dashboard",
    "auth-dashboard",
    "banking-portal",
    "benjii-dashboard",
    "command-dashboard",
    "compliance-dashboard",
    "crm-portal",
    "customer-portal",
    "dex-dashboard",
    "exchange-dashboard",
    "gbcc-dashboard",
    "governance-dashboard",
    "irr-dashboard",
    "kip-dashboard",
    "ledger-dashboard",
    "lick-dashboard",
    "ncd-portal",
    "onboarding-portal",
    "one-dashboard",
    "overdraft-dashboard",
    "sentinel-dashboard",
    "settlements-dashboard",
    "superadmin-dashboard",
    "swift-dashboard",
    "treasury-dashboard",
    "vault-dashboard",
    "verification-portal"
)

Write-Host "=== Queueing $($portals.Count) portal builds (tag=$Tag) ===" -ForegroundColor Cyan

$runIds = @{}
foreach ($p in $portals) {
    $svcDir = "C:\Code\korenetnew\services\$p"
    if (-not (Test-Path "$svcDir/Dockerfile")) {
        Write-Host "SKIP $p (no Dockerfile)" -ForegroundColor Yellow
        continue
    }
    $runId = az acr build --registry korenetsacr `
        --image "${p}:${Tag}" `
        --file "$svcDir/Dockerfile" `
        $svcDir `
        --no-logs `
        --query runId -o tsv 2>&1 | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0 -and $runId -match '^df') {
        $runIds[$p] = $runId
        Write-Host "QUEUED $p  run=$runId"
    } else {
        Write-Host "ERR    $p  $runId" -ForegroundColor Red
    }
}

Write-Host "`n=== Waiting for builds (poll every 30s) ===" -ForegroundColor Cyan
$pending = [System.Collections.Generic.List[string]]($runIds.Keys)
$done = @{}
$failed = @{}

while ($pending.Count -gt 0) {
    Start-Sleep 30
    $toRemove = @()
    foreach ($p in $pending) {
        $rid = $runIds[$p]
        $status = az acr task show-run --registry korenetsacr --run-id $rid --query status -o tsv 2>&1 | Select-Object -Last 1
        if ($status -in @("Succeeded","Failed","Error","Canceled","TimedOut")) {
            if ($status -eq "Succeeded") { $done[$p] = $rid; Write-Host "OK  $p ($rid)" -ForegroundColor Green }
            else                         { $failed[$p] = "$rid $status"; Write-Host "ERR $p ($rid) $status" -ForegroundColor Red }
            $toRemove += $p
        } else {
            Write-Host "... $p ($rid) $status"
        }
    }
    $toRemove | ForEach-Object { $pending.Remove($_) | Out-Null }
}

Write-Host "`n=== Build results: OK=$($done.Count) ERR=$($failed.Count) ===" -ForegroundColor Cyan
if ($failed.Count -gt 0) { $failed.GetEnumerator() | ForEach-Object { Write-Host "FAILED $($_.Key): $($_.Value)" -ForegroundColor Red } }

# ── Rollout successful builds ─────────────────────────────────────────────────
Write-Host "`n=== Rolling out $($done.Count) portals ===" -ForegroundColor Cyan
$acrBase = "korenetsacr.azurecr.io"
foreach ($p in $done.Keys) {
    $img = "$acrBase/${p}:${Tag}"
    kubectl set image deployment/$p $p=$img -n default 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "ROLLED $p -> $img" }
    else { Write-Host "SKIP   $p (deploy may not exist)" -ForegroundColor Yellow }
}

# Wait for rollouts
Write-Host "`n=== Waiting for rollouts ===" -ForegroundColor Cyan
foreach ($p in $done.Keys) {
    $result = kubectl rollout status deployment/$p -n default --timeout=3m 2>&1 | Select-Object -Last 1
    Write-Host "$p : $result"
}

Write-Host "`n=== DONE ===" -ForegroundColor Green
