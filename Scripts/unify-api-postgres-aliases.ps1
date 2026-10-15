#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Normalize KoreNet API/FastAPI PostgreSQL secret aliases without printing secrets.

.DESCRIPTION
  Copies the canonical postgres connection string bytes from a source key to all
  API/FastAPI aliases in the target namespace's korenet-secrets secret. This is
  intended to make .NET API and Python FastAPI read the same PostgreSQL database
  while preserving secret confidentiality.

  Default mode is read-only. Use -Apply with the exact confirmation phrase to
  patch Kubernetes secrets and optionally restart the affected API deployments.

.EXAMPLE
  ./Scripts/unify-api-postgres-aliases.ps1

.EXAMPLE
  ./Scripts/unify-api-postgres-aliases.ps1 -Apply -ConfirmationPhrase "CONFIRM API POSTGRES UNIFICATION"
#>

param(
  [string[]]$Namespaces = @("default", "korenet"),
  [string]$SecretName = "korenet-secrets",
  [string]$CanonicalKey = "postgres-connection-string",
  [string[]]$AliasKeys = @(
    "postgres-connection-string",
    "POSTGRES_CONNECTION_STRING",
    "KORENET_PG_CONNECTION_STRING",
    "ConnectionStrings__PostgresConnection",
    "DATABASE_CONNECTION_STRING",
    "database-connection-string"
  ),
  [switch]$Apply,
  [switch]$RestartDeployments,
  [string]$ConfirmationPhrase = ""
)

# RETIRED (PostgreSQL): pre-consolidation ops tool. KoreNetProd (Azure SQL) is authoritative.
throw "RETIRED: PostgreSQL-era tool - provenance only, cannot run."

 = "Stop"
$RequiredConfirmation = "CONFIRM API POSTGRES UNIFICATION"

function Get-Kubectl {
  $cmd = Get-Command kubectl -ErrorAction SilentlyContinue
  if (-not $cmd) { throw "kubectl executable not found on PATH" }
  return $cmd.Source
}

function ConvertTo-Base64JsonString {
  param([hashtable]$Data)
  $ordered = [ordered]@{}
  foreach ($key in ($Data.Keys | Sort-Object)) {
    $ordered[$key] = $Data[$key]
  }
  return ($ordered | ConvertTo-Json -Compress -Depth 4)
}

function Short-Hash {
  param([string]$Base64Value)
  if ([string]::IsNullOrWhiteSpace($Base64Value)) { return "<missing>" }
  $sha = [System.Security.Cryptography.SHA256]::Create()
  $bytes = [System.Convert]::FromBase64String($Base64Value)
  $hashBytes = $sha.ComputeHash($bytes)
  return ([System.BitConverter]::ToString($hashBytes).Replace("-", "").Substring(0, 12))
}

if ($Apply -and $ConfirmationPhrase -ne $RequiredConfirmation) {
  throw "Refusing to patch secrets. Re-run with -ConfirmationPhrase `"$RequiredConfirmation`"."
}

$kubectl = Get-Kubectl
$deploymentsByNamespace = @{
  default = @("korenet-api", "korenet-infrastructure-fastapi")
  korenet = @("korenet-akskoreneet-korenet-api")
}

foreach ($namespace in $Namespaces) {
  Write-Host "=== $namespace/$SecretName ==="
  $secretJson = & $kubectl get secret $SecretName -n $namespace -o json 2>$null
  if (-not $secretJson) {
    Write-Warning "Secret not found: $namespace/$SecretName"
    continue
  }

  $secret = $secretJson | ConvertFrom-Json
  $data = @{}
  foreach ($prop in $secret.data.PSObject.Properties) {
    $data[$prop.Name] = [string]$prop.Value
  }

  if (-not $data.ContainsKey($CanonicalKey) -or [string]::IsNullOrWhiteSpace($data[$CanonicalKey])) {
    throw "Canonical key '$CanonicalKey' missing from $namespace/$SecretName"
  }

  $canonical = $data[$CanonicalKey]
  $canonicalHash = Short-Hash $canonical
  Write-Host "canonical=$CanonicalKey hash=$canonicalHash"

  $changed = $false
  foreach ($alias in $AliasKeys) {
    $current = if ($data.ContainsKey($alias)) { $data[$alias] } else { "" }
    $currentHash = Short-Hash $current
    $status = if ($current -eq $canonical) { "OK" } else { "DRIFT" }
    Write-Host ("  {0,-38} {1,-5} hash={2}" -f $alias, $status, $currentHash)
    if ($Apply -and $current -ne $canonical) {
      $data[$alias] = $canonical
      $changed = $true
    }
  }

  if ($Apply -and $changed) {
    $patch = @{ data = $data } | ConvertTo-Json -Compress -Depth 4
    $tmp = [System.IO.Path]::GetTempFileName()
    try {
      Set-Content -Path $tmp -Value $patch -Encoding UTF8
      & $kubectl patch secret $SecretName -n $namespace --type merge --patch-file $tmp | Out-Host
      Write-Host "patched=$namespace/$SecretName"
    }
    finally {
      Remove-Item $tmp -ErrorAction SilentlyContinue
    }
  }
  elseif ($Apply) {
    Write-Host "patched=false reason=no-drift"
  }
}

if ($Apply -and $RestartDeployments) {
  foreach ($namespace in $Namespaces) {
    foreach ($deployment in ($deploymentsByNamespace[$namespace] | Where-Object { $_ })) {
      $exists = & $kubectl get deployment $deployment -n $namespace --ignore-not-found 2>$null
      if ($exists) {
        Write-Host "restarting=$namespace/$deployment"
        & $kubectl rollout restart deployment/$deployment -n $namespace | Out-Host
      }
    }
  }
}
