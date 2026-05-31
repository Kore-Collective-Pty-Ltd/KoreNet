$rawJson = kubectl get deployments -n korenet -o json 2>&1
$allDeployments = $rawJson | ConvertFrom-Json

$patched = 0
$skipped = 0
$idx = 0

foreach ($d in $allDeployments.items) {
    $name = $d.metadata.name
    $idx++
    $patchedThis = $false

    $containerIdx = 0
    foreach ($c in $d.spec.template.spec.containers) {
        $vmIdx = 0
        foreach ($vm in $c.volumeMounts) {
            if ($vm.name -eq "sentinel-config" -and $vm.mountPath -ne "/config/sentinel") {
                $patchArr = "[{`"op`":`"replace`",`"path`":`"/spec/template/spec/containers/$containerIdx/volumeMounts/$vmIdx/mountPath`",`"value`":`"/config/sentinel`"}]"
                $patchFile = ".tmp\ks-$name.json"
                $patchArr | Out-File -FilePath $patchFile -Encoding utf8 -NoNewline
                $result = kubectl patch deployment $name -n korenet --type=json --patch-file $patchFile 2>&1
                if ($result -match "patched|unchanged") {
                    Write-Host "[$idx] $name -> $result"
                    $patched++
                    $patchedThis = $true
                } else {
                    Write-Host "[$idx] $name FAILED: $result"
                }
                break
            }
            $vmIdx++
        }
        if ($patchedThis) { break }
        $containerIdx++
    }

    if (-not $patchedThis) {
        $skipped++
    }
}

Write-Host "Done. Sentinel mount patched: $patched  Skipped (no bad mount): $skipped"
