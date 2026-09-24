#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Refresh teams-integration-bridge Endpoints from korenet/teams-integration pods.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$eps = kubectl get endpoints korenet-akskoreneet-teams-teams-integration -n korenet -o json | ConvertFrom-Json
$ips = @($eps.subsets[0].addresses | ForEach-Object { $_.ip })
if (-not $ips) { throw 'No teams-integration pod IPs found in korenet namespace' }

$addrYaml = ($ips | ForEach-Object { "      - ip: $_" }) -join "`n"
$manifest = @"
apiVersion: v1
kind: Endpoints
metadata:
  name: teams-integration-bridge
  namespace: default
  labels:
    app.kubernetes.io/name: teams-integration-bridge
subsets:
  - addresses:
$addrYaml
    ports:
      - name: http
        port: 8080
        protocol: TCP
"@

$manifest | kubectl apply -f -
kubectl patch ingress korenet-comms-teams -n default --type=json -p='[
  {"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"teams-integration-bridge"}
]' 2>$null | Out-Null

Write-Host "==> teams bridge synced ($($ips -join ', '))"
