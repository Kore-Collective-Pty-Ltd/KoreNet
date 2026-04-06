#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Retag ACR images: copy 77.7.7 → 77.7.11 (and 77.7.7 → 77.7.8 for 3 repos)
    Registry: korenetsacr.azurecr.io
    Subscription: 5ebb02ce-71f3-409b-91d3-e33bd7352b03
#>

param(
    [switch]$WhatIf
)

$ErrorActionPreference = "Continue"
$ACR = "korenetsacr"
$REGISTRY = "korenetsacr.azurecr.io"
$SUBSCRIPTION = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"

# Set subscription
az account set --subscription $SUBSCRIPTION

$success = 0
$failed  = 0
$skipped = 0
$log     = @()

function Retag-Image {
    param(
        [string]$Repo,
        [string]$SourceTag,
        [string]$TargetTag
    )
    $src  = "${REGISTRY}/${Repo}:${SourceTag}"
    $dest = "${Repo}:${TargetTag}"
    if ($WhatIf) {
        Write-Host "[WHATIF] az acr import --name $ACR --source $src --image $dest --force"
        return "WHATIF"
    }
    Write-Host "Retagging $src → $dest ..."
    $out = az acr import --name $ACR --source $src --image $dest --force 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  [OK]"
        return "OK"
    } else {
        Write-Host "  [FAIL] $out" -ForegroundColor Red
        return "FAIL:$out"
    }
}

# ── 77.7.7 → 77.7.11 (61 repos) ─────────────────────────────────────────────
$repos_77_7_11 = @(
    "api",
    "apikoremesh",
    "blockchainmonitor",
    "bonds",
    "cardtokenvault",
    "celestial-quantum-orchestrator",
    "certifications",
    "escrow",
    "frontliners",
    "fx",
    "gbcc-transactionflow",
    "globalpassport",
    "hummingbird",
    "itt-dashboard",
    "kcsa",
    "keymanagement",
    "kore-reconcile",
    "koreai-integration",
    "korechain-api",
    "korechain-listener",
    "koredex",
    "koredoctor",
    "koreexchange",
    "koremesh",
    "korenet/compliance-dashboard",
    "korenet/controlcenter-frontend",
    "korenet/dex-dashboard",
    "korenet/emirates-islamic-bank-module",
    "korenet/gbcc",
    "korenet/ledger-dashboard",
    "korenet/settlements-dashboard",
    "korenet/topology",
    "korenet/transaction-gate",
    "koreoracle",
    "korepulse",
    "korerouter",
    "koresettlement",
    "koretunnel",
    "korevalues",
    "korevaultdao",
    "lick",
    "lickcli",
    "nvidiaaifoundry-integration",
    "onboarding-portal",
    "one-korenet",
    "onofframp",
    "payblockx",
    "paymentreconciliation",
    "payments",
    "quantum-handshake",
    "rails-provisioning",
    "revolut",
    "sahara",
    "satellite-feed",
    "sniffsniff",
    "sovereignbridge",
    "stablecoin",
    "tenant-identity",
    "tokenization",
    "ucc",
    "ull"
)

Write-Host ""
Write-Host "=== Phase 1: Retag 77.7.7 → 77.7.11 ($($repos_77_7_11.Count) repos) ===" -ForegroundColor Cyan

foreach ($repo in $repos_77_7_11) {
    $result = Retag-Image -Repo $repo -SourceTag "77.7.7" -TargetTag "77.7.11"
    $log += [PSCustomObject]@{ Repo=$repo; Source="77.7.7"; Target="77.7.11"; Result=$result }
    if ($result -eq "OK" -or $result -eq "WHATIF") { $success++ } else { $failed++ }
}

# ── 77.7.7 → 77.7.8 (3 repos) ───────────────────────────────────────────────
$repos_77_7_8 = @(
    "ledger-monitor",
    "lick-autofix",
    "stripe-webhook-injector"
)

Write-Host ""
Write-Host "=== Phase 2: Retag 77.7.7 → 77.7.8 ($($repos_77_7_8.Count) repos) ===" -ForegroundColor Cyan

foreach ($repo in $repos_77_7_8) {
    $result = Retag-Image -Repo $repo -SourceTag "77.7.7" -TargetTag "77.7.8"
    $log += [PSCustomObject]@{ Repo=$repo; Source="77.7.7"; Target="77.7.8"; Result=$result }
    if ($result -eq "OK" -or $result -eq "WHATIF") { $success++ } else { $failed++ }
}

# ── Special cases (manual action required) ───────────────────────────────────
Write-Host ""
Write-Host "=== Phase 3: Special cases (SKIPPED — require manual action) ===" -ForegroundColor Yellow
$specials = @(
    [PSCustomObject]@{ Repo="atomic-settlement"; Notes="No source tag in ACR — needs CI/CD build or external import" },
    [PSCustomObject]@{ Repo="razorpay";          Notes="No source tag in ACR — needs CI/CD build or external import" },
    [PSCustomObject]@{ Repo="prometheus";        Notes="Repo exists but zero tags — import from prom/prometheus upstream" }
)
foreach ($s in $specials) {
    Write-Host "  [SKIP] $($s.Repo): $($s.Notes)" -ForegroundColor Yellow
    $log += [PSCustomObject]@{ Repo=$s.Repo; Source="N/A"; Target="N/A"; Result="SKIPPED:$($s.Notes)" }
    $skipped++
}

# ── Summary ──────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "=== Summary ===" -ForegroundColor Cyan
Write-Host "  Success : $success"
Write-Host "  Failed  : $failed" -ForegroundColor $(if ($failed -gt 0) { "Red" } else { "Green" })
Write-Host "  Skipped : $skipped (manual action needed)" -ForegroundColor Yellow

# Write log
$logPath = "retag-results-$(Get-Date -Format 'yyyyMMdd_HHmmss').json"
$log | ConvertTo-Json -Depth 3 | Out-File -FilePath $logPath -Encoding utf8
Write-Host ""
Write-Host "Full log written to: $logPath"

if ($failed -gt 0) {
    Write-Host ""
    Write-Host "Failed repos:" -ForegroundColor Red
    $log | Where-Object { $_.Result -like "FAIL*" } | ForEach-Object {
        Write-Host "  $($_.Repo): $($_.Result)" -ForegroundColor Red
    }
}
