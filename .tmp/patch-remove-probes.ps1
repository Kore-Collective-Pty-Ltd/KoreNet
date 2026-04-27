# patch-remove-probes.ps1
# Removes liveness/readiness/startup probes from all DEFAULT namespace deployments using livefix2 image
# Safe: null probes in JSON merge patch = remove that field

$rawJson = kubectl get deployments -o json 2>&1
$allDeployments = $rawJson | ConvertFrom-Json
$updated = 0
$skipped = 0

foreach ($d in $allDeployments.items) {
    $name = $d.metadata.name

    foreach ($c in $d.spec.template.spec.containers) {
        if ($c.image -match "livefix2") {
            $containerName = $c.name

            # Build JSON merge patch - null removes the field in Kubernetes
            $patchJson = "{`"spec`":{`"template`":{`"spec`":{`"containers`":[{`"name`":`"$containerName`",`"livenessProbe`":null,`"readinessProbe`":null,`"startupProbe`":null}]}}}}"
            $patchFile = ".tmp\pp-$name.json"
            $patchJson | Out-File -FilePath $patchFile -Encoding utf8 -NoNewline

            $result = kubectl patch deployment $name --type=strategic --patch-file $patchFile 2>&1
            $msg = ($result | Out-String).Trim()
            if ($msg -match "patched|unchanged") {
                Write-Host "[$updated] $name -> $msg"
                $updated++
            } else {
                Write-Host "[SKIP] $name -> $msg"
                $skipped++
            }
            break
        }
    }
}

Write-Host "`nDone. Removed probes from: $updated deployments. Skipped: $skipped"
