Write-Host "=== Removing liveness/readiness probes from korenet namespace ==="
$ns = "korenet"
$rawJson = kubectl get deployments -n $ns -o json
$deps = ($rawJson | ConvertFrom-Json).items
$total = $deps.Count
Write-Host "Total deployments: $total"

$fixed = 0
$skipped = 0
$failed = 0

# Temp patch file — we overwrite it per deployment
$patchFile = "C:\Code\KoreNet\KoreNet\.tmp\probe-strategic-tmp.json"

foreach ($dep in $deps) {
    $name = $dep.metadata.name
    $c = $dep.spec.template.spec.containers[0]
    $hasLiveness = $c.livenessProbe -ne $null
    $hasReadiness = $c.readinessProbe -ne $null

    if (-not $hasLiveness -and -not $hasReadiness) {
        $skipped++
        continue
    }

    # Use strategic merge patch: setting probe fields to null removes them
    $containerName = $c.name
    $patchJson = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $containerName + '","livenessProbe":null,"readinessProbe":null}]}}}}'
    Set-Content -Path $patchFile -Value $patchJson -Encoding ASCII

    $result = kubectl patch deployment $name -n $ns --type=strategic --patch-file $patchFile 2>&1
    if ($LASTEXITCODE -eq 0) {
        $fixed++
        Write-Host "FIXED: $name"
    } else {
        $failed++
        Write-Host "FAILED: $name => $result"
    }
}

Write-Host ""
Write-Host "=== Done ==="
Write-Host "Fixed: $fixed | Skipped: $skipped | Failed: $failed"
