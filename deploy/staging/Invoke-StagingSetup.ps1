# =============================================================================
# KoreNet Staging Environment — Full Production Replication to akskoreneetstage
# PowerShell / Windows wrapper for the staging setup
#
# Usage (from repo root, after az login):
#   .\deploy\staging\Invoke-StagingSetup.ps1
# =============================================================================
#Requires -Version 7.0
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$StagingRG        = "korenet-staging",
    [string]$StagingCluster   = "akskoreneetstage",
    [string]$ProdRG           = "korenetprod",
    [string]$ProdCluster      = "akskoreneet",
    [string]$AcrName          = "korenetsacr",
    [string]$Location         = "eastus",
    [string]$K8sVersion       = "1.34",   # GA non-LTS (1.32/1.31 require LTS premium tier)
    [string]$NodeVmSize       = "Standard_D2_v3",
    [int]   $NodeCount        = 3,
    [switch]$SkipClusterCreate,
    [switch]$SkipManifestApply
)

$ErrorActionPreference = "Stop"
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:PATH"

function Write-Step { param([string]$msg) Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Write-Ok   { param([string]$msg) Write-Host "  ✓ $msg" -ForegroundColor Green }
function Write-Warn { param([string]$msg) Write-Host "  ! $msg" -ForegroundColor Yellow }

# ── Step 1: Verify az login ───────────────────────────────────────────────────
Write-Step "1/9 Verifying Azure login"
$acct = az account show -o json 2>&1 | ConvertFrom-Json
if (-not $acct.id) { Write-Error "Not logged in. Run: az login"; exit 1 }
Write-Ok "Logged in as $($acct.user.name) (sub: $($acct.id))"

# ── Step 2: Create Resource Group ────────────────────────────────────────────
Write-Step "2/9 Resource Group: $StagingRG"
if (-not $SkipClusterCreate) {
    az group create --name $StagingRG --location $Location `
        --tags environment=staging cluster=$StagingCluster owner=korenet `
        --output none
    Write-Ok "Resource group $StagingRG ready"
}

# ── Step 3: Create AKS Cluster ───────────────────────────────────────────────
Write-Step "3/9 AKS Cluster: $StagingCluster"
$clusterExists = az aks show --name $StagingCluster --resource-group $StagingRG 2>$null
if ($clusterExists -and -not $SkipClusterCreate) {
    Write-Warn "Cluster $StagingCluster already exists — skipping create"
} elseif (-not $SkipClusterCreate) {
    Write-Host "  Creating cluster (this takes 5-10 min)..."
    az aks create `
        --resource-group $StagingRG `
        --name $StagingCluster `
        --kubernetes-version $K8sVersion `
        --node-count $NodeCount `
        --node-vm-size $NodeVmSize `
        --enable-managed-identity `
        --enable-oidc-issuer `
        --enable-workload-identity `
        --network-plugin azure `
        --load-balancer-sku standard `
        --enable-cluster-autoscaler `
        --min-count 2 `
        --max-count 6 `
        --generate-ssh-keys `
        --tags environment=staging cluster=$StagingCluster `
        --output table
    Write-Ok "Cluster $StagingCluster created"
}

# ── Step 4: Attach ACR ───────────────────────────────────────────────────────
Write-Step "4/9 Attach ACR: $AcrName"
az aks update --resource-group $StagingRG --name $StagingCluster `
    --attach-acr $AcrName --output none
Write-Ok "ACR $AcrName attached to $StagingCluster"

# ── Step 5: Get Credentials ──────────────────────────────────────────────────
Write-Step "5/9 Get Credentials"
az aks get-credentials --resource-group $StagingRG --name $StagingCluster `
    --context $StagingCluster --overwrite-existing
Write-Ok "kubectl context '$StagingCluster' ready"

# ── Step 6: Create Namespaces ────────────────────────────────────────────────
Write-Step "6/9 Namespaces"
$namespaces = @("default","korenet","korenet-copilot","korenet-umbrella","lick",
                "sentinel","korenation","korenet-bridges","korenet-portal",
                "korenet-database","universal-core","koreconfigsa",
                "korenet-entereprise","korenet-validators","argocd")
foreach ($ns in $namespaces) {
    kubectl --context $StagingCluster create namespace $ns `
        --dry-run=client -o yaml 2>$null `
        | kubectl --context $StagingCluster apply -f - 2>$null
}
Write-Ok "$($namespaces.Count) namespaces ready"

# ── Step 7: ACR Pull Secret ──────────────────────────────────────────────────
Write-Step "7/9 ACR Pull Secret"
$acrServer = "$AcrName.azurecr.io"
$acrPwd    = az acr credential show --name $AcrName --query "passwords[0].value" -o tsv 2>&1
foreach ($ns in @("default","korenet","korenet-copilot","korenet-umbrella","korenet-portal")) {
    kubectl --context $StagingCluster create secret docker-registry acr-pull-secret `
        --docker-server=$acrServer `
        --docker-username=$AcrName `
        --docker-password=$acrPwd `
        --namespace=$ns `
        --dry-run=client -o yaml `
        | kubectl --context $StagingCluster apply -f - 2>$null
}
Write-Ok "ACR pull secrets created in key namespaces"

# ── Step 8: Apply Production Manifests (Kustomize Overlay) ──────────────────
Write-Step "8/9 Apply Staging Manifests"
if (-not $SkipManifestApply) {
    Write-Host "  Applying direct staging manifests (replica=1, cronjobs suspended)..."
    foreach ($manifest in @("prod-deploy.yaml","prod-service.yaml","prod-statefulset.yaml","prod-cronjob.yaml","prod-configmap.yaml")) {
        kubectl --context $StagingCluster apply -f "deploy/staging/$manifest" `
            --server-side --force-conflicts --timeout=15m 2>&1 | Select-Object -Last 3
    }
    Write-Ok "Manifests applied"
} else {
    Write-Warn "Skipped manifest apply (use: kubectl --context $StagingCluster apply -f deploy/staging/prod-deploy.yaml)"
}

# ── Step 9: Install NGINX Ingress ────────────────────────────────────────────
Write-Step "9/9 NGINX Ingress"
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx 2>$null
helm repo update 2>$null
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx `
    --kube-context $StagingCluster `
    --namespace ingress-nginx `
    --create-namespace `
    --set controller.replicaCount=2 `
    --timeout=5m `
    --wait 2>&1 | Select-Object -Last 3
Write-Ok "NGINX ingress installed"

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Step "STAGING ENVIRONMENT READY"
Write-Host "  Cluster  : $StagingCluster ($StagingRG)"
Write-Host "  Context  : $StagingCluster"
Write-Host "  K8s      : $K8sVersion"
Write-Host "  Nodes    : $NodeCount x $NodeVmSize (autoscale 2-6)"
Write-Host "  ACR      : $acrServer"
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor Yellow
Write-Host "    1. Bootstrap secrets:   .\deploy\staging\bootstrap-secrets.sh"
Write-Host "    2. Configure DNS:       staging.*.korenet.cloud → staging ingress IP"
Write-Host "    3. Verify health:       kubectl --context $StagingCluster get pods -A"
kubectl --context $StagingCluster get nodes 2>$null
