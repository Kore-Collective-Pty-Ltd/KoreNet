#Requires -Version 7.0
<#
.SYNOPSIS
  Remediate Sentinel + GBCC + KORS control-plane wiring end-to-end.
#>
param(
    [string]$DefaultNamespace = 'default',
    [string]$KorenetNamespace = 'korenet',
    [switch]$SkipRollout,
    [switch]$SkipBusProvision
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root
$CorrelationId = "GBCC-SENTINEL-CP-$(Get-Date -Format 'yyyyMMddHHmmss')"

function Write-Step([string]$Msg) { Write-Host "`n=== $Msg ===" -ForegroundColor Cyan }

Write-Step "1/7 - MCP bus + Teams Event Hub config"
if (Test-Path (Join-Path $Root 'Infrastructure/k8s/mcp/mcp-bus-wireup.yaml')) {
    kubectl apply -f (Join-Path $Root 'Infrastructure/k8s/mcp/mcp-bus-wireup.yaml') 2>$null
}
if (Test-Path (Join-Path $Root 'deploy/k8s/configmaps/teams-eventbus-channels.yaml')) {
    kubectl apply -f (Join-Path $Root 'deploy/k8s/configmaps/teams-eventbus-channels.yaml') 2>$null
}

Write-Step "2/7 - API ingress remediation"
if (Test-Path (Join-Path $Root 'Scripts/deploy-api-ingress-remediation.ps1')) {
    & (Join-Path $Root 'Scripts/deploy-api-ingress-remediation.ps1') -Root $Root -Namespace $DefaultNamespace
}

Write-Step "3/7 - Service Bus provision (best-effort)"
if (-not $SkipBusProvision -and (Test-Path (Join-Path $Root 'Scripts/provision_mcp_bus_wireup.py'))) {
    python (Join-Path $Root 'Scripts/provision_mcp_bus_wireup.py') 2>$null
}

Write-Step "4/7 - Sentinel readiness repair"
& (Join-Path $Root 'Scripts/repair_and_probe_sentinel_readiness.ps1') -Namespace $DefaultNamespace -SkipRollout:$SkipRollout

Write-Step "5/7 - Sentinel worker GBCC escalation env"
$workerDeploy = 'korenet-akskoreneet-sentinel-worker'
if (-not (kubectl get deploy $workerDeploy -n $KorenetNamespace 2>$null)) {
    $workerDeploy = 'sentinel-worker'
}
$patch = Join-Path $Root '_cluster_patches/sentinel-worker-gbcc-escalation-env.json'
if ((kubectl get deploy $workerDeploy -n $KorenetNamespace 2>$null) -and (Test-Path $patch)) {
    kubectl patch deployment/$workerDeploy -n $KorenetNamespace --type=json --patch-file $patch 2>$null | Out-Null
    kubectl set env deployment/$workerDeploy -n $KorenetNamespace `
        SENTINEL_MODE=AUTONOMOUS VISIBILITY_WATCHDOG_ENABLED=true GBCC_MODE=AGGRESSIVE EVENTGRID_ENABLED=true 2>$null | Out-Null
    if (-not $SkipRollout) {
        kubectl rollout restart deployment/$workerDeploy -n $KorenetNamespace | Out-Null
        kubectl rollout status deployment/$workerDeploy -n $KorenetNamespace --timeout=420s
    }
}

Write-Step "6/7 - .NET API bridge + GBCC TOEB arm"
$bridge = Join-Path $Root 'deploy/k8s/api/korenet-api-dotnet-externalname-bridge.yaml'
if (Test-Path $bridge) {
    kubectl apply -f $bridge
}

$apiPod = kubectl get pods -n $KorenetNamespace -l app.kubernetes.io/name=korenet-api -o jsonpath='{.items[0].metadata.name}' 2>$null
if (-not $apiPod) {
    $match = kubectl get pods -n $KorenetNamespace 2>$null | Select-String 'korenet-api' | Select-Object -First 1
    if ($match) { $apiPod = $match.ToString().Split()[0] }
}
if ($apiPod) {
    $gbccBody = @{
        requestId = $CorrelationId
        requestedBy = 'gbcc-sentinel-control-plane-repair'
        scope = 'GLOBAL'
        enableTOEB = $true
        enableFPA = $true
        enableDVM = $true
        enableSentinelAuthority = $true
    } | ConvertTo-Json -Compress

    kubectl exec -n $KorenetNamespace $apiPod -c korenet-api -- curl -sS -m 20 -X POST `
        'http://127.0.0.1:8080/api/gbcc/authority/activate' `
        -H 'Content-Type: application/json' `
        -H "X-Correlation-Id: $CorrelationId" `
        -d $gbccBody 2>$null | Write-Host

    kubectl exec -n $KorenetNamespace $apiPod -c korenet-api -- curl -sS -m 20 -X POST `
        'http://127.0.0.1:8080/api/v1/visibility/global-lift-blanket' `
        -H 'Content-Type: application/json' `
        -H "X-Correlation-Id: $CorrelationId" `
        -d '{"koreId":"","uetr":"","requestedBy":"gbcc-control-plane"}' 2>$null | Write-Host

    kubectl exec -n $KorenetNamespace $apiPod -c korenet-api -- curl -sS -m 20 -X POST `
        'http://127.0.0.1:8080/api/v1/visibility/promote-portal' `
        -H 'Content-Type: application/json' `
        -H "X-Correlation-Id: $CorrelationId" `
        -d '{"koreId":"","uetr":"","requestedBy":"gbcc-control-plane"}' 2>$null | Write-Host

    kubectl exec -n $KorenetNamespace $apiPod -c korenet-api -- curl -sS -m 20 -X POST `
        'http://127.0.0.1:8080/api/gbcc/authority/toeb/restart' `
        -H 'Content-Type: application/json' `
        -H "X-Correlation-Id: $CorrelationId" `
        -d '{"requestedBy":"gbcc-control-plane"}' 2>$null | Write-Host
}

Write-Step "7/7 - Teams integration + control-plane probes"
if (kubectl get deploy teams-integration -n $DefaultNamespace 2>$null) {
    kubectl set env deployment/teams-integration -n $DefaultNamespace `
        Teams__ServiceBus__EventsTopic=korenet-teams-events EVENTGRID_ENABLED=true 2>$null | Out-Null
    if (-not $SkipRollout) {
        kubectl rollout restart deployment/teams-integration -n $DefaultNamespace | Out-Null
        kubectl rollout status deployment/teams-integration -n $DefaultNamespace --timeout=420s
    }
}

$probeScript = @'
echo "=== GBCC/Sentinel/KORS control-plane probes ==="
for u in \
  http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/health \
  http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/api/gbcc/authority/status \
  http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/api/v1/fleet/governance/agents \
  http://korenet-akskoreneet-korenet-api.korenet.svc.cluster.local:8080/api/v1/kors/health \
  http://sentinel-live-monitor.default.svc.cluster.local/health/live \
  http://korenet-sentinel.default.svc.cluster.local/health \
  http://korenet-api-dotnet-bridge.default.svc.cluster.local:8080/health; do
  code=$(curl -sS -m 10 -o /tmp/cpprobe -w "%{http_code}" "$u" || echo 000)
  echo "$u -> $code"
done
'@

$probePod = kubectl get pods -n $DefaultNamespace -l app=korenet-api -o jsonpath='{.items[0].metadata.name}' 2>$null
if ($probePod) {
    kubectl exec -n $DefaultNamespace $probePod -- sh -c $probeScript 2>$null
} else {
    kubectl run gbcc-cp-probe --rm -i --restart=Never --image=curlimages/curl:latest -n $DefaultNamespace -- sh -c $probeScript 2>$null
}

Write-Host "`nControl-plane repair complete. CorrelationId: $CorrelationId" -ForegroundColor Green
