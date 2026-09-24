#!/usr/bin/env pwsh
# Progressive rollout: find all sp1 builds done in ACR and patch deployments
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:PATH"
$TAG = "20260703-sp1"
$ACR = "korenetsacr.azurecr.io"

$data = az acr task list-runs --registry korenetsacr --top 50 -o json | ConvertFrom-Json
$built = $data | Where-Object {
    $_.status -eq "Succeeded" -and
    $_.outputImages -and
    $_.outputImages.Count -gt 0 -and
    $_.outputImages[0].tag -eq $TAG
}
Write-Host "=== ACR builds done with tag $TAG : $($built.Count) ==="
foreach ($r in $built) {
    $portal = $r.outputImages[0].repository
    $img = "$ACR/${portal}:$TAG"
    $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $portal + '","image":"' + $img + '"}]}}}}'
    $result = kubectl patch deployment $portal -n default -p $patch 2>&1 | Select-Object -Last 1
    Write-Host "$result  [$portal -> $img]"
}

Write-Host "`n=== Queued/running builds ==="
$pending = $data | Where-Object { $_.status -in @("Running","Queued") }
$pending | ForEach-Object { Write-Host "  $($_.runId) $($_.status) $($_.outputImages[0].repository)" }

Write-Host "`n=== Failed ==="
$failed = $data | Where-Object { $_.status -eq "Failed" -and $_.outputImages -and $_.outputImages[0].tag -eq $TAG }
$failed | ForEach-Object { Write-Host "  FAIL $($_.runId) $($_.outputImages[0].repository)" }
