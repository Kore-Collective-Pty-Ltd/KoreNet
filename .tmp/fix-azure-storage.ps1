$deploys = @("korenet-akskoreneet-monitoring","korenet-akskoreneet-gssc","korenet-akskoreneet-integrations","korenet-akskoreneet-network-token-service","itt-dashboard")

foreach ($d in $deploys) {
    $cname = kubectl get deploy $d -n korenet -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
    if ([string]::IsNullOrWhiteSpace($cname)) {
        Write-Host "SKIP (not found): $d"
        continue
    }
    $patchContent = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $cname + '","env":[{"name":"Azure__Storage__ConnectionString","valueFrom":{"secretKeyRef":{"name":"korenet-secrets","key":"Azure__Storage__ConnectionString"}}}]}]}}}}'
    $pf = "C:\Code\KoreNet\KoreNet\.tmp\azure-storage-patch-$d.json"
    Set-Content -Path $pf -Value $patchContent -Encoding UTF8
    $r = kubectl patch deploy $d -n korenet --type=strategic --patch-file $pf 2>&1
    if ($r -match "patched|configured") {
        Write-Host "OK: $d (container=$cname)"
    } else {
        Write-Host "FAIL: $d -> $r"
    }
}
Write-Host "Done."
