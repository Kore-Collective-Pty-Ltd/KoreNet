<#
.SYNOPSIS
  Topology-aware multi-cluster Helm deployment for KoreNet.
  ACR  : korenetsaacr.azurecr.io  (note: double-a)
  Tag  : 7.7.7 everywhere
  Chart: deploy/helm/korenet-multi

.PARAMETER DryRun
  Print the helm command without executing it.
.PARAMETER Filter
  Optional regex to restrict which contexts are deployed.
  Example: -Filter "uksouth" deploys only to uksouth clusters.

.EXAMPLE
  # Dry-run all clusters
  .\helm-deploy-multi-cluster.ps1 -DryRun

  # Deploy only to Tier 2 + dry-run everything else
  .\helm-deploy-multi-cluster.ps1 -Filter "SouithAfricaNorth"

  # Full production dispatch (ALL 41 clusters)
  .\helm-deploy-multi-cluster.ps1
#>
param(
    [string]$ChartPath  = "$PSScriptRoot/../helm/korenet-multi",
    [string]$Release    = "korenet-umbrella",
    [string]$Namespace  = "korenet",
    [string]$ValuesDir  = "$PSScriptRoot/../helm/korenet-multi",
    [string]$Filter     = "",
    [switch]$DryRun
)

Set-Location $PSScriptRoot\..\..

$V   = $ValuesDir
$Base   = "$V/values.yaml"
$Prod   = "$V/values.production.yaml"
$Univ   = "$V/values.universal.yaml"
$Tier1  = "$V/values.tier1.yaml"
$Tier2  = "$V/values.tier2.yaml"

# ── Dependency build (validates local file:// refs) ─────────────────────────
Write-Host "Building chart dependencies..."
helm dependency build "$ChartPath" --quiet
if ($LASTEXITCODE -ne 0) { Write-Warning "helm dep build had warnings (may be OK for local charts)" }

# ── Collect contexts ─────────────────────────────────────────────────────────
$allContexts = (kubectl config get-contexts -o name 2>$null) |
    Where-Object { $_ -match "akskoreneet" -and $_ -notmatch "-admin" }

if ($Filter) { $allContexts = $allContexts | Where-Object { $_ -match $Filter } }

if (-not $allContexts) {
    Write-Warning "No matching kubeconfig contexts found."
    exit 1
}

Write-Host "Dispatching to $($allContexts.Count) cluster(s)..."

$ok = 0; $fail = 0; $failList = @()

foreach ($ctx in $allContexts) {
    Write-Host ""
    Write-Host "▶  $ctx"

    # ── Topology classification ───────────────────────────────────────────────
    $valArgs  = @("-f `"$Base`"", "-f `"$Prod`"", "-f `"$Univ`"")
    $setArgs  = @("--set global.cluster.name=$ctx")

    if ($ctx -ceq "akskoreneet") {
        # Tier 1 — eastus main cluster
        $valArgs += "-f `"$Tier1`""
        $setArgs += "--set global.cluster.role=primary"
        Write-Host "   tier1  (main / eastus)"
    }
    elseif ($ctx -match "SouithAfricaNorth") {
        # Tier 2 — South Africa North blockchain cluster
        # NOTE: cluster name typo "SouithAfricaNorth" is INTENTIONAL, do not fix
        $valArgs += "-f `"$Tier2`""
        $setArgs += "--set global.cluster.role=primary-africa"
        Write-Host "   tier2  (blockchain / southafricanorth)"
    }
    elseif ($ctx -match "uksouth") {
        $setArgs += "--set korenet-correspondent.enabled=true"
        $setArgs += "--set global.cluster.role=regional"
        Write-Host "   regional  uksouth (correspondent)"
    }
    elseif ($ctx -match "westeurope") {
        $setArgs += "--set korenet-settlement.enabled=true"
        $setArgs += "--set global.cluster.role=regional"
        Write-Host "   regional  westeurope (settlement)"
    }
    elseif ($ctx -match "australiaeast") {
        $setArgs += "--set korenet-sentinel.enabled=true"
        $setArgs += "--set global.cluster.role=regional"
        Write-Host "   regional  australiaeast (sentinel)"
    }
    elseif ($ctx -match "southeastasia") {
        $setArgs += "--set korenet-essl.enabled=true"
        $setArgs += "--set global.cluster.role=regional"
        Write-Host "   regional  southeastasia (essl)"
    }
    else {
        $setArgs += "--set global.cluster.role=worker"
        Write-Host "   worker  (universal validators + bridges only)"
    }

    # ── Build helm command ────────────────────────────────────────────────────
    $vStr = $valArgs -join " "
    $sStr = $setArgs -join " "
    $cmd = "helm upgrade --install `"$Release`" `"$ChartPath`" " +
           "--namespace `"$Namespace`" --create-namespace " +
           "$vStr $sStr " +
           "--wait=false --kube-context `"$ctx`""

    if ($DryRun) {
        Write-Host "   [DRY-RUN] $cmd"
        $ok++
        continue
    }

    Invoke-Expression $cmd
    if ($LASTEXITCODE -eq 0) {
        Write-Host "   ✓ OK"
        $ok++
    } else {
        Write-Warning "   ✗ FAILED (exit $LASTEXITCODE)"
        $fail++
        $failList += $ctx
    }
}

Write-Host ""
Write-Host "══════════════════════════════════════════════"
Write-Host "DONE — $ok succeeded / $fail failed"
if ($failList.Count -gt 0) {
    Write-Host "Failed clusters:"
    $failList | ForEach-Object { Write-Host "  - $_" }
}
