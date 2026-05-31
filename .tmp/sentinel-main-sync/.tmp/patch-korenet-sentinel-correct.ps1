# Corrective script: set sentinel-config mountPath based on Sentinel__ConfigBasePath env var
# If Sentinel__ConfigBasePath=/config  -> mountPath should be /config/sentinel
# If Sentinel__ConfigBasePath not set or /app/config -> mountPath should be /app/config/sentinel

$rawJson = kubectl get deployments -n korenet -o json 2>&1
$allDeployments = $rawJson | ConvertFrom-Json
$corrected = 0
$alreadyCorrect = 0
$noSentinelMount = 0
$idx = 0

foreach ($d in $allDeployments.items) {
    $name = $d.metadata.name
    $idx++
    $containerIdx = 0
    $patchedThis = $false

    foreach ($c in $d.spec.template.spec.containers) {
        # Determine Sentinel__ConfigBasePath from env var (direct value only)
        $sentinelBasePath = "/app/config"  # default
        if ($c.env) {
            $envEntry = $c.env | Where-Object { $_.name -eq "Sentinel__ConfigBasePath" }
            if ($envEntry -and $envEntry.value) {
                $sentinelBasePath = $envEntry.value
            }
        }

        # Correct mount path = sentinelBasePath + /sentinel
        $correctMount = $sentinelBasePath.TrimEnd('/') + "/sentinel"

        $vmIdx = 0
        foreach ($vm in $c.volumeMounts) {
            if ($vm.name -eq "sentinel-config") {
                $currentMount = $vm.mountPath

                if ($currentMount -eq $correctMount) {
                    $alreadyCorrect++
                    $patchedThis = $true
                    break
                } else {
                    # Patch to correct path
                    $patchArr = "[{`"op`":`"replace`",`"path`":`"/spec/template/spec/containers/$containerIdx/volumeMounts/$vmIdx/mountPath`",`"value`":`"$correctMount`"}]"
                    $patchFile = ".tmp\ksc-$name.json"
                    $patchArr | Out-File -FilePath $patchFile -Encoding utf8 -NoNewline
                    $result = kubectl patch deployment $name -n korenet --type=json --patch-file $patchFile 2>&1
                    if ($result -match "patched") {
                        Write-Host "[$idx] $name : $currentMount -> $correctMount"
                        $corrected++
                    } else {
                        Write-Host "[$idx] $name FAILED: $result"
                    }
                    $patchedThis = $true
                    break
                }
            }
            $vmIdx++
        }
        if ($patchedThis) { break }
        $containerIdx++
    }

    if (-not $patchedThis) {
        $noSentinelMount++
    }
}

Write-Host ""
Write-Host "Done. Corrected: $corrected  Already correct: $alreadyCorrect  No sentinel mount: $noSentinelMount"
