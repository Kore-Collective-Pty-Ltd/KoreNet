#requires -Version 7
<#
.SYNOPSIS
    Human-gated Phase-0 provisioning runbook for the KoreNet runbook-executor.

.DESCRIPTION
    The runbook-executor is a WRITE-gated settlement-adjacent component. It refuses
    to start until its governed Key Vault + Storage artifacts exist. All the
    building blocks are already committed:

      * infra/phase0-runbook-executor.bicep                  (table + RBAC + RSA receipt key)
      * deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml
      * deploy/k8s/mcp-runbook-executor/deployment.yaml

    This script is the ONE orchestrated, fail-closed sequence a privileged operator
    runs (with delegated admin / Owner-on-RG auth) to bring the component online.
    It NEVER fabricates governed material:
      - The trusted-authority registry is supplied by the operator as a JSON file
        and validated against the executor's runtime schema (approvalEnvelope.ts).
      - The Teams webhook URL is supplied as a secure value.
      - The RSA receipt-signing key is generated INSIDE Key Vault by the Bicep
        template (non-exportable); only its versioned public URI is surfaced.

    SAFETY: nothing is changed unless -Execute is passed. Without it the script
    prints the exact plan (steps + resolved values) and exits. The live rollout
    step additionally requires the confirmation phrase.

.PARAMETER ResourceGroup
    Resource group holding the Key Vault + Storage account (default: korenetprod).

.PARAMETER StorageAccountName
    Storage account backing the approval-nonce table (default: koreconfigsa).

.PARAMETER KeyVaultName
    RBAC-enabled Key Vault for the receipt key + governed secrets (default: koreconfigsa).

.PARAMETER Namespace
    Kubernetes namespace of the executor (default: korenet-copilot).

.PARAMETER ExecutorClientId
    Client (app) ID of the executor Workload Identity. Defaults to the value wired
    into secretproviderclass.yaml. The Bicep needs the PRINCIPAL (object) ID, which
    this script resolves from the client ID via `az ad sp show`.

.PARAMETER TrustedAuthorityRegistryPath
    Path to the operator-authored trusted-authority registry JSON (array of
    authorities with PUBLIC keys only). REQUIRED for -Execute. Validated before use.

.PARAMETER TeamsWebhookUrl
    Teams incoming-webhook URL for executor alerts. REQUIRED for -Execute.

.PARAMETER Image
    Optional container image to roll out (e.g. korenetsacr.azurecr.io/mcp/runbook-executor:<tag>).
    When omitted, the image already pinned in deployment.yaml is used.

.PARAMETER Execute
    Actually perform the steps. Absent => plan-only (no changes).

.EXAMPLE
    # 1) Review the plan (no changes):
    pwsh -File Scripts/Deploy-Phase0RunbookExecutor.ps1

    # 2) Execute with operator-supplied governed inputs:
    pwsh -File Scripts/Deploy-Phase0RunbookExecutor.ps1 -Execute `
        -TrustedAuthorityRegistryPath C:\secure\trusted-authorities.json `
        -TeamsWebhookUrl (Read-Host -AsSecureString 'Teams webhook URL' | ConvertFrom-SecureString -AsPlainText) `
        -Image korenetsacr.azurecr.io/mcp/runbook-executor:20260713-runbook-stderr-dispatcher-f055782816

.NOTES
    Requires: Azure CLI (delegated admin able to write RBAC + KV + Storage on the RG),
    kubectl with a working context for the AKS cluster, jq-free (uses az --query).
#>
[CmdletBinding()]
param(
    [string]$ResourceGroup = 'korenetprod',
    [string]$StorageAccountName = 'koreconfigsa',
    [string]$KeyVaultName = 'koreconfigsa',
    [string]$Namespace = 'korenet-copilot',
    [string]$ExecutorClientId = 'dce02050-1b3a-4ae8-a38c-ede7a9c3a33d',
    [string]$TrustedAuthorityRegistryPath,
    [string]$TeamsWebhookUrl,
    [string]$Image,
    [switch]$Execute
)

Set-StrictMode -Version 3
$ErrorActionPreference = 'Stop'
$env:AZURE_CORE_NO_COLOR = 'true'

$CorrelationId = [guid]::NewGuid().ToString()
$RepoRoot = Split-Path $PSScriptRoot -Parent
$BicepPath = Join-Path $RepoRoot 'infra/phase0-runbook-executor.bicep'
$SpcPath = Join-Path $RepoRoot 'deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml'
$BofaEdgeRbacPath = Join-Path $RepoRoot 'deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml'
$DeploymentPath = Join-Path $RepoRoot 'deploy/k8s/mcp-runbook-executor/deployment.yaml'
$Deployment = 'mcp-runbook-executor'
$CryptoConfigMap = 'runbook-executor-crypto-config'
$ConfirmPhrase = "CONFIRM RUNBOOK EXECUTION: RB-PHASE0-EXECUTOR-BRINGUP-001"

function Write-Step { param([string]$M) Write-Host "`n>> $M" -ForegroundColor Cyan }
function Write-Ok   { param([string]$M) Write-Host "   [ok] $M" -ForegroundColor Green }
function Write-Plan { param([string]$M) Write-Host "   [plan] $M" -ForegroundColor Yellow }
function Write-Err  { param([string]$M) Write-Host "   [err] $M" -ForegroundColor Red }

function Assert-Tool {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required tool '$Name' not found on PATH."
    }
}

# ---------------------------------------------------------------------------
# Validate the operator-supplied trusted-authority registry (NEVER fabricated).
# Mirrors Tools/runbook-executor/src/approvalEnvelope.ts loadTrustedAuthoritiesFromEnv.
# ---------------------------------------------------------------------------
function Test-TrustedAuthorityRegistry {
    param([Parameter(Mandatory)][string]$Path)
    if (-not (Test-Path $Path)) { throw "Trusted-authority registry file not found: $Path" }
    $raw = Get-Content $Path -Raw
    # -NoEnumerate: a single-element JSON array otherwise unwraps to a scalar
    # PSCustomObject, which would fail the IEnumerable check below and reject a
    # valid one-authority registry. -NoEnumerate keeps it as an Object[].
    try { $arr = $raw | ConvertFrom-Json -Depth 20 -NoEnumerate } catch { throw "Registry is not valid JSON: $($_.Exception.Message)" }
    if ($arr -isnot [System.Collections.IEnumerable] -or $arr -is [string]) {
        throw "Registry must be a JSON array."
    }
    $list = @($arr)
    if ($list.Count -eq 0) { throw "Registry must be a NON-EMPTY JSON array." }

    $i = 0
    foreach ($a in $list) {
        $ctx = "authority[$i]"
        foreach ($f in 'authorityId', 'enabled', 'roles', 'sourceChannels', 'algorithms', 'publicKeyPem') {
            if (-not ($a.PSObject.Properties.Name -contains $f)) { throw "$ctx missing required field '$f'." }
        }
        if ([string]::IsNullOrWhiteSpace([string]$a.authorityId)) { throw "$ctx.authorityId is empty." }
        if ($a.enabled -isnot [bool]) { throw "$ctx.enabled must be a boolean." }
        if (@($a.roles).Count -eq 0) { throw "$ctx.roles must be a non-empty string array." }
        if (@($a.sourceChannels).Count -eq 0) { throw "$ctx.sourceChannels must be a non-empty string array." }
        $algs = @($a.algorithms)
        if ($algs.Count -eq 0 -or ($algs | Where-Object { $_ -ne 'RS256' })) {
            throw "$ctx.algorithms must contain only 'RS256'."
        }
        $pem = [string]$a.publicKeyPem
        # Fail-closed guards against placeholder / accidental private-key material.
        if ($pem -match 'PRIVATE KEY') { throw "$ctx.publicKeyPem contains a PRIVATE KEY. Only PUBLIC keys are allowed." }
        if ($pem -notmatch 'BEGIN PUBLIC KEY|BEGIN RSA PUBLIC KEY') { throw "$ctx.publicKeyPem is not a PEM public key." }
        if ($pem -match 'REPLACE|PLACEHOLDER|CHANGEME|TODO|EXAMPLE') { throw "$ctx.publicKeyPem looks like a placeholder." }
        if ([string]$a.authorityId -match 'REPLACE|PLACEHOLDER|CHANGEME|TODO|EXAMPLE') { throw "$ctx.authorityId looks like a placeholder." }
        $i++
    }
    # Return the minified JSON to store verbatim (schema-validated).
    return ($list | ConvertTo-Json -Depth 20 -Compress)
}

# ===========================================================================
Write-Host "KoreNet Phase-0 runbook-executor bring-up" -ForegroundColor White
Write-Host "correlationId : $CorrelationId"
Write-Host "mode          : $(if ($Execute) { 'EXECUTE (changes WILL be made)' } else { 'PLAN ONLY (no changes)' })"
Write-Host "resourceGroup : $ResourceGroup   keyVault: $KeyVaultName   storage: $StorageAccountName"
Write-Host "namespace     : $Namespace   deployment: $Deployment"

Assert-Tool az
Assert-Tool kubectl

# --- Preflight: verify referenced files exist ------------------------------
Write-Step "Preflight — verifying committed artifacts"
foreach ($f in $BicepPath, $SpcPath, $DeploymentPath) {
    if (-not (Test-Path $f)) { throw "Missing required artifact: $f" }
    Write-Ok (Resolve-Path $f -Relative)
}

# --- Resolve executor principal (object) ID from client ID -----------------
Write-Step "Resolving executor Workload Identity principal ID from client ID $ExecutorClientId"
$ExecutorPrincipalId = (az ad sp show --id $ExecutorClientId --query id -o tsv 2>$null)
if ([string]::IsNullOrWhiteSpace($ExecutorPrincipalId)) {
    Write-Err "Could not resolve principal (object) ID for client $ExecutorClientId."
    Write-Err "Ensure you are 'az login'ed to tenant with directory read, or pass the object ID via the Bicep param directly."
    if ($Execute) { throw "Executor principal ID resolution failed." }
} else {
    Write-Ok "executorPrincipalId = $ExecutorPrincipalId"
}

# --- Validate operator-supplied governed inputs early ----------------------
$registryJson = $null
if ($TrustedAuthorityRegistryPath) {
    Write-Step "Validating trusted-authority registry: $TrustedAuthorityRegistryPath"
    $registryJson = Test-TrustedAuthorityRegistry -Path $TrustedAuthorityRegistryPath
    $count = (@($registryJson | ConvertFrom-Json)).Count
    Write-Ok "registry valid — $count authority entry/entries, public keys only"
}

# ---------------------------------------------------------------------------
# STEP 1 — Bicep: nonce table + Storage RBAC + non-exportable RSA receipt key
# ---------------------------------------------------------------------------
Write-Step "STEP 1 — Deploy infra/phase0-runbook-executor.bicep"
$deployName = "phase0-runbook-executor-$([DateTime]::UtcNow.ToString('yyyyMMddHHmmss'))"
if ($Execute) {
    if ([string]::IsNullOrWhiteSpace($ExecutorPrincipalId)) { throw "Cannot deploy Bicep without executorPrincipalId." }
    az deployment group create `
        --name $deployName `
        --resource-group $ResourceGroup `
        --template-file $BicepPath `
        --parameters storageAccountName=$StorageAccountName keyVaultName=$KeyVaultName executorPrincipalId=$ExecutorPrincipalId `
        --only-show-errors | Out-Null
    $receiptSigningKeyId = az deployment group show --name $deployName --resource-group $ResourceGroup --query properties.outputs.receiptSigningKeyId.value -o tsv
    if ([string]::IsNullOrWhiteSpace($receiptSigningKeyId)) { throw "Bicep did not return receiptSigningKeyId." }
    Write-Ok "RunbookApprovalNonces table + RBAC + RSA receipt key provisioned"
    Write-Ok "receiptSigningKeyId = $receiptSigningKeyId"
} else {
    Write-Plan "az deployment group create -g $ResourceGroup --template-file infra/phase0-runbook-executor.bicep"
    Write-Plan "  params: storageAccountName=$StorageAccountName keyVaultName=$KeyVaultName executorPrincipalId=<resolved>"
    Write-Plan "  -> creates table 'RunbookApprovalNonces', Storage Table Data Contributor + KV Crypto User RBAC, non-exportable RSA-3072 receipt key"
    $receiptSigningKeyId = '<bicep-output:receiptSigningKeyId>'
}

# ---------------------------------------------------------------------------
# STEP 2 — Populate governed Key Vault secrets (operator-supplied values only)
# ---------------------------------------------------------------------------
Write-Step "STEP 2 — Populate governed Key Vault secrets in $KeyVaultName"
if ($Execute) {
    if (-not $registryJson) { throw "-TrustedAuthorityRegistryPath is REQUIRED for -Execute (never fabricated)." }
    if ([string]::IsNullOrWhiteSpace($TeamsWebhookUrl)) { throw "-TeamsWebhookUrl is REQUIRED for -Execute." }
    if ($TeamsWebhookUrl -notmatch '^https://') { throw "-TeamsWebhookUrl must be an https URL." }

    # Store schema-validated registry (public keys only) + Teams webhook.
    $tmp = New-TemporaryFile
    try {
        Set-Content -Path $tmp -Value $registryJson -NoNewline -Encoding utf8
        az keyvault secret set --vault-name $KeyVaultName --name 'KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON' --file $tmp --only-show-errors | Out-Null
    } finally { Remove-Item $tmp -Force -ErrorAction SilentlyContinue }
    az keyvault secret set --vault-name $KeyVaultName --name 'TEAMS-WEBHOOK-URL' --value $TeamsWebhookUrl --only-show-errors | Out-Null
    Write-Ok "KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON set (schema-validated, public keys only)"
    Write-Ok "TEAMS-WEBHOOK-URL set"
} else {
    Write-Plan "az keyvault secret set -n KORENET-TRUSTED-AUTHORITY-REGISTRY-JSON  (from -TrustedAuthorityRegistryPath, schema-validated)"
    Write-Plan "az keyvault secret set -n TEAMS-WEBHOOK-URL                        (from -TeamsWebhookUrl)"
    Write-Plan "NOTE: both values are operator-supplied and never fabricated by this script."
}

# ---------------------------------------------------------------------------
# STEP 3 — Crypto ConfigMap carrying the (non-secret) receipt key URI
# ---------------------------------------------------------------------------
Write-Step "STEP 3 — ConfigMap $CryptoConfigMap (approval-receipt-key-id)"
if ($Execute) {
    kubectl create configmap $CryptoConfigMap -n $Namespace `
        --from-literal="approval-receipt-key-id=$receiptSigningKeyId" `
        --dry-run=client -o yaml | kubectl apply -f - | Out-Null
    Write-Ok "ConfigMap $CryptoConfigMap upserted with approval-receipt-key-id"
} else {
    Write-Plan "kubectl create configmap $CryptoConfigMap -n $Namespace --from-literal=approval-receipt-key-id=<receiptSigningKeyId> (apply)"
}

# ---------------------------------------------------------------------------
# STEP 4 — Apply the SecretProviderClass (CSI KV -> k8s secret sync)
# ---------------------------------------------------------------------------
Write-Step "STEP 4 — Apply SecretProviderClass runbook-executor-governance"
if ($Execute) {
    kubectl apply -f $SpcPath | Out-Null
    Write-Ok "SecretProviderClass applied"
    kubectl apply -f $BofaEdgeRbacPath | Out-Null
    Write-Ok "BofA Prologis edge RBAC applied"
} else {
    Write-Plan "kubectl apply -f deploy/k8s/mcp-runbook-executor/secretproviderclass.yaml"
    Write-Plan "kubectl apply -f deploy/k8s/mcp-runbook-executor/rbac-bofa-prologis-edge.yaml"
}

# ---------------------------------------------------------------------------
# STEP 5 — Apply deployment + (optional) image + gated rollout
# ---------------------------------------------------------------------------
Write-Step "STEP 5 — Apply deployment + roll out (CSI mount triggers KV->secret sync)"
if ($Execute) {
    Write-Host "   This rolls a WRITE-gated settlement-adjacent component." -ForegroundColor Yellow
    Write-Host "   To proceed, type EXACTLY:  $ConfirmPhrase" -ForegroundColor Yellow
    $answer = Read-Host "   confirmation"
    if ($answer -ne $ConfirmPhrase) {
        Write-Err "Confirmation phrase mismatch — aborting rollout (STEPS 1-4 already applied)."
        throw "Rollout not confirmed."
    }
    kubectl apply -f $DeploymentPath | Out-Null
    if ($Image) {
        kubectl set image "deployment/$Deployment" "$Deployment=$Image" -n $Namespace | Out-Null
        Write-Ok "image set -> $Image"
    }
    kubectl rollout status "deployment/$Deployment" -n $Namespace --timeout=180s
    Write-Ok "rollout complete"
} else {
    Write-Plan "kubectl apply -f deploy/k8s/mcp-runbook-executor/deployment.yaml"
    if ($Image) { Write-Plan "kubectl set image deployment/$Deployment $Deployment=$Image -n $Namespace" }
    Write-Plan "kubectl rollout status deployment/$Deployment -n $Namespace   (requires confirmation phrase at runtime)"
}

# ---------------------------------------------------------------------------
# STEP 6 — Post-verify
# ---------------------------------------------------------------------------
Write-Step "STEP 6 — Verify synced secrets + pod health"
if ($Execute) {
    kubectl get secret korenet-trusted-authorities runbook-executor-teams -n $Namespace | Out-Host
    kubectl get configmap $CryptoConfigMap -n $Namespace | Out-Host
    kubectl get pods -n $Namespace -l app=$Deployment -o wide | Out-Host
    Write-Ok "Bring-up sequence complete. Confirm 2/2 Running above before closing the change."
} else {
    Write-Plan "kubectl get secret korenet-trusted-authorities runbook-executor-teams -n $Namespace"
    Write-Plan "kubectl get pods -n $Namespace -l app=$Deployment -o wide  (expect 2/2 Running)"
    Write-Host "`nPLAN complete. Re-run with -Execute and the governed inputs to apply." -ForegroundColor White
}
