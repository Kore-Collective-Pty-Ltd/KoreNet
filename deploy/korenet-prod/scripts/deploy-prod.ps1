# deploy-prod.ps1 — deploy korenet-umbrella Helm chart to every production AKS cluster in korenetprod
# Usage: pwsh -File deploy/korenet-prod/scripts/deploy-prod.ps1 [--dry-run]
# Run from workspace root: c:\Code\KoreNetFinal\KoreNet
[CmdletBinding()]
param(
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RESOURCE_GROUP   = "korenetprod"
$NAMESPACE        = "korenet"
$CHART_PATH       = "charts/korenet-umbrella"
$VALUES_HYDRATED  = "charts/korenet-umbrella/values.hydrated.yaml"
$CLASS_FILE       = "deploy/korenet-prod/values/classes/m.yaml"
$RELEASE_NAME     = "korenet-umbrella"

# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------
if (-not (Test-Path $VALUES_HYDRATED)) {
    Write-Error "[ERROR] $VALUES_HYDRATED not found — run bob_the_builder_orchestrator.py first"
    exit 1
}
if (-not (Test-Path $CLASS_FILE)) {
    Write-Error "[ERROR] $CLASS_FILE not found"
    exit 1
}

foreach ($tool in @("az", "helm", "kubectl", "kubelogin")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Error "[ERROR] '$tool' not found on PATH"
        exit 1
    }
}

# ---------------------------------------------------------------------------
# Production AKS deploy targets in korenetprod (each must exist in az aks list)
# ---------------------------------------------------------------------------
$CLUSTERS = @(
    "akskoreneet"
    "akskoreneet-eastus2"
    "akskoreneet-australiacentral"
    "akskoreneet-australiaeast"
    "akskoreneet-australiasoutheast"
    "akskoreneet-austriaeast"
    "akskoreneet-belgiumcentral"
    "akskoreneet-brazilsouth"
    "akskoreneet-canadacentral"
    "akskoreneet-canadaeast"
    "akskoreneet-centralindia"
    "akskoreneet-centralus"
    "akskoreneet-chilecentral"
    "akskoreneet-denmarkeast"
    "akskoreneet-eastasia"
    "akskoreneet-francecentral"
    "akskoreneet-germanywestcentral"
    "akskoreneet-indiasouthcentral"
    "akskoreneet-indonesiacentral"
    "akskoreneet-israelcentral"
    "akskoreneet-italynorth"
    "akskoreneet-japaneast"
    "akskoreneet-japanwest"
    "akskoreneet-koreacentral"
    "akskoreneet-koreasouth"
    "akskoreneet-malaysiawest"
    "akskoreneet-mexicocentral"
    "akskoreneet-newzealandnorth"
    "akskoreneet-northcentralus"
    "akskoreneet-northeurope"
    "akskoreneet-norwayeast"
    "akskoreneet-polandcentral"
    "akskoreneet-southcentralus"
    "akskoreneet-southindia"
    "akskoreneet-southeastasia"
    "akskoreneet-spaincentral"
    "akskoreneet-swedencentral"
    "akskoreneet-switzerlandnorth"
    "akskoreneet-uaenorth"
    "akskoreneet-uksouth"
    "akskoreneet-ukwest"
    "akskoreneet-westcentralus"
    "akskoreneet-westeurope"
    "akskoreneet-westus"
    "akskoreneet-westus2"
    "akskoreneet-westus3"
)

$TOTAL          = $CLUSTERS.Count
$PASS           = 0
$FAIL           = 0
$FAILED_CLUSTERS = [System.Collections.Generic.List[string]]::new()

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " KoreNet Production Umbrella Deploy" -ForegroundColor Cyan
Write-Host " Clusters : $TOTAL" -ForegroundColor Cyan
Write-Host " Chart    : $CHART_PATH" -ForegroundColor Cyan
Write-Host " Values   : $VALUES_HYDRATED + $CLASS_FILE" -ForegroundColor Cyan
Write-Host " DryRun   : $DryRun" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$idx = 0
foreach ($CLUSTER in $CLUSTERS) {
    $idx++
    Write-Host ""
    Write-Host "--- [$idx/$TOTAL] $CLUSTER ---" -ForegroundColor Yellow

    # Fetch kubeconfig
    $credArgs = @(
        "aks", "get-credentials",
        "--resource-group", $RESOURCE_GROUP,
        "--name", $CLUSTER,
        "--overwrite-existing",
        "--only-show-errors"
    )
    az @credArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[WARN] Could not fetch credentials for $CLUSTER — skipping"
        $FAIL++
        $FAILED_CLUSTERS.Add($CLUSTER)
        continue
    }

    # Convert kubeconfig to use Azure CLI token (non-interactive)
    kubelogin convert-kubeconfig -l azurecli
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "[WARN] kubelogin convert failed for $CLUSTER — skipping"
        $FAIL++
        $FAILED_CLUSTERS.Add($CLUSTER)
        continue
    }

    if (-not $DryRun) {
        # ---- FULL CLUSTER WIPE: uninstall all Helm releases, then delete namespace ----
        Write-Host "  Wiping all existing Helm releases in namespace '$NAMESPACE'..." -ForegroundColor Yellow
        $existingReleases = (helm list --short --namespace $NAMESPACE 2>$null) -split "`n" |
            Where-Object { $_.Trim() -ne "" }
        foreach ($rel in $existingReleases) {
            Write-Warning "  [WIPE] Uninstalling release '$($rel.Trim())' on $CLUSTER"
            helm uninstall $rel.Trim() --namespace $NAMESPACE 2>$null
        }

        Write-Host "  Deleting namespace '$NAMESPACE' (purges all remaining resources)..." -ForegroundColor Yellow
        kubectl delete namespace $NAMESPACE --ignore-not-found --wait=true --timeout=120s 2>$null
        # Wait until namespace is fully gone (avoids "being terminated" race on Helm install)
        $nsWaitSecs = 0
        while ((kubectl get namespace $NAMESPACE 2>$null) -and $nsWaitSecs -lt 120) {
            Write-Host "  Waiting for namespace '$NAMESPACE' to fully terminate... ($nsWaitSecs s)" -ForegroundColor Gray
            Start-Sleep -Seconds 5
            $nsWaitSecs += 5
        }
        Write-Host "  Namespace deleted. Recreating..." -ForegroundColor Gray
    }

    # (Re)create namespace clean
    kubectl create namespace $NAMESPACE 2>$null

    if (-not $DryRun) {
        # ---- Layer 1 fix: ACR pull secret ---------------------------------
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

        # ---- Layer 2 fix: App secrets from Key Vault ----------------------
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
                Write-Warning "  [WARN] KV secret '$($s.kvName)' not found or empty — skipping"
            }
        }

        # BANK-API-KEYS: single KV entry, but code reads both BANK_API_KEY and BANK_API_KEYS
        $bankVal = (az keyvault secret show --vault-name korenet-kv --name "BANK-API-KEYS" --query value -o tsv 2>$null)
        if ($LASTEXITCODE -eq 0 -and $bankVal) {
            # BANK_API_ENDPOINT defaults to "" in code — store a key so it is injectable later
            kubectl create secret generic bank-api-keys `
                --namespace $NAMESPACE `
                --from-literal="BANK_API_KEY=$bankVal" `
                --from-literal="BANK_API_KEYS=$bankVal" `
                --from-literal="BANK_API_ENDPOINT=" `
                --dry-run=client -o yaml | kubectl apply -f - 2>$null
        } else {
            Write-Warning "  [WARN] KV secret 'BANK-API-KEYS' not found or empty — skipping"
        }

    }

    # ---- Layers 3 & 4 fix: No --wait/--timeout/--atomic, use --force ------
    # --force handles pre-existing ownership conflicts (Layer 4)
    # Removing --wait/--atomic allows pods to start async (Layer 3)
    $helmArgs = @(
        "upgrade", "--install", $RELEASE_NAME, $CHART_PATH,
        "--namespace", $NAMESPACE,
        "--create-namespace",
        "--values", $VALUES_HYDRATED,
        "--values", $CLASS_FILE,
        "--force"
    )
    if ($DryRun) { $helmArgs += "--dry-run" }

    helm @helmArgs
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] $CLUSTER" -ForegroundColor Green
        $PASS++
    } else {
        Write-Host "[FAIL] $CLUSTER" -ForegroundColor Red
        $FAIL++
        $FAILED_CLUSTERS.Add($CLUSTER)
    }
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Deploy complete" -ForegroundColor Cyan
Write-Host " Passed : $PASS / $TOTAL" -ForegroundColor $(if ($PASS -eq $TOTAL) { "Green" } else { "Yellow" })
Write-Host " Failed : $FAIL / $TOTAL" -ForegroundColor $(if ($FAIL -gt 0) { "Red" } else { "Green" })
Write-Host "============================================================" -ForegroundColor Cyan

if ($FAIL -gt 0) {
    Write-Host ""
    Write-Host "Failed clusters:" -ForegroundColor Red
    foreach ($c in $FAILED_CLUSTERS) {
        Write-Host "  - $c" -ForegroundColor Red
    }
    exit 1
}

exit 0
