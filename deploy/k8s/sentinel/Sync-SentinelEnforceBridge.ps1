#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Refresh korenet-sentinel-enforce Endpoints from live korenet enforce pod IPs.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$upstreamServices = @(
    'korenet-akskoreneet-sentinel-enforce',
    'korenet-sentinel-enforce'
)

$endpointJson = $null
foreach ($name in $upstreamServices) {
    $endpointJson = kubectl get endpoints $name -n korenet -o json 2>$null
    if ($LASTEXITCODE -eq 0) { break }
}

if (-not $endpointJson) {
    throw 'No sentinel-enforce Endpoints found in korenet namespace'
}

$endpoints = $endpointJson | ConvertFrom-Json
$addresses = @($endpoints.subsets | ForEach-Object { $_.addresses } | ForEach-Object { $_ })
$ports = @($endpoints.subsets[0].ports)

if ($addresses.Count -eq 0) {
    throw 'korenet sentinel-enforce Endpoints have no ready pod addresses'
}

Write-Host "==> syncing $($addresses.Count) upstream pod(s) from korenet/$($endpoints.metadata.name)"

$addressYaml = ($addresses | ForEach-Object { "      - ip: $($_.ip)" }) -join "`n"
$portYaml = ($ports | ForEach-Object { "      - name: $($_.name)`n        port: $($_.port)`n        protocol: TCP" }) -join "`n"

$manifest = @"
apiVersion: v1
kind: Endpoints
metadata:
  name: korenet-sentinel-enforce
  namespace: default
  labels:
    app.kubernetes.io/name: sentinel-enforce
    app.kubernetes.io/component: enforce-bridge
subsets:
  - addresses:
$addressYaml
    ports:
$portYaml
"@

$manifest | kubectl apply -f -
Write-Host '==> sentinel-enforce bridge synced'
