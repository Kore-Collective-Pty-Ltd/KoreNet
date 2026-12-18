#!/usr/bin/env pwsh
# Build all KoreNet portals with oauthfix tag then roll them out
param([string]$Tag = "20260704-oauthfix")

$ErrorActionPreference = "Continue"
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:PATH"

$portals = @(
    "admin-portal","aile-dashboard","auth-dashboard","banking-portal",
    "benjii-dashboard","command-dashboard","compliance-dashboard","crm-portal",
    "customer-portal","dex-dashboard","exchange-dashboard","gbcc-dashboard",
    "governance-dashboard","irr-dashboard","kip-dashboard","ledger-dashboard",
    "lick-dashboard","ncd-portal","onboarding-portal","one-dashboard",
    "overdraft-dashboard","sentinel-dashboard","settlements-dashboard",
    "superadmin-dashboard","swift-dashboard","treasury-dashboard",
    "vault-dashboard","verification-portal"
)

Write-Host "=== Queueing $($portals.Count) builds (tag=$Tag) ===" -ForegroundColor Cyan
$runIds = @{}
foreach ($p in $portals) {
    $svcDir = "C:\Code\korenetnew\services\$p"
    if (-not (Test-Path "$svcDir/Dockerfile")) { Write-Host "SKIP $p"; continue }
    # Use repo root as context for portals that need shared/ (crm-portal, ncd-portal)
    $needsRoot = Select-String -Path "$svcDir/Dockerfile" -Pattern "COPY services/" -Quiet 2>$null
    $ctx = if ($needsRoot) { "C:\Code\korenetnew" } else { $svcDir }
    $runId = az acr build --registry korenetsacr --image "${p}:${Tag}" `
        --file "$svcDir/Dockerfile" $ctx --no-logs `
        --query runId -o tsv 2>&1 | Select-Object -Last 1
    if ($LASTEXITCODE -eq 0 -and $runId -match '^df') {
        $runIds[$p] = $runId; Write-Host "QUEUED $p  run=$runId"
    } else {
        Write-Host "ERR    $p  $runId" -ForegroundColor Red
    }
}

Write-Host "`n=== Waiting for builds ===" -ForegroundColor Cyan
$pending = [System.Collections.Generic.List[string]]($runIds.Keys)
$done = @{}; $failed = @{}

while ($pending.Count -gt 0) {
    Start-Sleep 30
    $toRemove = @()
    foreach ($p in $pending) {
        $rid = $runIds[$p]
        $status = az acr task show-run --registry korenetsacr --run-id $rid --query status -o tsv 2>&1 | Select-Object -Last 1
        if ($status -in @("Succeeded","Failed","Error","Canceled","TimedOut")) {
            if ($status -eq "Succeeded") { $done[$p] = $rid; Write-Host "OK  $p ($rid)" -ForegroundColor Green }
            else { $failed[$p] = "$rid $status"; Write-Host "ERR $p ($rid) $status" -ForegroundColor Red }
            $toRemove += $p
        }
    }
    $toRemove | ForEach-Object { $pending.Remove($_) | Out-Null }
    if ($pending.Count -gt 0) { Write-Host "  ... waiting on $($pending.Count) builds" }
}

Write-Host "`n=== Rollout: $($done.Count) ok / $($failed.Count) failed ===" -ForegroundColor Cyan
$ACR = "korenetsacr.azurecr.io"
foreach ($p in $done.Keys) {
    $img = "$ACR/${p}:${Tag}"
    $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $p + '","image":"' + $img + '"}]}}}}'
    $r = kubectl patch deployment $p -n default -p $patch 2>&1 | Select-Object -Last 1
    Write-Host "  $r [$p]"
}

Write-Host "`n=== Health ===" -ForegroundColor Cyan
$b = kubectl get deploy -n default -o json | ConvertFrom-Json | ForEach-Object { $_.items } | Where-Object { [int]$_.spec.replicas -gt 0 -and [int]$_.status.readyReplicas -lt [int]$_.spec.replicas }
if ($b) { $b | ForEach-Object { "DOWN $($_.metadata.name) $($_.status.readyReplicas)/$($_.spec.replicas)" } }
else { "ALL HEALTHY" }
