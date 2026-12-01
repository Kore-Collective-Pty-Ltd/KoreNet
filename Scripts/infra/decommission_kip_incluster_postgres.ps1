#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Delete in-cluster KIP postgres-primary, pgbouncer, and PVCs after data is on korenetprog.

.PARAMETER Context
  kubectl context (default: akskoreneet)

.PARAMETER DryRun
  List resources only.

.PARAMETER InstructionId
  REQUIRED for the live path. Owner directive (SCRIPTS remediation): deletion
  and scale-down carry no implicit script authority — every target must be
  covered by an authenticated human instruction artifact at
  config/scale-control/instructions/<InstructionId>.json with action
  "decommission".
#>
param(
    [string]$Context = "akskoreneet",
    [string]$Namespace = "kip-system",
    [switch]$DryRun,
    [string]$InstructionId = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
. (Join-Path $RepoRoot "Scripts\lib\ScaleInstructionGate.ps1")

kubectl config use-context $Context | Out-Null

$resources = @(
    "deployment/pgbouncer",
    "deployment/postgres-primary",
    "service/pgbouncer",
    "service/postgres-primary",
    "configmap/pgbouncer-config",
    "configmap/postgres-config",
    "pvc/postgres-primary-data"
)

# PoC sidecar stacks (optional namespaces)
$poc = @(
    @{ ns = "kip-ull"; deploy = "ull" },
    @{ ns = "kip-korechain"; deploy = "korechain" }
)

if (-not $DryRun) {
    if ([string]::IsNullOrWhiteSpace($InstructionId)) {
        throw "Decommission requires -InstructionId referencing " +
              "config/scale-control/instructions/<id>.json (action: decommission)."
    }
    $instruction = Get-ScaleInstruction -InstructionId $InstructionId -RepoRoot $RepoRoot
    if ([string]$instruction.action -cne "decommission") {
        throw "Instruction $InstructionId action '$($instruction.action)' does not authorise 'decommission'."
    }
    # Fail-closed scope check BEFORE any mutation: every delete and every
    # scale-down target must be inside the instruction's target list.
    foreach ($r in $resources) {
        $kind, $name = $r -split "/", 2
        Assert-ScaleInstructionTarget -Instruction $instruction `
            -Kind $kind -Namespace $Namespace -Name $name
    }
    foreach ($p in $poc) {
        Assert-ScaleInstructionTarget -Instruction $instruction `
            -Kind "deployment" -Namespace $p.ns -Name $p.deploy -Replicas 0
    }
    Write-Host "Scale-control instruction $InstructionId verified for all targets." -ForegroundColor Green
}

Write-Host "=== Decommission in-cluster KIP PostgreSQL ($Namespace) ==="
foreach ($r in $resources) {
    if ($DryRun) {
        kubectl get -n $Namespace $r 2>$null
        continue
    }
    kubectl delete -n $Namespace $r --ignore-not-found --wait=false
}

foreach ($p in $poc) {
    if ($DryRun) {
        kubectl get deploy -n $p.ns $p.deploy 2>$null
        continue
    }
    Write-Host "Scaling down PoC deploy/$($p.deploy) in $($p.ns) (contains postgres sidecar) ..."
    kubectl scale deploy -n $p.ns $p.deploy --replicas=0 2>$null
}

Write-Host "Done. Apply kip/ull/ull-deployment.yaml if not already applied."
