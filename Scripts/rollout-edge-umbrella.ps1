#!/usr/bin/env pwsh
# Fan out the corrected edge umbrella (registry fix) to all edge clusters.
# Skips the primary (akskoreneet), SA North (san-2, done), dead cluster, and -admin dupes.
param([switch]$WhatIf)

$ErrorActionPreference = 'Continue'
$chart = 'charts/korenet-umbrella'
$values = 'charts/korenet-umbrella/values.hydrated.yaml'

$exclude = @('akskoreneet','akskoreneet-san-2','akskorenet-sa')
$contexts = (kubectl config get-contexts -o name 2>$null) |
    Where-Object { $_ -and $_ -notmatch '-admin$' -and $_ -notin $exclude }

Write-Host "Edge targets: $($contexts.Count)" -ForegroundColor Cyan
$results = @()
foreach ($ctx in $contexts) {
    Write-Host "`n==> $ctx" -ForegroundColor Cyan
    # quick reachability + namespace check
    $ns = kubectl --context $ctx get ns korenet -o name 2>&1
    if ($ns -notmatch 'namespace/korenet') {
        Write-Host "  [skip] no korenet namespace (greenfield - needs bootstrap)" -ForegroundColor Yellow
        $results += [pscustomobject]@{ Context = $ctx; Status = 'skip-greenfield' }
        continue
    }
    if ($WhatIf) {
        $results += [pscustomobject]@{ Context = $ctx; Status = 'would-deploy' }
        continue
    }
    $out = helm --kube-context $ctx upgrade --install korenet-umbrella $chart -n korenet -f $values --timeout 3m 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  [ok] deployed" -ForegroundColor Green
        $results += [pscustomobject]@{ Context = $ctx; Status = 'ok' }
    } else {
        $msg = ($out | Out-String).Trim()
        $short = ($msg -split "`n" | Select-Object -Last 1)
        Write-Host "  [fail] $short" -ForegroundColor Red
        $results += [pscustomobject]@{ Context = $ctx; Status = "fail: $short" }
    }
}

Write-Host "`n=== EDGE FAN-OUT SUMMARY ===" -ForegroundColor Cyan
$results | Format-Table -AutoSize
$ok = @($results | Where-Object { $_.Status -eq 'ok' }).Count
$skip = @($results | Where-Object { $_.Status -like 'skip*' }).Count
$fail = @($results | Where-Object { $_.Status -like 'fail*' }).Count
Write-Host "ok=$ok skip=$skip fail=$fail total=$($results.Count)"
