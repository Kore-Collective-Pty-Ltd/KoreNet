<#
.SYNOPSIS
  Roll a built real image onto a de-spoofed KoreNet deployment and verify it.

.DESCRIPTION
  Saves a rollback snapshot, sets the image, waits for the rollout, then proves the
  container is running the real application rather than the netcat fake-health
  responder that the spoofed image used as its entrypoint.

  Verification is the point: a Ready pod is NOT evidence of a real service, because
  the spoof image answered health checks on purpose.

.EXAMPLE
  ./_deploy_service.ps1 -Namespace default -Deployment korenet-cardtokenvault -ImageName cardtokenvault
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Namespace,
    [Parameter(Mandatory)][string]$Deployment,
    [Parameter(Mandatory)][string]$ImageName,
    [string]$Tag = 'real-c3c2e6419446',
    [string]$Registry = 'korenetsacr.azurecr.io',
    [string]$Context = 'akskoreneet',
    [int]$WaitSeconds = 110
)

$ErrorActionPreference = 'Continue'
$k = @('--context', $Context, '-n', $Namespace)

$container = (& kubectl @k get deploy $Deployment -o jsonpath='{.spec.template.spec.containers[0].name}' 2>$null)
if (-not $container) {
    Write-Host "  FAIL: deployment $Namespace/$Deployment not found"
    exit 2
}

$rollback = Join-Path $env:TEMP "rb_$($Namespace)_$($Deployment).json"
& kubectl @k get deploy $Deployment -o json 2>$null | Out-File $rollback -Encoding utf8

Write-Host "== $Namespace/$Deployment (container: $container)"
Write-Host "   rollback: $rollback"

& kubectl @k set image "deploy/$Deployment" "$container=$Registry/korenet/${ImageName}:${Tag}" 2>&1 |
    ForEach-Object { "   $_" }

# A placeholder command/args override (the honest 503 "not_implemented" responder,
# or the netcat fake-health responder) replaces the image entrypoint, so the real
# application would never start even once the correct image is in place.
$spec = & kubectl @k get deploy $Deployment -o json 2>$null | ConvertFrom-Json
$c0 = $spec.spec.template.spec.containers[0]
if ($c0.command) {
    $ops = @('{"op":"remove","path":"/spec/template/spec/containers/0/command"}')
    if ($c0.args) {
        $ops += '{"op":"remove","path":"/spec/template/spec/containers/0/args"}'
    }
    Write-Host '   removing placeholder command override'
    & kubectl @k patch deploy $Deployment --type=json -p "[$($ops -join ',')]" 2>&1 |
        ForEach-Object { "   $_" }
}

Start-Sleep -Seconds $WaitSeconds

$json = & kubectl @k get deploy $Deployment -o json 2>$null | ConvertFrom-Json
$ready = [int]$json.status.readyReplicas
$want = [int]$json.spec.replicas
Write-Host "   ready=$ready/$want updated=$($json.status.updatedReplicas)"

# Find a running pod belonging to the new ReplicaSet and prove what it executes.
$pods = & kubectl @k get pods -l "app=$Deployment" --no-headers 2>$null
if (-not $pods) {
    $pods = (& kubectl @k get pods --no-headers 2>$null |
        Where-Object { $_ -match [regex]::Escape($Deployment) })
}

$running = $pods | Where-Object { $_ -match 'Running' } | Select-Object -First 1
if (-not $running) {
    Write-Host '   NOT VERIFIED: no running pod'
    $pods | Select-Object -First 5 | ForEach-Object { "   $($_ -replace '\s+', ' ')" }
    exit 3
}

$pod = ($running -split '\s+')[0]
$args = (& kubectl @k exec $pod -- ps -eo args 2>$null) -join ' '

if ($args -match 'dotnet\s+(\S+\.dll)') {
    Write-Host "   VERIFIED REAL: $($Matches[1])"
} elseif ($args -match 'KoreNet v77\.7\.7 service starting') {
    Write-Host "   STILL SPOOFED: $pod runs the netcat fake-health responder"
    exit 4
} elseif ($args -match 'not_implemented') {
    Write-Host "   STILL PLACEHOLDER: $pod runs the 503 not_implemented responder"
    exit 4
} elseif ($args -match '\bnode\s+(\S+\.js)') {
    Write-Host "   VERIFIED REAL: node $($Matches[1])"
} elseif ($args -match '\bpython3?\s+(\S+\.py)' -or $args -match 'uvicorn\s+(\S+)') {
    Write-Host "   VERIFIED REAL: $($Matches[1])"
} else {
    Write-Host '   entrypoint (review):'
    ($args -split '\s{2,}') | Select-Object -First 3 | ForEach-Object { "     $_" }
}

if ($ready -lt $want) {
    Write-Host '   WARNING: not all replicas ready - check logs for missing config'
    & kubectl @k logs $pod --tail=15 2>&1 |
        Select-String -Pattern 'Exception|required|not configured|Unhandled' |
        Select-Object -First 4 | ForEach-Object { "     $($_.Line.Trim())" }
    exit 5
}

exit 0
