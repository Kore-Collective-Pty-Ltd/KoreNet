#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Refresh korenet-sentinel-enforce Endpoints from the live korenet release service.
.DESCRIPTION
    default/korenet-sentinel-enforce ingress uses a ClusterIP + manual Endpoints bridge
    because nginx ingress does not reliably proxy ExternalName backends. This script
    resolves the current ClusterIP for the Helm release service in korenet and applies
    the Endpoints object in default.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$upstreamServices = @(
    'korenet-akskoreneet-sentinel-enforce',
    'korenet-sentinel-enforce'
)

$clusterIp = $null
foreach ($name in $upstreamServices) {
    $clusterIp = kubectl get svc $name -n korenet -o jsonpath='{.spec.clusterIP}' 2>$null
    if ($clusterIp -and $clusterIp -ne 'None') {
        Write-Host "==> upstream service: korenet/$name -> $clusterIp"
        break
    }
}

if (-not $clusterIp) {
    throw 'No sentinel-enforce ClusterIP found in korenet namespace (expected korenet-akskoreneet-sentinel-enforce or korenet-sentinel-enforce)'
}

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
      - ip: $clusterIp
    ports:
      - name: http
        port: 80
        protocol: TCP
      - name: grpc
        port: 50051
        protocol: TCP
"@

$manifest | kubectl apply -f -
Write-Host '==> sentinel-enforce bridge synced; verify:'
Write-Host '    curl -sk https://sentinel-enforce.korenet.cloud/health'
