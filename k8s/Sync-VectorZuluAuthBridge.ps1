#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Point korenet-auth-bridge Endpoints at the live default/korenet-auth pod.
.DESCRIPTION
    auth.korenet.cloud ingress (korenet namespace) uses korenet-auth-bridge.
    This script resolves the current korenet-auth pod IP and patches Endpoints.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$podIp = kubectl get pod -n default -l app.kubernetes.io/name=auth `
    -o jsonpath='{.items[0].status.podIP}' 2>$null
if (-not $podIp) { throw 'No korenet-auth pod found in default namespace' }

Write-Host "==> korenet-auth pod IP: $podIp"

$manifest = @"
apiVersion: v1
kind: Endpoints
metadata:
  name: korenet-auth-bridge
  namespace: korenet
  labels:
    app.kubernetes.io/name: auth-bridge
    korenet.cloud/component: oauth-bridge
subsets:
  - addresses:
      - ip: $podIp
    ports:
      - name: http
        port: 8080
        protocol: TCP
"@

$manifest | kubectl apply -f -

kubectl patch ingress korenet-akskoreneet-auth -n korenet --type=json `
    -p='[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"korenet-auth-bridge"}]' `
    2>&1 | Out-Null

Write-Host '==> auth bridge synced; verify:'
Write-Host '    curl -sk https://auth.korenet.cloud/health'
Write-Host '    curl -sk https://auth.korenet.cloud/.well-known/jwks.json'
