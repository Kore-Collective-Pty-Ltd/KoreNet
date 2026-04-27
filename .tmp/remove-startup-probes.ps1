$ns = "korenet"
$patchBase = "C:\Code\KoreNet\KoreNet\.tmp\startup-probe-tmp.json"

$deployments = kubectl get deployments -n $ns --no-headers -o custom-columns="NAME:.metadata.name" 2>&1
$fixed = 0
$skipped = 0

foreach ($d in $deployments) {
    $d = $d.Trim()
    if (-not $d) { continue }

    # Get container name
    $cname = kubectl get deployment $d -n $ns -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not $cname) { continue }

    # Check if startupProbe exists
    $sp = kubectl get deployment $d -n $ns -o jsonpath="{.spec.template.spec.containers[0].startupProbe}" 2>&1
    if (-not $sp -or $sp -eq "") {
        $skipped++
        continue
    }

    # Build patch
    $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $cname + '","startupProbe":null}]}}}}'
    Set-Content -Path $patchBase -Value $patch -Encoding utf8

    $result = kubectl patch deployment $d -n $ns --type=strategic --patch-file $patchBase 2>&1
    Write-Host "PATCHED $d ($cname): $result"
    $fixed++
}

Write-Host ""
Write-Host "=== DONE: Fixed=$fixed | Skipped (no startupProbe)=$skipped ==="
