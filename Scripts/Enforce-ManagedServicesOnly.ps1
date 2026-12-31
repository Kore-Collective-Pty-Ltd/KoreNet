#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Enforces the managed-service-only posture; legacy in-cluster workloads remain cleanup targets.

.DESCRIPTION
    Removes in-cluster Redis, PostgreSQL, and RabbitMQ workloads from Kubernetes.
    The authoritative persistence target is Azure SQL (KoreNetProd).
    Does not modify Azure managed resources.
#>
[CmdletBinding()]
param(
    [string[]]$Namespaces = @('korenet', 'korenet-database', 'default', 'korenet-prod'),
    [switch]$WhatIf
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Continue'

$labels = @('redis', 'postgresql', 'rabbitmq')

Write-Host "Managed-services-only enforcement (legacy in-cluster workload cleanup)" -ForegroundColor Cyan
Write-Host "  Redis:      korenet-redis.redis.cache.windows.net:6380"
Write-Host "  Persistence: Azure SQL (KoreNetProd; approved Key Vault binding)"
Write-Host "  Messaging:  korenet-servicebus.servicebus.windows.net (Azure Service Bus)`n"

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    Write-Warning "kubectl not found - skipping cluster cleanup"
    exit 1
}

foreach ($ns in $Namespaces) {
    if (-not (kubectl get namespace $ns --ignore-not-found -o name 2>$null)) { continue }

    foreach ($app in $labels) {
        foreach ($kind in @('deployment', 'statefulset', 'service', 'pvc')) {
            $items = kubectl get $kind -n $ns -l "app=$app" -o name 2>$null
            foreach ($item in @($items)) {
                if (-not $item) { continue }
                if ($WhatIf) { Write-Host "[WhatIf] Would delete $item in $ns" }
                else {
                    Write-Host "Deleting $item in $ns" -ForegroundColor Yellow
                    kubectl delete $item -n $ns --ignore-not-found 2>&1 | Out-Null
                }
            }
        }
    }

    foreach ($pattern in @('redis', 'rabbitmq', 'postgresql', 'postgres')) {
        $sts = kubectl get statefulset -n $ns -o name 2>$null | Select-String -Pattern $pattern
        foreach ($s in $sts) {
            if ($s -match 'argocd-redis') { continue }
            if ($WhatIf) { Write-Host "[WhatIf] Would delete $s in $ns" }
            else { kubectl delete $s -n $ns --ignore-not-found 2>&1 | Out-Null }
        }
    }
}

Write-Host "`nDone. Apps must use Key Vault secrets for managed endpoints only." -ForegroundColor Green
