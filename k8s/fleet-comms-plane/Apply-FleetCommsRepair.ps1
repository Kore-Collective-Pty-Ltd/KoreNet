<#
.SYNOPSIS
  Repairs fleet communications plane: bond Service Bus secret, static tabs, workload identity, bond env.

.DESCRIPTION
  Helm charts (korenet-api, korenet-msteams, koreorchestrator) are the source of truth for bond env vars.
  This script patches the bond secret key, applies fleet-comms-plane manifests, and optionally adds bond
  env only when missing (never blind-append). Safe to re-run.

  Requires: az login, kubectl context akskoreneet

.PARAMETER SkipBondEnvPatch
  Skip bond env patching. Use after helm upgrade when charts already define bond env.

.PARAMETER RemoveDuplicateBondEnv
  Remove duplicate bond env entries left by an older version of this script.

.EXAMPLE
  # After Helm already defines bond env
  .\Apply-FleetCommsRepair.ps1 -SkipBondEnvPatch

.EXAMPLE
  # Pre-Helm or missing bond env (safe to re-run)
  .\Apply-FleetCommsRepair.ps1

.EXAMPLE
  # Clean up duplicates from an old script version
  .\Apply-FleetCommsRepair.ps1 -RemoveDuplicateBondEnv
#>
param(
    [string]$ResourceGroup = "korenetprod",
    [string]$BondNamespace = "korenet-bond-servicebus",
    [string]$SecretName = "korenet-secrets",
    [string]$SecretNamespace = "korenet",
    [switch]$SkipBondEnvPatch,
    [switch]$RemoveDuplicateBondEnv
)

$ErrorActionPreference = "Stop"

$BondSecretRef = @{
    name = $SecretName
    key  = "azure-servicebus-bond-connection-string"
    optional = $true
}

function Get-DeploymentEnvNames {
    param(
        [string]$Namespace,
        [string]$Name,
        [int]$ContainerIndex = 0
    )
    $json = kubectl get deployment $Name -n $Namespace -o json 2>$null | ConvertFrom-Json
    if (-not $json) { return @() }
    $env = $json.spec.template.spec.containers[$ContainerIndex].env
    if (-not $env) { return @() }
    return @($env | ForEach-Object { $_.name })
}

function Remove-DuplicateDeploymentEnv {
    param(
        [string]$Namespace,
        [string]$Name,
        [string[]]$NamesToDedupe,
        [int]$ContainerIndex = 0
    )
    $json = kubectl get deployment $Name -n $Namespace -o json | ConvertFrom-Json
    $envList = [System.Collections.Generic.List[object]]@($json.spec.template.spec.containers[$ContainerIndex].env)
    if ($envList.Count -eq 0) { return $false }

    $seen = @{}
    $deduped = [System.Collections.Generic.List[object]]@()
    $removed = 0
    foreach ($entry in $envList) {
        $isTarget = $NamesToDedupe -contains $entry.name
        if ($isTarget -and $seen.ContainsKey($entry.name)) {
            $removed++
            continue
        }
        if ($isTarget) { $seen[$entry.name] = $true }
        $deduped.Add($entry)
    }
    if ($removed -eq 0) { return $false }

    $json.spec.template.spec.containers[$ContainerIndex].env = $deduped.ToArray()
    $json.metadata.annotations.PSObject.Properties.Remove('kubectl.kubernetes.io/last-applied-configuration') | Out-Null
    $json.metadata.managedFields = $null
    $json | ConvertTo-Json -Depth 32 -Compress | kubectl apply -f - | Out-Null
    Write-Host "  [DEDUPE] $Namespace/$Name removed $removed duplicate bond env entr$(if ($removed -eq 1) {'y'} else {'ies'})" -ForegroundColor Yellow
    return $true
}

function Set-DeploymentBondEnvIfMissing {
    param(
        [string]$Namespace,
        [string]$Name,
        [object[]]$DesiredVars,
        [int]$ContainerIndex = 0
    )
    $existing = Get-DeploymentEnvNames -Namespace $Namespace -Name $Name -ContainerIndex $ContainerIndex
    $missing = @()
    foreach ($var in $DesiredVars) {
        if ($existing -notcontains $var.name) {
            $missing += $var
        }
    }

    if ($missing.Count -eq 0) {
        Write-Host "  [SKIP] $Namespace/$Name bond env already present (Helm or prior repair)" -ForegroundColor DarkGray
        return
    }

    $patchOps = foreach ($var in $missing) {
        @{ op = "add"; path = "/spec/template/spec/containers/$ContainerIndex/env/-"; value = $var }
    }
    $patchJson = $patchOps | ConvertTo-Json -Compress -Depth 10
    kubectl patch deployment $Name -n $Namespace --type=json -p $patchJson | Out-Null
    $added = ($missing | ForEach-Object { $_.name }) -join ", "
    Write-Host "  [ADD] $Namespace/$Name -> $added" -ForegroundColor Green
}

# Standard bond env for .NET services using ServiceBusEventPublisher configuration keys
$ApiBondEnvVars = @(
    @{ name = "Events__ServiceBus__BondConnectionString"; valueFrom = @{ secretKeyRef = $BondSecretRef } }
    @{ name = "AZURE_SERVICEBUS_BOND_CONNECTION_STRING"; valueFrom = @{ secretKeyRef = $BondSecretRef } }
)

$BondEnvTargets = @(
    @{ ns = "default"; name = "korenet-api"; vars = $ApiBondEnvVars; helmManaged = $true }
    @{ ns = "korenet"; name = "korenet-akskoreneet-koreorchestrator"; vars = $ApiBondEnvVars; helmManaged = $true }
    @{ ns = "default"; name = "korenet-korenet-msteams"; vars = $ApiBondEnvVars; helmManaged = $true; msteamsChart = $true }
    @{ ns = "korenet"; name = "korenet-akskoreneet-korenet-msteams"; vars = $ApiBondEnvVars; helmManaged = $true; msteamsChart = $true }
)

Write-Host "=== Fetch bond Service Bus connection string ==="
$keys = az servicebus namespace authorization-rule keys list `
    -g $ResourceGroup --namespace-name $BondNamespace -n RootManageSharedAccessKey -o json | ConvertFrom-Json
$bondCs = $keys.primaryConnectionString
if (-not $bondCs) { throw "Could not read bond namespace connection string" }

Write-Host "=== Patch secret $SecretName (bond key only, merge) ==="
$bondB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($bondCs))
$secretPatchFile = Join-Path $env:TEMP "korenet-bond-secret-patch.json"
@{ data = @{ "azure-servicebus-bond-connection-string" = $bondB64 } } | ConvertTo-Json -Compress | Set-Content -Path $secretPatchFile -Encoding Ascii
kubectl patch secret $SecretName -n $SecretNamespace --type merge --patch-file $secretPatchFile

kubectl get secret $SecretName -n default 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    kubectl patch secret $SecretName -n default --type merge --patch-file $secretPatchFile
}
Remove-Item -Path $secretPatchFile -Force -ErrorAction SilentlyContinue

Write-Host "=== Apply k8s fleet-comms-plane manifests ==="
kubectl apply -f "$PSScriptRoot\teams-static-tabs.yaml"
kubectl apply -f "$PSScriptRoot\fleet-workload-identity.yaml"
kubectl patch deployment korenet-api -n default --patch-file "$PSScriptRoot\korenet-api-static-tabs-mount.yaml"

if (-not $SkipBondEnvPatch) {
    Write-Host "=== Bond env (idempotent: add only if missing) ==="
    $dedupeNames = @(
        "Events__ServiceBus__BondConnectionString",
        "AZURE_SERVICEBUS_BOND_CONNECTION_STRING",
        "AzureServiceBus__BondConnectionString"
    )

    foreach ($target in $BondEnvTargets) {
        if ($RemoveDuplicateBondEnv) {
            Remove-DuplicateDeploymentEnv -Namespace $target.ns -Name $target.name -NamesToDedupe $dedupeNames | Out-Null
        }

        if ($target.msteamsChart) {
            $existing = Get-DeploymentEnvNames -Namespace $target.ns -Name $target.name
            # Helm korenet-msteams chart adds chart-specific keys; do not append API-style bond vars on top.
            if (($existing -contains 'AzureServiceBus__BondConnectionString') -or
                ($existing -contains 'SERVICE_BUS_BOND_NAMESPACE')) {
                Write-Host "  [SKIP] $($target.ns)/$($target.name) Helm msteams bond env present" -ForegroundColor DarkGray
                continue
            }
        }

        Set-DeploymentBondEnvIfMissing -Namespace $target.ns -Name $target.name -DesiredVars $target.vars
    }
} else {
    Write-Host "=== Skipping bond env patch (-SkipBondEnvPatch); use Helm as source of truth ===" -ForegroundColor DarkGray
}

Write-Host "=== Workload identity service accounts (merge patch) ==="
$patchDir = Join-Path $PSScriptRoot "patches"
kubectl patch deployment korenet-akskoreneet-koreorchestrator -n korenet --type=strategic --patch-file (Join-Path $patchDir "orchestrator-sa.json") 2>$null
kubectl patch deployment korenet-akskoreneet-korenet-msteams -n korenet --type=strategic --patch-file (Join-Path $patchDir "msteams-sa.json") 2>$null

Write-Host "=== Rollout (bond env changes only when vars were added) ==="
kubectl rollout restart deployment/korenet-api -n default
kubectl rollout restart deployment/korenet-akskoreneet-koreorchestrator -n korenet
kubectl rollout restart deployment/korenet-akskoreneet-korenet-msteams -n korenet
kubectl rollout status deployment/teams-static-tabs -n default --timeout=120s

Write-Host "=== Done ==="
Write-Host "Helm owns bond env long-term. Re-run this script safely; it will not duplicate bond env vars."
