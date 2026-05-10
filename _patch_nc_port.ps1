$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "default"

# Get all deployments that use the nc -p 80 stub command
Write-Host "Fetching all deployments in default namespace..."
$deploymentsJson = & $kubectl get deployments -n $ns -o json 2>&1
$deployments = $deploymentsJson | ConvertFrom-Json

$patched = 0
$failed = 0

foreach ($dep in $deployments.items) {
    $name = $dep.metadata.name
    $containers = $dep.spec.template.spec.containers
    foreach ($c in $containers) {
        $args = $c.args -join " "
        if ($args -match "nc -lk -p 80") {
            Write-Host "Patching deployment: $name"
            # Build new args with 8080
            $newArg = $args -replace "nc -lk -p 80", "nc -lk -p 8080"
            # Use JSON patch on the specific container index 0
            $cName = $c.name
            $escapedArg = $newArg -replace '"', '\"' -replace '\\', '\\\\'
            $patchJson = "[{`"op`":`"replace`",`"path`":`"/spec/template/spec/containers/0/args/0`",`"value`":`"$escapedArg`"}]"
            $result = & $kubectl patch deployment $name -n $ns --type=json -p $patchJson 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  OK: $name patched"
                $patched++
            } else {
                Write-Host "  FAILED: $name - $result"
                $failed++
            }
            break
        }
    }
}

Write-Host ""
Write-Host "Done. Patched: $patched, Failed: $failed"
