#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Dump in-cluster KIP PostgreSQL (kip-system/postgres-primary, DB korenet) and restore to korenetprog.

.DESCRIPTION
  Does not print passwords. Requires: kubectl, az, pg_dump/pg_restore (local or via postgres:16 pod).

.PARAMETER Context
  kubectl context (default: akskoreneet)

.PARAMETER TargetDatabase
  korenetprog database name (default: korenet [byte 0x9d] same as in-cluster; use korenet_fabric only after schema review)

.PARAMETER SourceNamespace
  default kip-system

.PARAMETER DryRun
  Print steps only.
#>
param(
    [string]$Context = "akskoreneet",
    [string]$TargetDatabase = "korenet",
    [string]$SourceNamespace = "kip-system",
    [string]$SourcePodLabel = "app=postgres,role=primary",
    [string]$SourceDb = "korenet",
    [string]$VaultName = "koreconfigsa",
    [string]$PgSecretName = "pg-connection-string",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$outDir = Join-Path $PSScriptRoot "..\..\deployments\sovereign_evidence\kip_pg_migration_$ts"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$dumpFile = Join-Path $outDir "kip_incluster_${SourceDb}.dump"

Write-Host "=== KIP in-cluster PG -> korenetprog migration ==="
Write-Host "Context: $Context  Target DB: $TargetDatabase  Evidence: $outDir"

kubectl config use-context $Context | Out-Null

$pod = kubectl get pods -n $SourceNamespace -l $SourcePodLabel -o jsonpath='{.items[0].metadata.name}' 2>$null
if (-not $pod) {
    Write-Warning "No postgres-primary pod in $SourceNamespace [byte 0x9d] nothing to migrate (may already be decommissioned)."
    exit 0
}
Write-Host "Source pod: $pod"

if ($DryRun) {
    Write-Host "[dry-run] kubectl exec -n $SourceNamespace $pod -- pg_dump -Fc -d $SourceDb > $dumpFile"
    Write-Host "[dry-run] pg_restore to korenetprog database $TargetDatabase using KV $VaultName/$PgSecretName"
    exit 0
}

Write-Host "Dumping in-cluster database $SourceDb ..."
$remote = "/tmp/kip_migrate_$ts.dump"
kubectl exec -n $SourceNamespace $pod -- pg_dump -Fc -d $SourceDb -f $remote
kubectl cp "${SourceNamespace}/${pod}:${remote}" $dumpFile
if (-not (Test-Path $dumpFile) -or (Get-Item $dumpFile).Length -lt 100) {
    throw "Dump failed or empty: $dumpFile"
}
Write-Host "Dump size: $((Get-Item $dumpFile).Length) bytes -> $dumpFile"

$az = "${env:ProgramFiles(x86)}\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
if (-not (Test-Path $az)) { $az = "az" }
$ado = & $az keyvault secret show --vault-name $VaultName --name $PgSecretName --query value -o tsv
if (-not $ado) { throw "Could not load $VaultName/$PgSecretName" }

# Parse ADO connection string (no logging of password)
$hostName = "korenetprog.postgres.database.azure.com"
$user = $env:KORENET_PG_USER
$pass = ""
foreach ($pair in $ado.Split(";")) {
    if ($pair -match "^Host=(.+)$" -or $pair -match "^Server=(.+)$") { $hostName = $Matches[1].Trim() }
    if ($pair -match "^Username=(.+)$" -or $pair -match "^User ID=(.+)$") { $user = $Matches[1].Trim() }
    if ($pair -match "^Password=(.+)$") { $pass = $Matches[1].Trim() }
}
if (-not $pass) { throw "No Password= found in $VaultName/$PgSecretName" }
if (-not $user) { throw "No Username= in connection string and KORENET_PG_USER env var unset (W26 — no hardcoded fallback)" }
$env:PGPASSWORD = $pass
$env:PGSSLMODE = "require"

Write-Host "Restoring to ${hostName} database ${TargetDatabase} ..."
pg_restore --verbose --no-owner --no-acl -h $hostName -U $user -d $TargetDatabase $dumpFile 2>&1 |
    Tee-Object -FilePath (Join-Path $outDir "pg_restore.log")
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue

Write-Host "Migration complete. Review log and row counts before decommission script."
Write-Host "Manifest: docs/infra/KIP_POSTGRES_CONSOLIDATION.md"
