#!/usr/bin/env pwsh
# redeploy-all-clusters.ps1
# Deletes and redeploys korenet-umbrella across all 10 production clusters + cleans legacy clusters
# Run from: C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella

$ErrorActionPreference = "Continue"
$chartDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"

# ── 10 production clusters ─────────────────────────────────────────────────────
$clusters = @(
    [pscustomobject]@{ ctx = "akskoreneet-australiaeast";    region = "australiaeast"    },
    [pscustomobject]@{ ctx = "akskorenetasia";               region = "southeastasia"    },
    [pscustomobject]@{ ctx = "akskorenetcentral";            region = "centralus"        },
    [pscustomobject]@{ ctx = "akskorenet-uksouth";           region = "uksouth"          },
    [pscustomobject]@{ ctx = "akskoreneet-northeu";          region = "northeurope"      },
    [pscustomobject]@{ ctx = "akskoreneet-brazilsouth";      region = "brazilsouth"      },
    [pscustomobject]@{ ctx = "akskoreneet-japaneast";        region = "japaneast"        },
    [pscustomobject]@{ ctx = "akskoreneet-canadacentral";    region = "canadacentral"    },
    [pscustomobject]@{ ctx = "akskoreneet-southafricanorth"; region = "southafricanorth" },
    [pscustomobject]@{ ctx = "akskorenet-uaenorth";          region = "uaenorth"         }
)

# ── Legacy clusters to clean (old korenet/korenet releases at v7.7.7) ──────────
$legacyClusters = @(
    [pscustomobject]@{ ctx = "akskoreneet-eastus";     releaseName = "korenet"; ns = "korenet" },
    [pscustomobject]@{ ctx = "akskoreneet-westus";     releaseName = "korenet"; ns = "korenet" },
    [pscustomobject]@{ ctx = "akskoreneet-westeurope"; releaseName = "korenet"; ns = "korenet" }
)

function Write-Section { param($msg) Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Write-OK      { param($msg) Write-Host "  [OK] $msg"   -ForegroundColor Green }
function Write-Warn    { param($msg) Write-Host "  [--] $msg"   -ForegroundColor Yellow }
function Write-Fail    { param($msg) Write-Host "  [!!] $msg"   -ForegroundColor Red }

# ── STEP 1: Delete legacy korenet releases ─────────────────────────────────────
Write-Section "STEP 1: Removing legacy korenet releases (v7.7.7)"
foreach ($lc in $legacyClusters) {
    $result = helm delete $lc.releaseName -n $lc.ns --kube-context $lc.ctx 2>&1
    if ($result -match "uninstalled|not found") {
        Write-OK "$($lc.ctx): $($lc.releaseName) gone"
    } else {
        Write-Warn "$($lc.ctx): $result"
    }
}
# Also delete failed umbrella-controlplane on eastus
$r = helm delete umbrella-controlplane -n korenet-umbrella --kube-context akskoreneet-eastus 2>&1
if ($r -match "uninstalled|not found") { Write-OK "eastus: umbrella-controlplane gone" }
else { Write-Warn "eastus umbrella-controlplane: $r" }

# ── STEP 2: Delete existing korenet-umbrella from all 10 production clusters ───
Write-Section "STEP 2: Removing korenet-umbrella from 10 production clusters"
foreach ($c in $clusters) {
    $result = helm delete korenet-umbrella -n korenet-umbrella --kube-context $c.ctx 2>&1
    if ($result -match "uninstalled") {
        Write-OK "$($c.region): korenet-umbrella deleted"
    } elseif ($result -match "not found") {
        Write-Warn "$($c.region): korenet-umbrella was not present"
    } else {
        Write-Fail "$($c.region): $result"
    }
}

# ── STEP 3: Fresh deploy to all 10 production clusters ────────────────────────
Write-Section "STEP 3: Deploying korenet-umbrella v77.7.11 to all 10 clusters"
Set-Location $chartDir

foreach ($c in $clusters) {
    $regionValues = Join-Path $chartDir "values-$($c.region).yaml"
    if (-not (Test-Path $regionValues)) {
        Write-Warn "$($c.region): no values-$($c.region).yaml found, skipping"
        continue
    }

    Write-Host "  Deploying $($c.region) ..." -ForegroundColor Yellow
    $result = helm upgrade --install korenet-umbrella . `
        --namespace korenet-umbrella `
        --create-namespace `
        --kube-context $c.ctx `
        -f values-prod.yaml `
        -f $regionValues `
        --set "korevault-module.migration.enabled=false" `
        --wait=false `
        --timeout 25m 2>&1

    if ($LASTEXITCODE -eq 0) {
        Write-OK "$($c.region): deployed OK"
    } else {
        Write-Fail "$($c.region): $result"
    }
}

# ── STEP 4: Status summary ─────────────────────────────────────────────────────
Write-Section "STEP 4: Release status across all 10 clusters"
foreach ($c in $clusters) {
    $status = helm list -n korenet-umbrella --kube-context $c.ctx --output table 2>&1 |
              Where-Object { $_ -match "korenet-umbrella" } |
              ForEach-Object { ($_ -split "\s{2,}")[3..5] -join " | " }
    if ($status) {
        Write-OK "$($c.region): $status"
    } else {
        Write-Warn "$($c.region): no release found"
    }
}

Write-Host "`nDONE" -ForegroundColor Green
