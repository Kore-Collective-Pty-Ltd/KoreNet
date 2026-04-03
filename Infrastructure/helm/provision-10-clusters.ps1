#!/usr/bin/env pwsh
# provision-10-clusters.ps1
# Creates 10 new AKS clusters across regions, grants RBAC, deploys korenet workloads
# Regions: australiaeast, southeastasia, centralus, uksouth, northeurope,
#           brazilsouth, japaneast, canadacentral, southafricanorth, uaenorth
# Node size: Standard_D4ds_v4 (4 vCPU, 16 GB), 10 nodes per cluster
# Usage: ./Infrastructure/helm/provision-10-clusters.ps1

param(
    [string]$Subscription  = "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
    [string]$ResourceGroup = "korenetprod",
    [string]$K8sVersion    = "1.32",
    [string]$ImageTag      = "77.7.7",
    [switch]$SkipCreate,        # Skip cluster creation (resume from RBAC step)
    [switch]$SkipNodepools,     # Skip adding worker node pools
    [switch]$SkipRbac,          # Skip RBAC grants
    [switch]$SkipHelmDeploy     # Skip helm deployments
)

$ErrorActionPreference = "Stop"

# ── Constants ──────────────────────────────────────────────────────────────────
$TenantId          = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
$AcrName           = "korenetsacr"
$AcrRg             = "KoreNet-Prod"
$KvName            = "koreconfigsa"
$SystemVmSize      = "Standard_B2s"
$SystemNodeCount   = 3
$WorkerVmSize      = "Standard_D4ds_v4"
$WorkerNodeCount   = 10

$Regions = @(
    "australiaeast",
    "southeastasia",
    "centralus",
    "uksouth",
    "northeurope",
    "brazilsouth",
    "japaneast",
    "canadacentral",
    "southafricanorth",
    "uaenorth"
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$HelmRoot  = $ScriptDir

function Log-Section  { param($msg) Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Log-Info     { param($msg) Write-Host "  $msg"         -ForegroundColor Yellow }
function Log-Success  { param($msg) Write-Host "  ✓ $msg"       -ForegroundColor Green }
function Log-Error    { param($msg) Write-Host "  ✗ $msg"       -ForegroundColor Red }

# ── Validate Azure login ───────────────────────────────────────────────────────
Log-Section "Validating Azure login"
$account = az account show --query "{sub:id, name:name}" -o json 2>&1 | ConvertFrom-Json
if (-not $account) { throw "Not logged in to Azure. Run 'az login' first." }
Log-Info "Subscription: $($account.name) ($($account.sub))"
az account set --subscription $Subscription

# ── Lookup shared resource IDs ─────────────────────────────────────────────────
Log-Section "Looking up ACR and Key Vault resource IDs"
$AcrId = az acr show --name $AcrName --resource-group $AcrRg --query id -o tsv
$KvId  = az keyvault show --name $KvName --resource-group $ResourceGroup --query id -o tsv
Log-Info "ACR  : $AcrId"
Log-Info "KV   : $KvId"

# ── Phase 1: Create all clusters in parallel (--no-wait) ──────────────────────
if (-not $SkipCreate) {
    Log-Section "Phase 1: Creating 10 AKS clusters (parallel, no-wait)"

    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        # Limit DNS prefix to 54 chars as required by Azure
        $regionTag   = ($region -replace "[^a-z]","").Substring(0, [Math]::Min(8, ($region -replace "[^a-z]","").Length))
        $dnsPrefix   = "akskn-$regionTag-$(([guid]::NewGuid().ToString('N')).Substring(0,6))"

        Log-Info "Submitting create for $clusterName in $region ..."
        az aks create `
            --name $clusterName `
            --resource-group $ResourceGroup `
            --location $region `
            --kubernetes-version $K8sVersion `
            --node-count $SystemNodeCount `
            --node-vm-size $SystemVmSize `
            --node-osdisk-size 128 `
            --max-pods 30 `
            --network-plugin azure `
            --load-balancer-sku standard `
            --dns-service-ip 10.0.0.10 `
            --service-cidr 10.0.0.0/16 `
            --enable-addons azure-keyvault-secrets-provider `
            --dns-prefix $dnsPrefix `
            --generate-ssh-keys `
            --enable-managed-identity `
            --no-wait 2>&1 | Out-Null

        Log-Success "Submitted $clusterName"
    }

    Log-Section "Phase 1b: Waiting for all clusters to reach Succeeded state"
    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        Log-Info "Waiting for $clusterName ..."
        az aks wait `
            --name $clusterName `
            --resource-group $ResourceGroup `
            --created `
            --interval 30 `
            --timeout 1800
        Log-Success "$clusterName is Ready"
    }
}

# ── Phase 2: Add worker node pools ────────────────────────────────────────────
if (-not $SkipNodepools) {
    Log-Section "Phase 2: Adding Standard_D4ds_v4 worker pools (10 nodes each, parallel)"

    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        Log-Info "Adding workerpool1 to $clusterName ..."
        az aks nodepool add `
            --cluster-name $clusterName `
            --resource-group $ResourceGroup `
            --name workerpool1 `
            --node-count $WorkerNodeCount `
            --node-vm-size $WorkerVmSize `
            --node-osdisk-size 128 `
            --max-pods 30 `
            --mode User `
            --no-wait 2>&1 | Out-Null
        Log-Success "Submitted workerpool1 for $clusterName"
    }

    Log-Section "Phase 2b: Waiting for worker pools"
    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        Log-Info "Waiting for workerpool1 on $clusterName ..."
        az aks nodepool wait `
            --cluster-name $clusterName `
            --resource-group $ResourceGroup `
            --name workerpool1 `
            --created `
            --interval 30 `
            --timeout 1800
        Log-Success "workerpool1 ready on $clusterName"
    }
}

# ── Phase 3: Collect kubelet identities and grant RBAC ───────────────────────
if (-not $SkipRbac) {
    Log-Section "Phase 3: Collecting kubelet identities and granting RBAC"

    # Store identities for use in helm values files
    $global:ClusterIdentities = @{}

    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"

        $clientId  = az aks show --name $clusterName --resource-group $ResourceGroup `
            --query "identityProfile.kubeletidentity.clientId" -o tsv
        $objectId  = az aks show --name $clusterName --resource-group $ResourceGroup `
            --query "identityProfile.kubeletidentity.objectId" -o tsv

        $global:ClusterIdentities[$region] = @{ clientId = $clientId; objectId = $objectId }

        Log-Info "$region → clientId=$clientId  objectId=$objectId"

        # AcrPull
        az role assignment create `
            --assignee $objectId `
            --role "AcrPull" `
            --scope $AcrId 2>&1 | Out-Null

        # Key Vault Secrets User
        az role assignment create `
            --assignee $objectId `
            --role "Key Vault Secrets User" `
            --scope $KvId 2>&1 | Out-Null

        Log-Success "RBAC granted for $clusterName"
    }
}

# ── Phase 4: Retrieve kubectl credentials ─────────────────────────────────────
Log-Section "Phase 4: Retrieving kubectl credentials"
foreach ($region in $Regions) {
    $clusterName = "akskoreneet-$region"
    az aks get-credentials `
        --name $clusterName `
        --resource-group $ResourceGroup `
        --overwrite-existing 2>&1 | Out-Null
    Log-Success "Context added: $clusterName"
}

# ── Phase 5: Create per-region helm values files ──────────────────────────────
if (-not $SkipHelmDeploy) {
    Log-Section "Phase 5: Creating per-region helm values files"

    $umbrellaChartDir = Join-Path $HelmRoot "umbrella-controlplane"
    $korenetChartDir  = Join-Path $HelmRoot "KoreNet-umbrella"

    foreach ($region in $Regions) {
        # Ensure we have identity (may have been collected in this run or a prior run)
        if ($global:ClusterIdentities -and $global:ClusterIdentities[$region]) {
            $clientId = $global:ClusterIdentities[$region].clientId
        } else {
            # Fallback: fetch from Azure
            $clusterName = "akskoreneet-$region"
            $clientId = az aks show --name $clusterName --resource-group $ResourceGroup `
                --query "identityProfile.kubeletidentity.clientId" -o tsv
        }

        # ── umbrella-controlplane per-region values ──────────────────────────
        $umbrellaValuesPath = Join-Path $umbrellaChartDir "values-prod-$region.yaml"
        if (-not (Test-Path $umbrellaValuesPath)) {
            Set-Content -Path $umbrellaValuesPath -Value @"
# values-prod-$region.yaml — $region cluster overrides for Umbrella Control Plane
# Use with: helm upgrade --install umbrella-controlplane . -n korenet-umbrella `
#           -f values-prod-endpoints.yaml -f values-prod-$region.yaml

workloadIdentity:
  userAssignedIdentityID: "$clientId"
"@
            Log-Success "Created umbrella values: values-prod-$region.yaml"
        } else {
            Log-Info "Skipped (exists): umbrella-controlplane/values-prod-$region.yaml"
        }

        # ── korenet-umbrella per-region values ───────────────────────────────
        $korenetValuesPath = Join-Path $korenetChartDir "values-$region.yaml"
        if (-not (Test-Path $korenetValuesPath)) {
            Set-Content -Path $korenetValuesPath -Value @"
# values-$region.yaml — korenet-umbrella per-region values for $region cluster

global:
  environment: "production"
  region: "$region"
  imageTag: "$ImageTag"

ingress:
  enabled: true
  className: nginx
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
  hosts:
    api:         "api-$region.korenet.cloud"
    command:     "command-$region.korenet.cloud"
    treasury:    "treasury-$region.korenet.cloud"
    vault:       "vault-$region.korenet.cloud"
    settlement:  "settlement-$region.korenet.cloud"
    openbanking: "openbanking-$region.korenet.cloud"
    bond:        "bond-$region.korenet.cloud"
    crypto:      "crypto-$region.korenet.cloud"
    one:         "one-$region.korenet.cloud"
    globalmesh:  "globalmesh-$region.korenet.cloud"
    governance:  "governance-$region.korenet.cloud"
    compliance:  "compliance-$region.korenet.cloud"
    security:    "security-$region.korenet.cloud"

workloadIdentity:
  userAssignedIdentityID: "$clientId"
"@
            Log-Success "Created korenet values: values-$region.yaml"
        } else {
            Log-Info "Skipped (exists): KoreNet-umbrella/values-$region.yaml"
        }
    }
}

# ── Phase 6: Deploy umbrella-controlplane to each cluster ─────────────────────
if (-not $SkipHelmDeploy) {
    Log-Section "Phase 6: Deploying umbrella-controlplane to 10 clusters"
    $umbrellaChartDir = Join-Path $HelmRoot "umbrella-controlplane"
    $endpointsValues  = Join-Path $umbrellaChartDir "values-prod-endpoints.yaml"

    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        $regionValues = Join-Path $umbrellaChartDir "values-prod-$region.yaml"

        Log-Info "Deploying umbrella-controlplane to $clusterName ..."

        kubectl create namespace korenet-umbrella --context $clusterName `
            --dry-run=client -o yaml | kubectl apply -f - --context $clusterName 2>&1 | Out-Null

        # Install CSI secrets-store-csi-driver if not present (addon handles it but apply label)
        kubectl label namespace korenet-umbrella `
            "azure.workload.identity/use=true" `
            --overwrite --context $clusterName 2>&1 | Out-Null

        helm upgrade --install umbrella-controlplane $umbrellaChartDir `
            --namespace korenet-umbrella `
            --kube-context $clusterName `
            -f $endpointsValues `
            -f $regionValues `
            --wait `
            --timeout 10m

        Log-Success "umbrella-controlplane deployed to $clusterName"
    }
}

# ── Phase 7: Install NGINX Ingress Controller on each cluster ─────────────────
if (-not $SkipHelmDeploy) {
    Log-Section "Phase 7: Installing NGINX Ingress Controller on each cluster"

    foreach ($region in $Regions) {
        $clusterName = "akskoreneet-$region"
        Log-Info "Installing ingress-nginx on $clusterName ..."

        kubectl create namespace ingress-nginx --context $clusterName `
            --dry-run=client -o yaml | kubectl apply -f - --context $clusterName 2>&1 | Out-Null

        $nginxInstalled = helm list -n ingress-nginx --kube-context $clusterName -q 2>&1
        if ($nginxInstalled -notcontains "ingress-nginx") {
            helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx 2>&1 | Out-Null
            helm repo update 2>&1 | Out-Null
            helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx `
                --namespace ingress-nginx `
                --kube-context $clusterName `
                --set controller.replicaCount=2 `
                --set controller.nodeSelector."kubernetes\.io/os"=linux `
                --set defaultBackend.nodeSelector."kubernetes\.io/os"=linux `
                --wait `
                --timeout 10m
            Log-Success "ingress-nginx installed on $clusterName"
        } else {
            Log-Info "ingress-nginx already present on $clusterName, skipping"
        }
    }
}

# ── Phase 8: Deploy korenet-umbrella workloads to each cluster ────────────────
if (-not $SkipHelmDeploy) {
    Log-Section "Phase 8: Distributing korenet workloads across 10 clusters"
    $korenetChartDir = Join-Path $HelmRoot "KoreNet-umbrella"
    $prodValues      = Join-Path $korenetChartDir "values-prod.yaml"

    foreach ($region in $Regions) {
        $clusterName  = "akskoreneet-$region"
        $regionValues = Join-Path $korenetChartDir "values-$region.yaml"

        Log-Info "Deploying korenet workloads to $clusterName ..."

        kubectl create namespace korenet --context $clusterName `
            --dry-run=client -o yaml | kubectl apply -f - --context $clusterName 2>&1 | Out-Null

        helm upgrade --install korenet $korenetChartDir `
            --namespace korenet `
            --kube-context $clusterName `
            -f $prodValues `
            -f $regionValues `
            --wait `
            --timeout 25m

        Log-Success "korenet workloads deployed to $clusterName"
    }
}

# ── Phase 9: Verification summary ─────────────────────────────────────────────
Log-Section "Phase 9: Verifying all clusters"
foreach ($region in $Regions) {
    $clusterName = "akskoreneet-$region"
    Log-Info "--- $clusterName ---"
    $pods = kubectl get pods -A --context $clusterName `
        --field-selector "status.phase!=Running,status.phase!=Succeeded" `
        --no-headers 2>&1 | Where-Object { $_ -match "\S" }
    if ($pods) {
        Log-Error "Non-running pods on $clusterName:"
        $pods | ForEach-Object { Write-Host "    $_" -ForegroundColor Red }
    } else {
        Log-Success "All pods Running on $clusterName"
    }
}

Log-Section "DONE — 10 clusters provisioned and korenet distributed"
Write-Host ""
Write-Host "Cluster contexts added to kubeconfig:" -ForegroundColor Cyan
$Regions | ForEach-Object { Write-Host "  akskoreneet-$_" }
Write-Host ""
Write-Host "To check all clusters at once:" -ForegroundColor Cyan
Write-Host '  $regions = @("australiaeast","southeastasia","centralus","uksouth","northeurope","brazilsouth","japaneast","canadacentral","southafricanorth","uaenorth")'
Write-Host '  $regions | ForEach-Object { Write-Host "--- akskoreneet-$_ ---"; kubectl get pods -n korenet --context "akskoreneet-$_" }'
