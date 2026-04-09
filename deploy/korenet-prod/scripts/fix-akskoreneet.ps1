# fix-akskoreneet.ps1 — Targeted fix for akskoreneet stuck namespace + redeploy
# Run from workspace root: c:\Code\KoreNetFinal\KoreNet

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RESOURCE_GROUP  = "korenetprod"
$CLUSTER         = "akskoreneet"
$NAMESPACE       = "korenet"
$CHART_PATH      = "charts/korenet-umbrella"
$VALUES_HYDRATED = "charts/korenet-umbrella/values.hydrated.yaml"
$CLASS_FILE      = "deploy/korenet-prod/values/classes/m.yaml"
$RELEASE_NAME    = "korenet-umbrella"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " KoreNet — Fix akskoreneet (stuck namespace + redeploy)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Step 1: Fetch credentials
Write-Host "`n[1/6] Fetching kubeconfig for $CLUSTER..." -ForegroundColor Yellow
az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER --overwrite-existing --only-show-errors
if ($LASTEXITCODE -ne 0) { Write-Error "Failed to get credentials for $CLUSTER"; exit 1 }
kubelogin convert-kubeconfig -l azurecli
if ($LASTEXITCODE -ne 0) { Write-Error "kubelogin failed for $CLUSTER"; exit 1 }

# Step 2: Wipe existing Helm releases
Write-Host "`n[2/6] Wiping existing Helm releases..." -ForegroundColor Yellow
$existingReleases = (helm list --short --namespace $NAMESPACE 2>$null) -split "`n" |
    Where-Object { $_.Trim() -ne "" }
foreach ($rel in $existingReleases) {
    Write-Host "  Uninstalling release '$($rel.Trim())'..."
    helm uninstall $rel.Trim() --namespace $NAMESPACE 2>$null
}

# Step 3: Force-delete namespace with finalizer patch
Write-Host "`n[3/6] Force-deleting namespace '$NAMESPACE'..." -ForegroundColor Yellow

# Try normal delete first
kubectl delete namespace $NAMESPACE --ignore-not-found --wait=false 2>$null

# Immediately patch out finalizers if namespace exists
Start-Sleep -Seconds 3
$nsExists = kubectl get namespace $NAMESPACE 2>$null
if ($nsExists) {
    Write-Host "  Namespace exists (possibly Terminating) — patching out finalizers..." -ForegroundColor Yellow
    $nsJson = kubectl get namespace $NAMESPACE -o json 2>$null | ConvertFrom-Json
    if ($nsJson) {
        $nsJson.spec.finalizers = @()
        $finalizeBody = $nsJson | ConvertTo-Json -Depth 20
        $finalizeBody | kubectl replace --raw /api/v1/namespaces/$NAMESPACE/finalize -f -
        Write-Host "  Finalizers cleared." -ForegroundColor Green
    }
}

# Wait up to 30s for namespace to fully terminate after finalizer removal
$waitSecs = 0
while ((kubectl get namespace $NAMESPACE 2>$null) -and $waitSecs -lt 30) {
    Write-Host "  Waiting for namespace to terminate... ($waitSecs s)" -ForegroundColor Gray
    Start-Sleep -Seconds 3
    $waitSecs += 3
}

$stillExists = kubectl get namespace $NAMESPACE 2>$null
if ($stillExists) {
    Write-Warning "  Namespace still present after finalizer patch + 30s wait. Proceeding anyway..."
} else {
    Write-Host "  Namespace fully terminated." -ForegroundColor Green
}

# Step 4: Recreate namespace
Write-Host "`n[4/6] Recreating namespace '$NAMESPACE'..." -ForegroundColor Yellow
kubectl create namespace $NAMESPACE
if ($LASTEXITCODE -ne 0) { Write-Error "Failed to create namespace $NAMESPACE"; exit 1 }
Write-Host "  Namespace created." -ForegroundColor Green

# Step 5: Create ACR pull secret
Write-Host "`n[5/6] Creating ACR pull secret..." -ForegroundColor Yellow
$acrUser = (az acr credential show --name korenetsaacr --query "username" -o tsv 2>$null)
$acrPass = (az acr credential show --name korenetsaacr --query "passwords[0].value" -o tsv 2>$null)
if ($acrUser -and $acrPass) {
    kubectl create secret docker-registry acr-pull-secret `
        --namespace $NAMESPACE `
        --docker-server "korenetsaacr.azurecr.io" `
        --docker-username $acrUser `
        --docker-password $acrPass
    Write-Host "  ACR pull secret created." -ForegroundColor Green
} else {
    Write-Warning "  Could not fetch ACR credentials — acr-pull-secret NOT created"
}

# Step 6: Sync KV secrets and Helm install
Write-Host "`n[6/6] Syncing KV secrets + Helm install..." -ForegroundColor Yellow
$secretDefs = @(
    @{ kvName = "JWT-SECRET-KEY";        k8sName = "jwt-secret-key";        envKey = "KORENET_JWT_SECRET" },
    @{ kvName = "DATABASE-CONNECTION";   k8sName = "database-connection";   envKey = "DATABASE_CONNECTION_STRING" },
    @{ kvName = "AZURE-CLIENT-ID";       k8sName = "azure-client-id";       envKey = "AZURE_CLIENT_ID" },
    @{ kvName = "AZURE-CLIENT-SECRET";   k8sName = "azure-client-secret";   envKey = "AZURE_CLIENT_SECRET" },
    @{ kvName = "AZURE-TENANT-ID";       k8sName = "azure-tenant-id";       envKey = "AZURE_TENANT_ID" },
    @{ kvName = "KORENET-PROD-TOKEN";    k8sName = "korenet-prod-token";    envKey = "KORENET_PROD_TOKEN" },
    @{ kvName = "LICK-HMAC-KEY";         k8sName = "lick-hmac-key";         envKey = "LICK_HMAC_KEY" },
    @{ kvName = "DB-ENCRYPTION-KEY";     k8sName = "db-encryption-key";     envKey = "DB_ENCRYPTION_KEY" },
    @{ kvName = "KORENET-VAULT-TOKEN";   k8sName = "korenet-vault-token";   envKey = "PROD_VAULT_TOKEN" },
    @{ kvName = "KORENET-CARD-TOKEN";    k8sName = "korenet-card-token";    envKey = "PROD_CARD_BINDING_TOKEN" },
    @{ kvName = "KORENET-CLUSTER-TOKEN"; k8sName = "korenet-cluster-token"; envKey = "KORENET_CLUSTER_TOKEN" }
)
foreach ($s in $secretDefs) {
    $val = (az keyvault secret show --vault-name korenet-kv --name $s.kvName --query value -o tsv 2>$null)
    if ($LASTEXITCODE -eq 0 -and $val) {
        kubectl create secret generic $s.k8sName `
            --namespace $NAMESPACE `
            --from-literal="$($s.envKey)=$val" `
            --dry-run=client -o yaml | kubectl apply -f -
    } else {
        Write-Warning "  KV secret '$($s.kvName)' not found — skipping"
    }
}
$bankVal = (az keyvault secret show --vault-name korenet-kv --name "BANK-API-KEYS" --query value -o tsv 2>$null)
if ($LASTEXITCODE -eq 0 -and $bankVal) {
    kubectl create secret generic bank-api-keys `
        --namespace $NAMESPACE `
        --from-literal="BANK_API_KEY=$bankVal" `
        --from-literal="BANK_API_KEYS=$bankVal" `
        --from-literal="BANK_API_ENDPOINT=" `
        --dry-run=client -o yaml | kubectl apply -f -
}

Write-Host "  Running Helm install..." -ForegroundColor Yellow
helm upgrade --install $RELEASE_NAME $CHART_PATH `
    --namespace $NAMESPACE `
    --create-namespace `
    --values $VALUES_HYDRATED `
    --values $CLASS_FILE `
    --force-replace

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n[OK] $CLUSTER deployed successfully." -ForegroundColor Green
    Write-Host "`nPod status:"
    kubectl get pods -n $NAMESPACE
} else {
    Write-Error "[FAIL] $CLUSTER — Helm install failed"
    exit 1
}
