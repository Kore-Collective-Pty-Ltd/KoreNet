# Deploy KoreNet umbrella to USA / Canada / UAE / SA (akskoreneet) regional AKS clusters (edge profile)
# After SA cluster deploy, apply per-bank edge gateways:
#   kubectl apply -f k8s-deploy/local-edge-nodes-southafrica-banks.yaml -n korenet --context akskoreneet
# Usage:
#   .\Infrastructure\helm\deploy-regional-edge-clusters.ps1 -DryRun
#   .\Infrastructure\helm\deploy-regional-edge-clusters.ps1

[CmdletBinding()]
param(
    [switch]$DryRun,
    [string]$Subscription = "Microsoft Azure Sponsorship"
)

$ErrorActionPreference = "Stop"
$HelmBase = Join-Path (Resolve-Path "$PSScriptRoot\..\..").Path "Infrastructure\helm"
$ChartPath = Join-Path $HelmBase "KoreNet-umbrella"
$GlobalVals = Join-Path $ChartPath "values.yaml"
$Release = "korenet-umbrella"
$Namespace = "korenet"
$Version = "7.7.7"

$targets = @(
    @{
        ClusterName = "akskoreneet"
        KubeContext = "akskoreneet"
        AzureRegion = "eastus"
        ResourceGroup = "korenet-rg"
        EdgeId = "edge-usa-eastus"
        ValuesFiles = @(
            "KoreNet-umbrella\values.yaml",
            "KoreNet-umbrella\values-eastus.yaml",
            "prod-values-akskoreneet.yaml"
        )
    },
    @{
        ClusterName = "akskoreneet-canadacentral"
        KubeContext = "akskoreneet-canadacentral"
        AzureRegion = "canadacentral"
        ResourceGroup = "korenet-americas-rg"
        EdgeId = "edge-canada-canadacentral"
        ValuesFiles = @(
            "KoreNet-umbrella\values.yaml",
            "KoreNet-umbrella\values-canadacentral.yaml",
            "prod-values-akskoreneet.yaml"
        )
    },
    @{
        ClusterName = "akskoreneet-uaenorth"
        KubeContext = "akskoreneet-uaenorth"
        AzureRegion = "uaenorth"
        ResourceGroup = "korenet-mena-rg"
        EdgeId = "edge-uae-uaenorth"
        ValuesFiles = @(
            "KoreNet-umbrella\values.yaml",
            "KoreNet-umbrella\values-uaenorth.yaml",
            "prod-values-akskoreneet.yaml"
        )
    },
    @{
        ClusterName = "akskoreneet"
        KubeContext = "akskoreneet"
        AzureRegion = "southafricanorth"
        ResourceGroup = "korenetprod"
        EdgeId = "edge-standardbank-southafricanorth"
        ValuesFiles = @(
            "KoreNet-umbrella\values.yaml",
            "KoreNet-umbrella\values-southafricanorth.yaml",
            "prod-values-akskoreneet.yaml",
            "prod-values-southafricanorth.yaml"
        )
        SaBankEdgesManifest = "k8s-deploy\local-edge-nodes-southafrica-banks.yaml"
    }
)

function Invoke-RegionalDeploy {
    param($Target, [switch]$IsDryRun)

    $tag = "[$($Target.ClusterName)]"
    Write-Host "`n[>] $tag Deploying regional edge cluster $($Target.EdgeId)..." -ForegroundColor Cyan

    if (-not $IsDryRun) {
        az aks get-credentials `
            --resource-group $Target.ResourceGroup `
            --name $Target.ClusterName `
            --overwrite-existing `
            --subscription $Subscription | Out-Null
    }

    $helmArgs = @(
        "upgrade", "--install", $Release, $ChartPath,
        "--namespace", $Namespace,
        "--create-namespace",
        "--timeout", "20m",
        "--kube-context", $Target.KubeContext,
        "--set", "global.fleetVersion=$Version",
        "--set", "global.clusterName=$($Target.ClusterName)",
        "--set", "global.azureRegion=$($Target.AzureRegion)",
        "--set", "global.edgeNodeId=$($Target.EdgeId)",
        "-f", $GlobalVals
    )

    foreach ($rel in $Target.ValuesFiles) {
        $full = Join-Path $HelmBase $rel
        if (Test-Path $full) { $helmArgs += @("-f", $full) }
    }

    if ($IsDryRun) { $helmArgs += "--dry-run" }

    helm @helmArgs
    if ($LASTEXITCODE -ne 0) { throw "Helm failed for $($Target.ClusterName)" }

    if ($Target.SaBankEdgesManifest -and -not $IsDryRun) {
        $manifest = Join-Path (Resolve-Path "$PSScriptRoot\..\..").Path $Target.SaBankEdgesManifest
        if (Test-Path $manifest) {
            Write-Host "[>] $tag Applying SA bank LOCAL_EDGE gateways..." -ForegroundColor Cyan
            kubectl apply -f $manifest -n $Namespace --context $Target.KubeContext
            if ($LASTEXITCODE -ne 0) { throw "kubectl apply failed for SA bank edges on $($Target.ClusterName)" }
        }
    }

    Write-Host "[+] $tag OK" -ForegroundColor Green
}

Write-Host "=== Regional edge cluster deploy (USA / Canada / UAE / SA 18-bank edges on akskoreneet) ===" -ForegroundColor Magenta
foreach ($t in $targets) {
    Invoke-RegionalDeploy -Target $t -IsDryRun:$DryRun
}
Write-Host "`n[+] Regional edge Helm deploy complete. Run Scripts/deploy_local_regional_edge_nodes.py for routing sync." -ForegroundColor Green
