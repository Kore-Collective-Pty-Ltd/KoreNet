# retry-failed.ps1 — Retry only the 5 failed clusters from the main deploy run
# Run from workspace root: c:\Code\KoreNetFinal\KoreNet

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RESOURCE_GROUP  = "korenetprod"
$NAMESPACE       = "korenet"
$CHART_PATH      = "charts/korenet-umbrella"
$VALUES_HYDRATED = "charts/korenet-umbrella/values.hydrated.yaml"
$CLASS_FILE      = "deploy/korenet-prod/values/classes/m.yaml"
$RELEASE_NAME    = "korenet-umbrella"

$CLUSTERS = @(
    "akskoreneet"
    "akskoreneet-eastus"
    "akskoreneet-canadacentral"
    "akskoreneet-israelcentral"
    "akskoreneet-southcentralus"
    "akskoreneet-southindia"
)

$TOTAL           = $CLUSTERS.Count
$PASS            = 0
$FAIL            = 0
$FAILED_CLUSTERS = [System.Collections.Generic.List[string]]::new()

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " KoreNet — Retry Failed Clusters" -ForegroundColor Cyan
Write-Host " Clusters : $TOTAL" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$idx = 0
foreach ($CLUSTER in $CLUSTERS) {
    $idx++
    Write-Host ""
    Write-Host "--- [$idx/$TOTAL] $CLUSTER ---" -ForegroundColor Yellow

    # Fetch kubeconfig
    az aks get-credentials --resource-group $RESOURCE_GROUP --name $CLUSTER --overwrite-existing --only-show-errors
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[WARN] Could not fetch credentials for $CLUSTER — skipping"
        $FAIL++; $FAILED_CLUSTERS.Add($CLUSTER); continue
    }

    kubelogin convert-kubeconfig -l azurecli
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[WARN] kubelogin convert failed for $CLUSTER — skipping"
        $FAIL++; $FAILED_CLUSTERS.Add($CLUSTER); continue
    }

    # Wipe all existing Helm releases in namespace
    Write-Host "  Wiping all existing Helm releases in namespace '$NAMESPACE'..." -ForegroundColor Yellow
    $existingReleases = (helm list --short --namespace $NAMESPACE 2>$null) -split "`n" |
        Where-Object { $_.Trim() -ne "" }
    foreach ($rel in $existingReleases) {
        Write-Warning "  [WIPE] Uninstalling release '$($rel.Trim())' on $CLUSTER"
        helm uninstall $rel.Trim() --namespace $NAMESPACE 2>$null
    }

    # Delete namespace and wait until fully gone (fixes "namespace being terminated" race)
    Write-Host "  Deleting namespace '$NAMESPACE'..." -ForegroundColor Yellow
    kubectl delete namespace $NAMESPACE --ignore-not-found --wait=true --timeout=120s 2>$null
    $nsWaitSecs = 0
    while ((kubectl get namespace $NAMESPACE 2>$null) -and $nsWaitSecs -lt 120) {
        Write-Host "  Waiting for namespace '$NAMESPACE' to fully terminate... ($nsWaitSecs s)" -ForegroundColor Gray
        Start-Sleep -Seconds 5
        $nsWaitSecs += 5
    }
    # If namespace is still stuck (finalizers preventing deletion), force-clear them
    if (kubectl get namespace $NAMESPACE 2>$null) {
        Write-Warning "  [WARN] Namespace still terminating after 120s — force-clearing finalizers..."
        $nsJson = kubectl get namespace $NAMESPACE -o json 2>$null | ConvertFrom-Json
        if ($nsJson) {
            $nsJson.spec.finalizers = @()
            $nsJson | ConvertTo-Json -Depth 20 | kubectl replace --raw /api/v1/namespaces/$NAMESPACE/finalize -f - 2>$null
        }
        Start-Sleep -Seconds 8
        # One more wait pass after finalizer clear
        $postSecs = 0
        while ((kubectl get namespace $NAMESPACE 2>$null) -and $postSecs -lt 30) {
            Write-Host "  Post-finalizer wait... ($postSecs s)" -ForegroundColor Gray
            Start-Sleep -Seconds 3
            $postSecs += 3
        }
    }
    Write-Host "  Namespace deleted. Recreating..." -ForegroundColor Gray
    kubectl create namespace $NAMESPACE 2>$null

    # ACR pull secret
    Write-Host "  Creating ACR pull secret..." -ForegroundColor Gray
    $acrUser = (az acr credential show --name korenetsaacr --query "username" -o tsv 2>$null)
    $acrPass = (az acr credential show --name korenetsaacr --query "passwords[0].value" -o tsv 2>$null)
    if ($acrUser -and $acrPass) {
        kubectl create secret docker-registry acr-pull-secret `
            --namespace $NAMESPACE `
            --docker-server "korenetsaacr.azurecr.io" `
            --docker-username $acrUser `
            --docker-password $acrPass `
            --dry-run=client -o yaml | kubectl apply -f - 2>$null
    } else {
        Write-Warning "  [WARN] Could not fetch ACR credentials — acr-pull-secret NOT created"
    }

    # KV secrets → K8s secrets
    Write-Host "  Syncing KV secrets to K8s..." -ForegroundColor Gray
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
                --dry-run=client -o yaml | kubectl apply -f - 2>$null
        } else {
            Write-Warning "  [WARN] KV secret '$($s.kvName)' not found — skipping"
        }
    }
    $bankVal = (az keyvault secret show --vault-name korenet-kv --name "BANK-API-KEYS" --query value -o tsv 2>$null)
    if ($LASTEXITCODE -eq 0 -and $bankVal) {
        kubectl create secret generic bank-api-keys `
            --namespace $NAMESPACE `
            --from-literal="BANK_API_KEY=$bankVal" `
            --from-literal="BANK_API_KEYS=$bankVal" `
            --from-literal="BANK_API_ENDPOINT=" `
            --dry-run=client -o yaml | kubectl apply -f - 2>$null
    }

    # Helm install
    helm upgrade --install $RELEASE_NAME $CHART_PATH `
        --namespace $NAMESPACE `
        --create-namespace `
        --values $VALUES_HYDRATED `
        --values $CLASS_FILE `
        --force

    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] $CLUSTER" -ForegroundColor Green
        $PASS++
    } else {
        Write-Warning "[FAIL] $CLUSTER"
        $FAIL++
        $FAILED_CLUSTERS.Add($CLUSTER)
    }
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " RETRY COMPLETE: $PASS OK  $FAIL FAIL" -ForegroundColor Cyan
if ($FAILED_CLUSTERS.Count -gt 0) {
    Write-Host " Still failing:" -ForegroundColor Red
    $FAILED_CLUSTERS | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
}
Write-Host "============================================================" -ForegroundColor Cyan
