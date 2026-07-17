#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Delete in-cluster KIP postgres-primary, pgbouncer, and PVCs after data is on korenetprog.

.PARAMETER Context
  kubectl context (default: akskoreneet)

.PARAMETER DryRun
  List resources only.
#>
param(
    [string]$Context = "akskoreneet",
    [string]$Namespace = "kip-system",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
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

Write-Host "=== Decommission in-cluster KIP PostgreSQL ($Namespace) ==="
foreach ($r in $resources) {
    if ($DryRun) {
        kubectl get -n $Namespace $r 2>$null
        continue
    }
    kubectl delete -n $Namespace $r --ignore-not-found --wait=false
}

# PoC sidecar stacks (optional namespaces)
$poc = @(
    @{ ns = "kip-ull"; deploy = "ull" },
    @{ ns = "kip-korechain"; deploy = "korechain" }
)
foreach ($p in $poc) {
    if ($DryRun) {
        kubectl get deploy -n $p.ns $p.deploy 2>$null
        continue
    }
    Write-Host "Scaling down PoC deploy/$($p.deploy) in $($p.ns) (contains postgres sidecar) ..."
    kubectl scale deploy -n $p.ns $p.deploy --replicas=0 2>$null
}

Write-Host "Done. Apply kip/ull/ull-deployment.yaml if not already applied."
