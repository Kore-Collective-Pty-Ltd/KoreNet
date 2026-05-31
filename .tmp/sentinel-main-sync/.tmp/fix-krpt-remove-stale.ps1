$ErrorActionPreference = 'Continue'
$fixed = 0
$skipped = 0
$failed = 0

Write-Host "=== Fetching all deployments in korenet namespace ==="
$raw = kubectl get deployments -n korenet -o json 2>&1
$deployments = $raw | ConvertFrom-Json

Write-Host "Total deployments: $($deployments.items.Count)"
Write-Host "=== Removing stale krpt-config mount at /config/krpt (where /app/config/krpt already exists) ==="

foreach ($d in $deployments.items) {
    $name = $d.metadata.name
    $containers = $d.spec.template.spec.containers
    if (-not $containers -or $containers.Count -eq 0) { $skipped++; continue }
    
    $mounts = $containers[0].volumeMounts
    if (-not $mounts) { $skipped++; continue }
    
    # Check if deployment has BOTH /app/config/krpt AND /config/krpt
    $hasNewPath = $false
    $oldIndex = -1
    for ($i = 0; $i -lt $mounts.Count; $i++) {
        if ($mounts[$i].mountPath -eq "/app/config/krpt") { $hasNewPath = $true }
        if ($mounts[$i].name -eq "krpt-config" -and $mounts[$i].mountPath -eq "/config/krpt") { $oldIndex = $i }
    }
    
    if (-not $hasNewPath -or $oldIndex -eq -1) {
        $skipped++
        continue
    }
    
    # Remove the stale /config/krpt mount
    $patchContent = "[{""op"": ""remove"", ""path"": ""/spec/template/spec/containers/0/volumeMounts/$oldIndex""}]"
    $patchFile = ".tmp\krpt-remove-temp.json"
    $patchContent | Set-Content $patchFile -Encoding utf8
    $result = kubectl patch deployment $name -n korenet --type=json --patch-file=$patchFile 2>&1
    $resultStr = "$result"
    if ($resultStr -match "patched|no change") {
        $fixed++
        Write-Host "REMOVED stale mount from: $name (was at index $oldIndex)"
    } else {
        $failed++
        Write-Host "FAILED: $name => $resultStr"
    }
}

Write-Host "=== Done ==="
Write-Host "Removed: $fixed | Skipped: $skipped | Failed: $failed"
