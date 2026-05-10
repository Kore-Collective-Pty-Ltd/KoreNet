$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "default"
$tmp = "C:\Code\KoreNet\KoreNet\_nc_patch_tmp.json"

Write-Host "Fetching all deployments..."
$rawJson = & $kubectl get deployments -n $ns -o json 2>&1 | Out-String
$deployments = $rawJson | ConvertFrom-Json

$patched = 0
$failed = 0
$skipped = 0

foreach ($dep in $deployments.items) {
    $name = $dep.metadata.name
    $containers = $dep.spec.template.spec.containers
    $needsPatch = $false

    foreach ($c in $containers) {
        if ($c.args) {
            for ($i = 0; $i -lt $c.args.Count; $i++) {
                if ($c.args[$i] -match "nc -lk -p 80\b") {
                    $c.args[$i] = $c.args[$i] -replace "nc -lk -p 80\b", "nc -lk -p 8080"
                    $needsPatch = $true
                }
            }
        }
    }

    if (-not $needsPatch) {
        $skipped++
        continue
    }

    Write-Host "Patching: $name"

    # Write modified deployment to temp file and apply
    $dep | ConvertTo-Json -Depth 50 | Set-Content -Path $tmp -Encoding UTF8
    $result = & $kubectl apply -f $tmp 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: $name"
        $patched++
    } else {
        Write-Host "  FAILED: $name => $result"
        $failed++
    }
}

Remove-Item $tmp -ErrorAction SilentlyContinue
Write-Host ""
Write-Host "Done. Patched=$patched Failed=$failed Skipped=$skipped"
