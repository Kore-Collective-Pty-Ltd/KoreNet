$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:PATH"
$TAG = "20260704-bearerfix"
$ACR = "korenetsacr.azurecr.io"

$runs = az acr task list-runs --registry korenetsacr --top 30 -o json | ConvertFrom-Json
$built = $runs | Where-Object { $_.outputImages -and $_.outputImages[0].tag -eq $TAG -and $_.status -eq "Succeeded" }

Write-Host "=== Rolling out $($built.Count) bearerfix portals ==="
foreach ($r in $built) {
    $p   = $r.outputImages[0].repository
    $img = "$ACR/${p}:$TAG"
    $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $p + '","image":"' + $img + '"}]}}}}'
    $res = kubectl patch deployment $p -n default -p $patch 2>&1 | Select-Object -Last 1
    Write-Host "$res  [$p]"
}

Write-Host "`n=== Running builds ==="
$runs | Where-Object { $_.status -eq "Running" } | ForEach-Object { Write-Host "  $($_.runId) Running" }

Write-Host "`n=== Cluster health ==="
$broken = kubectl get deploy -n default -o json | ConvertFrom-Json | ForEach-Object { $_.items } | Where-Object { [int]$_.spec.replicas -gt 0 -and [int]$_.status.readyReplicas -lt [int]$_.spec.replicas }
if ($broken) { $broken | ForEach-Object { "DOWN $($_.metadata.name) $($_.status.readyReplicas)/$($_.spec.replicas)" } }
else { "ALL HEALTHY" }
