$ErrorActionPreference = 'Continue'
$log = @()
$fixed = 0
$skipped = 0
$failed = 0

Write-Host "=== Fetching all deployments in korenet namespace ==="
$raw = kubectl get deployments -n korenet -o json 2>&1
$deployments = $raw | ConvertFrom-Json

Write-Host "Total deployments: $($deployments.items.Count)"
Write-Host "=== Patching krpt-config mount path /config/krpt -> /app/config/krpt ==="

foreach ($d in $deployments.items) {
    $name = $d.metadata.name
    $containers = $d.spec.template.spec.containers
    if (-not $containers -or $containers.Count -eq 0) { continue }
    
    $mounts = $containers[0].volumeMounts
    if (-not $mounts) { $skipped++; continue }
    
    $found = $false
    for ($i = 0; $i -lt $mounts.Count; $i++) {
        if ($mounts[$i].name -eq "krpt-config" -and $mounts[$i].mountPath -ne "/app/config/krpt") {
            $found = $true
            $patchContent = "[{""op"": ""replace"", ""path"": ""/spec/template/spec/containers/0/volumeMounts/$i/mountPath"", ""value"": ""/app/config/krpt""}]"
            $patchFile = ".tmp\krpt-patch-temp.json"
            $patchContent | Set-Content $patchFile -Encoding utf8
            $result = kubectl patch deployment $name -n korenet --type=json --patch-file=$patchFile 2>&1
            $resultStr = "$result"
            if ($resultStr -match "patched") {
                $fixed++
                $log += "FIXED: $name"
            } else {
                $failed++
                $log += "FAILED: $name => $resultStr"
            }
            break
        }
    }
    if (-not $found) { $skipped++ }
}

Write-Host "=== Done ==="
Write-Host "Fixed: $fixed | Skipped: $skipped | Failed: $failed"
$log | Out-File ".tmp\krpt-fix-log.txt" -Encoding utf8
Write-Host "Log written to .tmp\krpt-fix-log.txt"
# Show any failures
$log | Where-Object { $_ -like "FAILED:*" }
