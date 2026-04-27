Write-Host "=== Patching 77.7.7 images to livefix2 in korenet namespace ==="
$livefix2 = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"
$ns = "korenet"

$rawJson = kubectl get deployments -n $ns -o json
$deps = $rawJson | ConvertFrom-Json
$total = $deps.items.Count
Write-Host "Total deployments: $total"

$fixed = 0
$skipped = 0
$failed = 0

foreach ($d in $deps.items) {
    $name = $d.metadata.name
    $img = $d.spec.template.spec.containers[0].image
    if ($img -like "*77.7.7*" -or $img -like "*7.7.7*") {
        $result = kubectl set image deployment/$name -n $ns ($d.spec.template.spec.containers[0].name + "=" + $livefix2) 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "FIXED: $name (was: $img)"
            $fixed++
        } else {
            Write-Host "FAILED: $name => $result"
            $failed++
        }
    } else {
        $skipped++
    }
}

Write-Host ""
Write-Host "=== Done ==="
Write-Host "Fixed: $fixed | Skipped: $skipped | Failed: $failed"
