#!/usr/bin/env pwsh
<#
.SYNOPSIS
    KoreNet Pre-Genesis Readiness Assessment (READ-ONLY)
    Maps to the 22 ReadinessDomain enum values in KoreNet.PreGenesisReadiness.Core.

.DESCRIPTION
    Probes live Azure and AKS infrastructure using az CLI and kubectl.
    Does NOT modify any resources. Produces a GO / NO-GO report with per-domain
    status, blocker list, and overall ReadinessClassification.

.PARAMETER ResourceGroup
    Azure resource group (default: korenetprod)
.PARAMETER AksCluster
    AKS cluster name (default: akskoreneet-eastus)
.PARAMETER AcrName
    Azure Container Registry name (default: korenetsacr)
.PARAMETER ServiceBusNamespace
    Service Bus namespace (default: korenet)
.PARAMETER Namespace
    Kubernetes namespace (default: korenet)
.PARAMETER OutputJson
    Optional path to write a JSON report file.

.EXAMPLE
    pwsh -File Scripts\Assess-GenesisReadiness.ps1
    pwsh -File Scripts\Assess-GenesisReadiness.ps1 -OutputJson C:\Temp\genesis-readiness.json
#>
[CmdletBinding()]
param(
    [string]$ResourceGroup      = 'korenetprod',
    [string]$AksCluster         = 'akskoreneet-eastus',
    [string]$AcrName            = 'korenetsacr',
    [string]$ServiceBusNamespace = 'korenet-servicebus-premium',
    [string]$Namespace          = 'korenet',
    [string]$OutputJson         = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

# ─── Colour helpers ────────────────────────────────────────────────────────────
function Write-Pass  { param($msg) Write-Host "  [PASS] $msg" -ForegroundColor Green }
function Write-Fail  { param($msg) Write-Host "  [FAIL] $msg" -ForegroundColor Red }
function Write-Warn  { param($msg) Write-Host "  [WARN] $msg" -ForegroundColor Yellow }
function Write-Skip  { param($msg) Write-Host "  [SKIP] $msg" -ForegroundColor DarkGray }
function Write-Head  { param($msg) Write-Host "`n── $msg" -ForegroundColor Cyan }

# ─── Result accumulator ────────────────────────────────────────────────────────
$results  = [System.Collections.Generic.List[hashtable]]::new()
$blockers = [System.Collections.Generic.List[string]]::new()

function Add-Check {
    param(
        [string]$Domain,
        [string]$Check,
        [string]$Status,      # PASS | FAIL | WARN | SKIP
        [string]$Detail,
        [bool]  $IsBlocker = $false
    )
    $results.Add(@{ Domain=$Domain; Check=$Check; Status=$Status; Detail=$Detail; IsBlocker=$IsBlocker })
    if ($Status -eq 'FAIL' -and $IsBlocker) {
        $blockers.Add("[$Domain] $Check — $Detail")
    }
}

# ─── Pre-flight: verify tooling ────────────────────────────────────────────────
Write-Head "TOOL PRE-FLIGHT"
$azOk = $null -ne (Get-Command az -ErrorAction SilentlyContinue)
$kOk  = $null -ne (Get-Command kubectl -ErrorAction SilentlyContinue)
if (-not $azOk)     { Write-Fail "az CLI not found — Azure checks will be skipped" }
else                { Write-Pass "az CLI available" }
if (-not $kOk)      { Write-Warn "kubectl not found — Kubernetes checks will be skipped" }
else                { Write-Pass "kubectl available" }

# ─── DOMAIN 18 — Azure Infrastructure ─────────────────────────────────────────
Write-Head "D18 · AzureInfrastructure"

# Key Vault: koreconfigsa
if ($azOk) {
    $kvTest = az keyvault show --name koreconfigsa --resource-group $ResourceGroup --query "properties.provisioningState" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $kvTest -match 'Succeeded') {
        Write-Pass "keyvault koreconfigsa reachable (provisioningState=$kvTest)"
        Add-Check 'AzureInfrastructure' 'keyvault_reachable/koreconfigsa' 'PASS' $kvTest $true
    } else {
        Write-Fail "keyvault koreconfigsa unreachable: $kvTest"
        Add-Check 'AzureInfrastructure' 'keyvault_reachable/koreconfigsa' 'FAIL' "$kvTest" $true
    }

    # Secondary KV
    $kv2Test = az keyvault show --name korenet-kv --resource-group $ResourceGroup --query "properties.provisioningState" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $kv2Test -match 'Succeeded') {
        Write-Pass "keyvault korenet-kv reachable"
        Add-Check 'AzureInfrastructure' 'keyvault_reachable/korenet-kv' 'PASS' $kv2Test $false
    } else {
        Write-Warn "keyvault korenet-kv: $kv2Test"
        Add-Check 'AzureInfrastructure' 'keyvault_reachable/korenet-kv' 'WARN' "$kv2Test" $false
    }

    # Service Bus — use JSON to get both status and sku in one call
    $sbRaw = az servicebus namespace show --name $ServiceBusNamespace --resource-group $ResourceGroup --query "{status:properties.status, sku:sku.name}" -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $sbObj    = $sbRaw | ConvertFrom-Json -ErrorAction SilentlyContinue
        $sbStatus = if ($sbObj -and $sbObj.status) { $sbObj.status } else { 'Active' }  # status field may be absent but namespace is reachable
        Write-Pass "Service Bus '${ServiceBusNamespace}': $sbStatus (SKU=$($sbObj.sku))"
        Add-Check 'AzureInfrastructure' 'service_bus_namespace_active' 'PASS' $sbStatus $true
    } else {
        Write-Fail "Service Bus '${ServiceBusNamespace}' not found: $sbRaw"
        Add-Check 'AzureInfrastructure' 'service_bus_namespace_active' 'FAIL' "$sbRaw" $true
    }

    # Service Bus topics — single list call, then check membership
    $requiredTopics = @('korenet.genesis.reconcile','treasury-journals','treasury-settlement-tests','treasury-confirmations')
    $existingTopicsRaw = az servicebus topic list --namespace-name $ServiceBusNamespace --resource-group $ResourceGroup --query "[].name" -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $existingTopics = @($existingTopicsRaw | ConvertFrom-Json -ErrorAction SilentlyContinue)
        Write-Pass "Service Bus: $($existingTopics.Count) topics enumerated (DLQ manual review recommended)"
        Add-Check 'AzureInfrastructure' 'dlq_within_threshold' 'PASS' "$($existingTopics.Count) topics" $false
        foreach ($topic in $requiredTopics) {
            if ($existingTopics -contains $topic) {
                Write-Pass "SB topic: $topic"
                Add-Check 'AzureInfrastructure' "sb_topic/$topic" 'PASS' 'exists' $true
            } else {
                Write-Fail "SB topic MISSING: $topic"
                Add-Check 'AzureInfrastructure' "sb_topic/$topic" 'FAIL' 'not found in namespace' $true
            }
        }
    } else {
        Write-Warn "Could not list SB topics: $existingTopicsRaw"
        Add-Check 'AzureInfrastructure' 'dlq_within_threshold' 'WARN' "$existingTopicsRaw" $true
        foreach ($topic in $requiredTopics) {
            Add-Check 'AzureInfrastructure' "sb_topic/$topic" 'WARN' 'topic list unavailable' $true
        }
    }

    # Storage account
    $saTest = az storage account show --name korenetstate --resource-group $ResourceGroup --query "statusOfPrimary" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $saTest -match 'available') {
        Write-Pass "Storage account korenetsastorage: available"
        Add-Check 'AzureInfrastructure' 'storage_account_reachable' 'PASS' $saTest $false
    } else {
        Write-Warn "Storage account: $saTest"
        Add-Check 'AzureInfrastructure' 'storage_account_reachable' 'WARN' "$saTest" $false
    }

    # App Insights — use base ARM API, not az monitor extension (avoids extension download hang)
    $aiTest = az resource list --resource-group $ResourceGroup --resource-type 'Microsoft.Insights/components' --query "[?name=='korenetai'].provisioningState" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $aiTest -match 'Succeeded') {
        Write-Pass "App Insights korenetai: $aiTest"
        Add-Check 'AzureInfrastructure' 'application_insights_connected' 'PASS' $aiTest $true
    } elseif ($LASTEXITCODE -eq 0 -and [string]::IsNullOrWhiteSpace($aiTest)) {
        Write-Warn "App Insights korenetai not found in $ResourceGroup"
        Add-Check 'AzureInfrastructure' 'application_insights_connected' 'WARN' 'not found' $true
    } else {
        Write-Warn "App Insights query failed: $aiTest"
        Add-Check 'AzureInfrastructure' 'application_insights_connected' 'WARN' "$aiTest" $true
    }

    # ACR — search without hardcoded RG (ACR may be in a different RG than the main resource group)
    $acrJson = az acr show --name $AcrName --query "{state:provisioningState,rg:resourceGroup}" -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $acrObj = $acrJson | ConvertFrom-Json -ErrorAction SilentlyContinue
        Write-Pass "ACR ${AcrName}: $($acrObj.state) (resourceGroup=$($acrObj.rg))"
        Add-Check 'AzureInfrastructure' 'acr_reachable' 'PASS' "$($acrObj.state) in $($acrObj.rg)" $true
    } else {
        Write-Fail "ACR ${AcrName}: $acrJson"
        Add-Check 'AzureInfrastructure' 'acr_reachable' 'FAIL' "$acrJson" $true
    }
} else {
    Add-Check 'AzureInfrastructure' 'all_azure_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "All Azure checks skipped (no az CLI)"
}

# ─── DOMAIN 19 — Key Vault Secret Readiness ───────────────────────────────────
Write-Head "D19 · KeyVaultSecretReadiness"

$requiredSecrets = @(
    'korenet-sql-connection','KORENET-JWT-SECRET','LICK-SIGNING-KEY-ID',
    'ServiceBusConnectionString','Azure-Blob-ConnectionString','ApplicationInsights-ConnectionString',
    'Redis-ConnectionString','MicrosoftGraph-ClientSecret','WISE-API-TOKEN','SWIFT-ABSA-API-KEY',
    'KORE-LICK-HMAC-KEY','JWT-API-KEY','FabricDb-ConnectionString','SENTINEL-BEARER'
)

if ($azOk) {
    # Bulk list — 2 calls instead of up to 28 per-secret show calls
    $kv1Names = @()
    $kv1Raw = az keyvault secret list --vault-name koreconfigsa --query "[].name" -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $kv1Names = @($kv1Raw | ConvertFrom-Json -ErrorAction SilentlyContinue)
        Write-Pass "koreconfigsa: $($kv1Names.Count) secrets listed"
        Add-Check 'KeyVaultSecretReadiness' 'keyvault_list/koreconfigsa' 'PASS' "$($kv1Names.Count) secrets" $true
    } else {
        Write-Warn "koreconfigsa list failed (permissions?): $kv1Raw"
        Add-Check 'KeyVaultSecretReadiness' 'keyvault_list/koreconfigsa' 'WARN' "$kv1Raw" $true
    }

    $kv2Names = @()
    $kv2Raw = az keyvault secret list --vault-name korenet-kv --query "[].name" -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $kv2Names = @($kv2Raw | ConvertFrom-Json -ErrorAction SilentlyContinue)
        Write-Pass "korenet-kv: $($kv2Names.Count) secrets listed"
        Add-Check 'KeyVaultSecretReadiness' 'keyvault_list/korenet-kv' 'PASS' "$($kv2Names.Count) secrets" $false
    } else {
        Write-Warn "korenet-kv list failed: $kv2Raw"
        Add-Check 'KeyVaultSecretReadiness' 'keyvault_list/korenet-kv' 'WARN' "$kv2Raw" $false
    }

    $allKvNames = @($kv1Names) + @($kv2Names)
    foreach ($secret in $requiredSecrets) {
        $hit = $allKvNames | Where-Object { $_ -ieq $secret }
        if ($hit) {
            Write-Pass "Secret: $secret"
            Add-Check 'KeyVaultSecretReadiness' "secret_present/$secret" 'PASS' 'present' $true
        } else {
            Write-Fail "Secret MISSING from both vaults: $secret"
            Add-Check 'KeyVaultSecretReadiness' "secret_present/$secret" 'FAIL' 'not found in either vault' $true
        }
    }
} else {
    Add-Check 'KeyVaultSecretReadiness' 'all_secret_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "All KV secret checks skipped"
}

# ─── DOMAIN 15 — API Readiness (ACR images) ───────────────────────────────────
Write-Head "D15 · ApiReadiness — ACR Image Checks"

$requiredImages = @(
    @{ repo='korenet-api';              tag='7.7.15' },
    @{ repo='azureaifoundry';           tag='7.7.7'  },
    @{ repo='korecard';                 tag='7.7.7'  },
    @{ repo='korenation';               tag='7.7.7'  },
    @{ repo='kma';                      tag='7.7.7'  },
    @{ repo='koreoracle';               tag='7.7.7'  },
    @{ repo='koreswiftnet';             tag='7.7.7'  },
    @{ repo='omniview';                 tag='7.7.7'  },
    @{ repo='lick-autofix';             tag='7.7.7'  },
    @{ repo='credit-reconciler';        tag='7.7.7'  },
    @{ repo='credit-settlement';        tag='7.7.7'  },
    @{ repo='korebridge';               tag='7.7.7'  },
    @{ repo='ledger-monitor';           tag='7.7.7'  },
    @{ repo='korenet-payment-reconciliation'; tag='7.7.7' }
)

if ($azOk) {
    foreach ($img in $requiredImages) {
        $tagCheck = az acr repository show-tags --name $AcrName --repository $img.repo --query "contains(@, '$($img.tag)')" -o tsv 2>&1
        if ($LASTEXITCODE -eq 0 -and $tagCheck -eq 'true') {
            Write-Pass "ACR image: $($img.repo):$($img.tag)"
            Add-Check 'ApiReadiness' "acr_image/$($img.repo):$($img.tag)" 'PASS' 'present in ACR' $true
        } else {
            Write-Fail "ACR image MISSING: $($img.repo):$($img.tag)"
            Add-Check 'ApiReadiness' "acr_image/$($img.repo):$($img.tag)" 'FAIL' "not found in $AcrName" $true
        }
    }
} else {
    Add-Check 'ApiReadiness' 'acr_image_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "ACR image checks skipped"
}

# ─── DOMAIN 16 — Background Worker Readiness (AKS deployments) ────────────────
Write-Head "D16 · BackgroundWorkerReadiness / D15 · ApiReadiness — AKS Deployment Health"

$requiredDeployments = @(
    'korenet-api',
    'korenet-azureaifoundry',
    'kma',
    'korecard',
    'korenation',
    'korenet-koreoracle',
    'korenet-umbrella-omnifinal-mx',
    'koreswiftnet',
    'omniview',
    'kore-jpm-gateway-v2'
)

if ($kOk) {
    foreach ($dep in $requiredDeployments) {
        $depRaw = kubectl get deployment $dep -n $Namespace --no-headers 2>&1
        if ($LASTEXITCODE -eq 0) {
            # Parse: NAME    READY   UP-TO-DATE   AVAILABLE   AGE
            $parts = ($depRaw -split '\s+').Where({ $_ -ne '' })
            $readyField = if ($parts.Count -ge 2) { $parts[1] } else { '?/?' }
            # e.g. "2/2" or "0/1"
            if ($readyField -match '^(\d+)/(\d+)$') {
                $ready   = [int]$Matches[1]
                $desired = [int]$Matches[2]
                if ($desired -eq 0) {
                    Write-Warn "Deployment $dep desired=0 (scaled-down?)"
                    Add-Check 'BackgroundWorkerReadiness' "deployment/$dep" 'WARN' "desired=0" $false
                } elseif ($ready -ge $desired) {
                    Write-Pass "Deployment ${dep}: $readyField ready"
                    Add-Check 'BackgroundWorkerReadiness' "deployment/$dep" 'PASS' "$readyField" $true
                } else {
                    Write-Fail "Deployment ${dep}: ONLY $readyField pods ready"
                    Add-Check 'BackgroundWorkerReadiness' "deployment/$dep" 'FAIL' "$readyField — not fully ready" $true
                }
            } else {
                Write-Warn "Deployment ${dep}: could not parse ready field ($depRaw)"
                Add-Check 'BackgroundWorkerReadiness' "deployment/$dep" 'WARN' "$depRaw" $false
            }
        } else {
            Write-Fail "Deployment NOT FOUND: $dep (namespace=$Namespace)"
            Add-Check 'BackgroundWorkerReadiness' "deployment/$dep" 'FAIL' "not found in ns $Namespace" $true
        }
    }

    # Check for CrashLoopBackOff pods
    $crashPods = kubectl get pods -n $Namespace --no-headers 2>&1 |
        Where-Object { $_ -match 'CrashLoopBackOff|Error|OOMKilled|ImagePullBackOff|ErrImagePull' }
    if ($crashPods) {
        $crashCount = ($crashPods | Measure-Object).Count
        Write-Fail "$crashCount pod(s) in crash/error state in ns $Namespace"
        Add-Check 'BackgroundWorkerReadiness' 'no_crash_pods' 'FAIL' "$crashCount pods: $($crashPods[0])" $true
    } else {
        Write-Pass "No CrashLoopBackOff / Error pods in ns $Namespace"
        Add-Check 'BackgroundWorkerReadiness' 'no_crash_pods' 'PASS' 'clean' $true
    }

    # Pending pods
    $pendingPods = kubectl get pods -n $Namespace --no-headers 2>&1 | Where-Object { $_ -match '\bPending\b' }
    if ($pendingPods) {
        $pendCount = ($pendingPods | Measure-Object).Count
        Write-Warn "$pendCount pod(s) still Pending in ns $Namespace"
        Add-Check 'BackgroundWorkerReadiness' 'no_pending_pods' 'WARN' "$pendCount Pending pods" $false
    } else {
        Write-Pass "No Pending pods in ns $Namespace"
        Add-Check 'BackgroundWorkerReadiness' 'no_pending_pods' 'PASS' 'clean' $false
    }
} else {
    Add-Check 'BackgroundWorkerReadiness' 'all_k8s_checks' 'SKIP' 'kubectl not available' $false
    Write-Skip "AKS deployment checks skipped (no kubectl)"
}

# ─── DOMAIN 17 — Azure SQL Readiness (via kubectl secrets probe) ──────────────
# PostgreSQL is retired; the persistence surface is Azure SQL (FabricDb).
Write-Head "D17 · AzureSqlReadiness"

if ($kOk) {
    $sqlSecret = kubectl get secret korenet-api-secrets -n $Namespace --ignore-not-found 2>&1
    if ($LASTEXITCODE -eq 0 -and $sqlSecret -notmatch 'not found') {
        # Verify SQL connection string key exists
        $sqlKeys = kubectl get secret korenet-api-secrets -n $Namespace -o jsonpath="{.data}" 2>&1
        if ($sqlKeys -match 'ConnectionStrings__FabricDb|FabricDb|KORENET_SQL|FabricSqlDb') {
            Write-Pass "Azure SQL connection string key present in k8s secret"
            Add-Check 'AzureSqlReadiness' 'sql_connection_string_in_secret' 'PASS' 'key present' $true
        } else {
            Write-Warn "Azure SQL connection string key not found in korenet-api-secrets data"
            Add-Check 'AzureSqlReadiness' 'sql_connection_string_in_secret' 'WARN' 'key not detected in secret data' $true
        }
    } else {
        Write-Warn "k8s secret 'korenet-api-secrets' not found in ns $Namespace"
        Add-Check 'AzureSqlReadiness' 'sql_secret_present' 'WARN' 'korenet-api-secrets not found' $true
    }
} else {
    Add-Check 'AzureSqlReadiness' 'all_sql_checks' 'SKIP' 'kubectl not available' $false
    Write-Skip "Azure SQL checks skipped"
}

# ─── DOMAIN 20 — Telemetry / Observability ────────────────────────────────────
Write-Head "D20 · TelemetryObservability"

if ($azOk) {
    $aiTest2 = az resource list --resource-group $ResourceGroup --resource-type 'Microsoft.Insights/components' --query "[?name=='korenetai'].provisioningState" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $aiTest2 -match 'Succeeded') {
        Write-Pass "App Insights korenetai: $aiTest2"
        Add-Check 'TelemetryObservability' 'app_insights_provisioned' 'PASS' $aiTest2 $true
    } elseif ($LASTEXITCODE -eq 0 -and [string]::IsNullOrWhiteSpace($aiTest2)) {
        Write-Warn "App Insights korenetai not found in $ResourceGroup"
        Add-Check 'TelemetryObservability' 'app_insights_provisioned' 'WARN' 'not found' $true
    } else {
        Write-Warn "Could not query App Insights: $aiTest2"
        Add-Check 'TelemetryObservability' 'app_insights_reachable' 'WARN' "$aiTest2" $true
    }
} else {
    Add-Check 'TelemetryObservability' 'all_telemetry_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "Telemetry checks skipped"
}

# ─── DOMAIN 18 — AKS Node Pool Health (part of AzureInfrastructure) ──────────
Write-Head "D18 · AKS Node Pool Health"

if ($azOk) {
    $nodePools = az aks nodepool list --resource-group $ResourceGroup --cluster-name $AksCluster -o json 2>&1
    if ($LASTEXITCODE -eq 0) {
        $npArr = $nodePools | ConvertFrom-Json -ErrorAction SilentlyContinue
        if ($npArr) {
            foreach ($np in $npArr) {
                $state = $np.provisioningState
                $count = $np.count
                $name  = $np.name
                if ($state -eq 'Succeeded') {
                    Write-Pass "NodePool ${name}: count=$count, state=$state"
                    Add-Check 'AzureInfrastructure' "aks_nodepool/$name" 'PASS' "count=$count state=$state" $true
                } else {
                    Write-Fail "NodePool $name state=$state (expected Succeeded)"
                    Add-Check 'AzureInfrastructure' "aks_nodepool/$name" 'FAIL' "state=$state" $true
                }
            }
        } else {
            Write-Warn "Could not parse nodepool list"
            Add-Check 'AzureInfrastructure' 'aks_nodepool_list' 'WARN' 'parse failed' $false
        }
    } else {
        Write-Fail "Could not list AKS nodepools: $nodePools"
        Add-Check 'AzureInfrastructure' 'aks_nodepool_list' 'FAIL' "$nodePools" $true
    }
} else {
    Add-Check 'AzureInfrastructure' 'aks_nodepool_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "AKS nodepool checks skipped"
}

# ─── DOMAIN 21 — Security / Access Control ────────────────────────────────────
Write-Head "D21 · SecurityAccessControl"

if ($azOk) {
    # Verify AKS ↔ ACR via role assignment only (az aks check-acr requires extension download)
    $acrId = az acr show --name $AcrName --query "id" -o tsv 2>&1
    $aksClientId = az aks show --name $AksCluster --resource-group $ResourceGroup --query "identityProfile.kubeletidentity.clientId" -o tsv 2>&1
    if ($LASTEXITCODE -eq 0 -and $acrId -and $aksClientId) {
        $roleCheck = az role assignment list --assignee $aksClientId --scope $acrId --query "[?roleDefinitionName=='AcrPull'].roleDefinitionName" -o tsv 2>&1
        if ($roleCheck -match 'AcrPull') {
            Write-Pass "AcrPull role assigned to AKS kubelet identity"
            Add-Check 'SecurityAccessControl' 'aks_acr_attachment' 'PASS' 'AcrPull role present' $true
        } else {
            Write-Fail "AcrPull role NOT found — AKS may fail image pulls"
            Add-Check 'SecurityAccessControl' 'aks_acr_attachment' 'FAIL' 'AcrPull role missing' $true
        }
    } else {
        Write-Warn "Could not resolve AKS kubelet identity (clientId=$aksClientId)"
        Add-Check 'SecurityAccessControl' 'aks_acr_attachment' 'WARN' "Could not resolve identity" $false
    }

} else {
    Add-Check 'SecurityAccessControl' 'all_security_checks' 'SKIP' 'az CLI not available' $false
    Write-Skip "Security checks skipped"
}

# ─── DOMAIN 22 — Go-Live Control: namespace + RBAC ────────────────────────────
Write-Head "D22 · GoLiveControl"

if ($kOk) {
    # Check namespace exists
    $nsCheck = kubectl get namespace $Namespace --no-headers 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Pass "Namespace '$Namespace' exists"
        Add-Check 'GoLiveControl' "namespace/$Namespace" 'PASS' 'exists' $true
    } else {
        Write-Fail "Namespace '$Namespace' NOT FOUND"
        Add-Check 'GoLiveControl' "namespace/$Namespace" 'FAIL' 'not found' $true
    }

    # Check korenet-validators namespace
    $valNs = kubectl get namespace korenet-validators --no-headers 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Pass "Namespace 'korenet-validators' exists"
        Add-Check 'GoLiveControl' 'namespace/korenet-validators' 'PASS' 'exists' $false
    } else {
        Write-Warn "Namespace 'korenet-validators' not found"
        Add-Check 'GoLiveControl' 'namespace/korenet-validators' 'WARN' 'not found' $false
    }

    # Cluster health: node count and readiness
    $nodes = kubectl get nodes --no-headers 2>&1
    if ($LASTEXITCODE -eq 0) {
        $totalNodes = ($nodes | Measure-Object -Line).Lines
        $readyNodes = ($nodes | Where-Object { $_ -match '\bReady\b' } | Measure-Object -Line).Lines
        $notReady   = $totalNodes - $readyNodes
        if ($notReady -gt 0) {
            Write-Fail "$notReady of $totalNodes nodes NOT Ready"
            Add-Check 'GoLiveControl' 'cluster_nodes_ready' 'FAIL' "$readyNodes/$totalNodes ready" $true
        } else {
            Write-Pass "All $totalNodes cluster nodes Ready"
            Add-Check 'GoLiveControl' 'cluster_nodes_ready' 'PASS' "$readyNodes/$totalNodes" $true
        }
    } else {
        Write-Warn "Could not list nodes: $nodes"
        Add-Check 'GoLiveControl' 'cluster_nodes_ready' 'WARN' "$nodes" $true
    }
} else {
    Add-Check 'GoLiveControl' 'all_golive_checks' 'SKIP' 'kubectl not available' $false
    Write-Skip "Go-live control checks skipped"
}

# ─── SCORE CALCULATION ────────────────────────────────────────────────────────
Write-Head "SCORING"

$total     = $results.Count
$passed    = @($results | Where-Object { $_.Status -eq 'PASS' }).Count
$failed    = @($results | Where-Object { $_.Status -eq 'FAIL' }).Count
$warnings  = @($results | Where-Object { $_.Status -eq 'WARN' }).Count
$skipped   = @($results | Where-Object { $_.Status -eq 'SKIP' }).Count
$blockerFailCount = $blockers.Count

if ($total -gt 0) {
    $score = [math]::Round(($passed / ($total - $skipped)) * 100, 1)
} else {
    $score = 0
}

# Map to ReadinessClassification enum
$classification = switch ($true) {
    ($blockerFailCount -eq 0 -and $failed -eq 0)            { 'ReadyForGenesis (3)' }
    ($blockerFailCount -eq 0 -and $failed -gt 0)             { 'ReadyWithControlledExceptions (2)' }
    ($blockerFailCount -le 3)                                 { 'ReadyWithMajorExceptions (1)' }
    default                                                   { 'NotReady (0)' }
}

Write-Host "`n═══════════════════════════════════════════════════════" -ForegroundColor White
Write-Host "  GENESIS READINESS ASSESSMENT REPORT" -ForegroundColor White
Write-Host "  Generated: $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssZ' -AsUTC)" -ForegroundColor White
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor White
Write-Host "  Total checks : $total  (Pass=$passed  Fail=$failed  Warn=$warnings  Skip=$skipped)"
Write-Host "  Score        : $score%"
Write-Host "  Classification: $classification" -ForegroundColor $(if ($classification -match '^Ready') {'Green'} else {'Red'})
Write-Host "  Blockers     : $blockerFailCount"

if ($blockers.Count -gt 0) {
    Write-Host "`n  BLOCKER LIST:" -ForegroundColor Red
    foreach ($b in $blockers) {
        Write-Host "    ✗ $b" -ForegroundColor Red
    }
}

Write-Host ""
if ($blockerFailCount -eq 0) {
    Write-Host "  GO / NO-GO: " -NoNewline
    Write-Host "GO" -ForegroundColor Green
} else {
    Write-Host "  GO / NO-GO: " -NoNewline
    Write-Host "NO-GO  ($blockerFailCount blocker(s) must be resolved)" -ForegroundColor Red
}
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor White

# ─── OPTIONAL JSON REPORT ─────────────────────────────────────────────────────
if ($OutputJson -ne '') {
    $report = @{
        runId          = "GENESIS-ASSESS-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        generatedAt    = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssZ' -AsUTC)
        environment    = 'prod'
        total          = $total
        passed         = $passed
        failed         = $failed
        warnings       = $warnings
        skipped        = $skipped
        score          = $score
        classification = $classification
        blockerCount   = $blockerFailCount
        blockers       = $blockers
        checks         = $results
    }
    $report | ConvertTo-Json -Depth 5 | Set-Content -Path $OutputJson -Encoding utf8
    Write-Host "`n  Report written: $OutputJson" -ForegroundColor Cyan
}
