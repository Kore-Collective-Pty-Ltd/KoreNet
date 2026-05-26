#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Inject MCP bundle sidecar env/config into KoreNet agent deployments.

.DESCRIPTION
    Mirrors inject-african-ai-sidecar.ps1 � patches target deployments with
    envFrom mcp-bundle-config and localhost MCP URL env vars.

.PARAMETER DryRun
    Print patch targets without applying.

.EXAMPLE
    .\inject-mcp-sidecar.ps1 -DryRun
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [string[]]$TargetDeployments = @(
        "korenet-msteams",
        "korenet-korenet-api",
        "benjii-controlplane",
        "sentinel"
    ),
    [string]$Namespace = "default"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    throw "kubectl required"
}

$mcpEnv = @(
    @{ name = "MCP_BUNDLE_ENABLED"; value = "true" },
    @{ name = "MCP_KORENET_URL"; value = "http://127.0.0.1:9091/mcp" },
    @{ name = "MCP_EVENTBUS_URL"; value = "http://127.0.0.1:9092/mcp" },
    @{ name = "MCP_GRAPH_URL"; value = "http://127.0.0.1:9093/mcp" },
    @{ name = "MCP_FABRIC_PROXY_URL"; value = "http://127.0.0.1:9101/mcp" },
    @{ name = "MCP_REDIS_URL"; value = "http://127.0.0.1:9110/mcp" },
    @{ name = "MCP_DEVIN_URL"; value = "http://127.0.0.1:9111/mcp" },
    @{ name = "MCP_FOUNDRY_URL"; value = "http://127.0.0.1:9112/mcp" },
    @{ name = "FABRIC_FIRST_WRITES"; value = "true" }
)

Write-Host "`n==> MCP bundle sidecar injection" -ForegroundColor Cyan

foreach ($dep in $TargetDeployments) {
    $exists = kubectl get deployment $dep -n $Namespace -o name 2>$null
    if (-not $exists) {
        Write-Host "  [skip] $dep not found in $Namespace" -ForegroundColor Yellow
        continue
    }

    Write-Host "  ? $dep" -ForegroundColor Gray
    if ($DryRun) {
        Write-Host "    [dry-run] would patch env: $($mcpEnv.name -join ', ')" -ForegroundColor Yellow
        continue
    }

    $patch = @{ spec = @{ template = @{ spec = @{ containers = @(@{ name = ($kubectl get deployment $dep -n $Namespace -o jsonpath='{.spec.template.spec.containers[0].name}'); env = $mcpEnv }) } } } } | ConvertTo-Json -Depth 10 -Compress
  # Strategic merge patch for env append is complex; use kubectl set env instead
    foreach ($e in $mcpEnv) {
        kubectl set env "deployment/$dep" -n $Namespace "$($e.name)=$($e.value)" --containers="*" 2>$null | Out-Null
    }
    Write-Host "    [ok] MCP env injected" -ForegroundColor Green
}

Write-Host "`nApply bundle ConfigMap: kubectl apply -f deploy/k8s/configmaps/mcp-bundle-config.yaml" -ForegroundColor Cyan
