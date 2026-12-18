#!/usr/bin/env pwsh
# redeploy-all-clusters.ps1
# Deletes and redeploys korenet-umbrella across all 10 production clusters + cleans legacy clusters
# Run from: C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella

$ErrorActionPreference = "Continue"
$chartDir = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"

# ── 10 production clusters ─────────────────────────────────────────────────────
$clusters = @(
    [pscustomobject]@{ ctx = "akskoreneet-australiaeast"; region = "australiaeast" },
    [pscustomobject]@{ ctx = "akskoreneet-brazilsouth";   region = "brazilsouth"   },
    [pscustomobject]@{ ctx = "akskoreneet-japaneast";     region = "japaneast"     },
    [pscustomobject]@{ ctx = "akskoreneet-canadacentral"; region = "canadacentral" },
    [pscustomobject]@{ ctx = "akskoreneet-westus";        region = "westus"        },
    [pscustomobject]@{ ctx = "akskoreneet-northeurope";   region = "northeurope"   },
    [pscustomobject]@{ ctx = "akskoreneet-uksouth";       region = "uksouth"       },
    [pscustomobject]@{ ctx = "akskoreneet-centralus";     region = "centralus"     },
    [pscustomobject]@{ ctx = "akskoreneet-eastasia";      region = "eastasia"      },
    [pscustomobject]@{ ctx = "akskoreneet-eastus2";       region = "eastus2"       }
)

# ── Legacy clusters to clean (old korenet/korenet releases at v7.7.7) ──────────
$legacyClusters = @(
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
# NOTE: Uses helm template | kubectl apply --server-side to bypass Helm's 1MB
# Secret storage limit (umbrella chart with 272 sub-charts renders ~3.6MB).
Write-Section "STEP 3: Deploying korenet-umbrella v77.7.11 to all 10 clusters"
Set-Location $chartDir

foreach ($c in $clusters) {
    $regionValues = Join-Path $chartDir "values-$($c.region).yaml"
    if (-not (Test-Path $regionValues)) {
        Write-Warn "$($c.region): no values-$($c.region).yaml found, skipping"
        continue
    }

    Write-Host "  Deploying $($c.region) ..." -ForegroundColor Yellow

    # Step 3a: Render manifests
    $rendered = helm template korenet-umbrella $chartDir `
        --namespace korenet-umbrella `
        --kube-context $c.ctx `
        -f "$chartDir\values-prod.yaml" `
        -f $regionValues `
        --set "korevault-module.migration.enabled=false"

    if ($LASTEXITCODE -ne 0) {
        Write-Fail "$($c.region): helm template failed"
        continue
    }

    # Step 3b: Ensure namespace exists
    kubectl create namespace korenet-umbrella --context $c.ctx 2>$null

    # Step 3c: Apply with server-side apply (no 1MB Secret limit)
    $rendered | kubectl apply -f - `
        --namespace korenet-umbrella `
        --context $c.ctx `
        --server-side `
        --field-manager korenet-umbrella `
        --force-conflicts 2>&1 | Out-Null

    if ($LASTEXITCODE -eq 0) {
        Write-OK "$($c.region): applied OK"
    } else {
        Write-Fail "$($c.region): kubectl apply failed (exit $LASTEXITCODE)"
    }
}

# ── STEP 4: Status summary ─────────────────────────────────────────────────────
Write-Section "STEP 4: Deployment status across all 10 clusters"
foreach ($c in $clusters) {
    $total    = (kubectl get deployments -n korenet-umbrella --context $c.ctx --no-headers 2>$null | Measure-Object).Count
    $ready    = (kubectl get deployments -n korenet-umbrella --context $c.ctx --no-headers 2>$null |
                 Where-Object { $_ -match '(\d+)/\1' }).Count
    if ($total -gt 0) {
        Write-OK "$($c.region): $ready/$total deployments ready"
    } else {
        Write-Warn "$($c.region): no deployments found"
    }
}

Write-Host "`nDONE" -ForegroundColor Green
